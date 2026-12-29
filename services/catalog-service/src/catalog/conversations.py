"""Chat between a buyer and the seller of an article (US-07, ADR 0010).

The participants are the buyer who opened the conversation and the owner of the article's shop.
For anyone else, `admin` included, the conversation does not exist. No `sub` is ever returned.
The text of a message is never written to the logs.
"""

import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Annotated, Any, Literal

import structlog
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, StringConstraints
from sqlalchemy import ColumnElement, Select, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from catalog.articles import PUBLISHED
from catalog.auth import CurrentUser, CurrentUserDep, require_role
from catalog.contact import contact_reasons
from catalog.db import get_session
from catalog.errors import ProblemError
from catalog.events import format_instant
from catalog.models import Article, Conversation, Message, Shop, now
from catalog.schemas import ApiModel

router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])
logger = structlog.get_logger()

# PostgreSQL cannot store the NUL character: it is a validation error, not a server error.
Body = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=1000, pattern=r"^[^\x00]*$"),
]
BuyerDep = Annotated[CurrentUser, Depends(require_role("buyer"))]
SessionDep = Annotated[AsyncSession, Depends(get_session)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]

ConversationRow = tuple[Conversation, str, str]  # conversation, article title, shop name


class ConversationCreate(ApiModel):
    article_id: uuid.UUID
    body: Body


class MessageCreate(ApiModel):
    body: Body


class MessageOut(BaseModel):
    id: uuid.UUID
    body: str
    mine: bool
    created_at: str


class ConversationOut(BaseModel):
    id: uuid.UUID
    article_id: uuid.UUID
    article_title: str
    shop_name: str
    my_role: Literal["BUYER", "SELLER"]
    last_message: MessageOut
    created_at: str


class ConversationList(BaseModel):
    items: list[ConversationOut]
    total: int


class MessageList(BaseModel):
    items: list[MessageOut]
    total: int


def _message_out(message: Message, user: CurrentUser) -> MessageOut:
    return MessageOut(
        id=message.id,
        body=message.body,
        mine=message.author_id == user.sub,
        created_at=format_instant(message.created_at),
    )


def _participant(user: CurrentUser) -> ColumnElement[bool]:
    """Needs the joins of `_joined`."""
    return or_(Conversation.buyer_id == user.sub, Shop.owner_id == user.sub)


def _joined(*columns: Any) -> Select[Any]:
    return (
        select(*columns)
        .select_from(Conversation)
        .join(Article, Article.id == Conversation.article_id)
        .join(Shop, Shop.id == Article.shop_id)
    )


async def _get_conversation(
    session: AsyncSession, conversation_id: uuid.UUID, user: CurrentUser
) -> ConversationRow:
    # A single query: an unknown conversation and a forbidden one give exactly the same 404.
    row = (
        await session.execute(
            _joined(Conversation, Article.title, Shop.name).where(
                Conversation.id == conversation_id, _participant(user)
            )
        )
    ).one_or_none()
    if row is None:
        raise ProblemError(404, reason="conversation_not_found")
    return row[0], row[1], row[2]


async def _to_out(
    session: AsyncSession, rows: Sequence[ConversationRow], user: CurrentUser
) -> list[ConversationOut]:
    """One query for the last messages of all the rows (no N+1)."""
    if not rows:
        return []
    last_messages = {
        message.conversation_id: message
        for message in await session.scalars(
            select(Message)
            .where(Message.conversation_id.in_([row[0].id for row in rows]))
            .distinct(Message.conversation_id)  # DISTINCT ON: the first row of each group
            .order_by(Message.conversation_id, Message.created_at.desc(), Message.id.desc())
        )
    }
    return [
        ConversationOut(
            id=conversation.id,
            article_id=conversation.article_id,
            article_title=title,
            shop_name=shop_name,
            my_role="BUYER" if conversation.buyer_id == user.sub else "SELLER",
            last_message=_message_out(last_messages[conversation.id], user),
            created_at=format_instant(conversation.created_at),
        )
        for conversation, title, shop_name in rows
    ]


def _check_contact(body: str) -> None:
    """RM-02: a message with contact details is refused, and nothing is saved."""
    reasons = contact_reasons(body)
    if reasons:
        raise ProblemError(
            422,
            detail="Le message ne doit contenir ni email ni téléphone.",
            errors=[{"field": "body", "code": code} for code in reasons],
        )


async def _add_message(
    session: AsyncSession,
    conversation_id: uuid.UUID,
    author: CurrentUser,
    body: str,
    moment: datetime,
) -> Message:
    """Adds the message and dates the conversation, in the caller's transaction."""
    message = Message(
        conversation_id=conversation_id, author_id=author.sub, body=body, created_at=moment
    )
    session.add(message)
    # `greatest`: of two concurrent messages, the last commit cannot move the date back.
    await session.execute(
        update(Conversation)
        .where(Conversation.id == conversation_id)
        .values(last_message_at=func.greatest(Conversation.last_message_at, moment))
    )
    return message


@router.post("", status_code=201)
async def open_conversation(
    payload: ConversationCreate, user: BuyerDep, session: SessionDep
) -> ConversationOut:
    row = (
        await session.execute(
            select(Article.status, Shop.owner_id)
            .join(Shop, Shop.id == Article.shop_id)
            .where(Article.id == payload.article_id)
        )
    ).one_or_none()
    # Same answer for an unknown and an unpublished article: a rejected one is not revealed.
    if row is None or row.status != PUBLISHED:
        raise ProblemError(
            422,
            detail="L'article indiqué n'existe pas.",
            errors=[{"field": "article_id", "code": "ARTICLE_NOT_FOUND"}],
        )
    if row.owner_id == user.sub:
        raise ProblemError(
            422,
            detail="Vous ne pouvez pas vous écrire à propos de votre propre article.",
            errors=[{"field": "article_id", "code": "OWN_ARTICLE"}],
        )
    _check_contact(payload.body)

    moment = now()
    # The database decides: of two concurrent openings, one inserts, the other waits for its
    # commit, inserts nothing and reads the existing conversation.
    conversation_id = await session.scalar(
        insert(Conversation)
        .values(
            id=uuid.uuid4(),
            article_id=payload.article_id,
            buyer_id=user.sub,
            created_at=moment,
            last_message_at=moment,
        )
        .on_conflict_do_nothing(index_elements=["article_id", "buyer_id"])
        .returning(Conversation.id)
    )
    if conversation_id is None:
        conversation_id = (
            await session.scalars(
                select(Conversation.id).where(
                    Conversation.article_id == payload.article_id,
                    Conversation.buyer_id == user.sub,
                )
            )
        ).one()
        moment = now()
    message = await _add_message(session, conversation_id, user, payload.body, moment)
    await session.commit()

    logger.info("message_posted", conversation_id=str(conversation_id), message_id=str(message.id))
    conversation = await _get_conversation(session, conversation_id, user)
    return (await _to_out(session, [conversation], user))[0]


@router.get("/me")
async def my_conversations(
    user: CurrentUserDep, session: SessionDep, limit: Limit = 20, offset: Offset = 0
) -> ConversationList:
    total = await session.scalar(_joined(func.count()).where(_participant(user)))
    result = await session.execute(
        _joined(Conversation, Article.title, Shop.name)
        .where(_participant(user))
        .order_by(Conversation.last_message_at.desc(), Conversation.id)
        .limit(limit)
        .offset(offset)
    )
    rows = [(row[0], row[1], row[2]) for row in result]
    return ConversationList(items=await _to_out(session, rows, user), total=total or 0)


@router.get("/{conversation_id}")
async def get_conversation(
    conversation_id: uuid.UUID, user: CurrentUserDep, session: SessionDep
) -> ConversationOut:
    conversation = await _get_conversation(session, conversation_id, user)
    return (await _to_out(session, [conversation], user))[0]


@router.get("/{conversation_id}/messages")
async def list_messages(
    conversation_id: uuid.UUID,
    user: CurrentUserDep,
    session: SessionDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> MessageList:
    await _get_conversation(session, conversation_id, user)
    condition = Message.conversation_id == conversation_id
    total = await session.scalar(select(func.count()).select_from(Message).where(condition))
    rows = await session.scalars(
        select(Message)
        .where(condition)
        .order_by(Message.created_at.desc(), Message.id.desc())  # `id` breaks the ties
        .limit(limit)
        .offset(offset)
    )
    return MessageList(items=[_message_out(row, user) for row in rows], total=total or 0)


@router.post("/{conversation_id}/messages", status_code=201)
async def post_message(
    conversation_id: uuid.UUID, payload: MessageCreate, user: CurrentUserDep, session: SessionDep
) -> MessageOut:
    await _get_conversation(session, conversation_id, user)
    _check_contact(payload.body)
    message = await _add_message(session, conversation_id, user, payload.body, now())
    await session.commit()
    logger.info("message_posted", conversation_id=str(conversation_id), message_id=str(message.id))
    return _message_out(message, user)
