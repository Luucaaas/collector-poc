"""API tests of the chat (US-07): complete application on a real PostgreSQL."""

import asyncio
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine

from tests.conftest import TokenFactory, roles_headers
from tests.test_api_articles import (
    PHONE_TEXT,
    admin,
    alice,
    assert_problem,
    bob,
    chloe,
    count,
    make_category,
    make_shop,
    publish_article,
)

CONVERSATIONS = "/api/v1/conversations"
UNKNOWN = "00000000-0000-4000-8000-000000000000"
HELLO = "Bonjour, la figurine a-t-elle sa boîte ?"


def dave(make_token: TokenFactory) -> dict[str, str]:
    return roles_headers(make_token, "dave-1", "buyer")


async def make_article(
    client: httpx.AsyncClient, make_token: TokenFactory, **overrides: Any
) -> str:
    category_id = await make_category(client, make_token, f"C {uuid.uuid4().hex[:8]}")
    shop_id = await make_shop(client, alice(make_token), f"Boutique {uuid.uuid4().hex[:8]}")
    article = await publish_article(client, alice(make_token), shop_id, category_id, **overrides)
    return str(article["id"])


async def open_conversation(
    client: httpx.AsyncClient, headers: dict[str, str], article_id: str, body: str = HELLO
) -> dict[str, Any]:
    response = await client.post(
        CONVERSATIONS, json={"article_id": article_id, "body": body}, headers=headers
    )
    assert response.status_code == 201, response.text
    created: dict[str, Any] = response.json()
    return created


async def post(
    client: httpx.AsyncClient, headers: dict[str, str], conversation_id: str, body: str
) -> dict[str, Any]:
    response = await client.post(
        f"{CONVERSATIONS}/{conversation_id}/messages", json={"body": body}, headers=headers
    )
    assert response.status_code == 201, response.text
    created: dict[str, Any] = response.json()
    return created


# --- Acceptance criteria -----------------------------------------------------------------------


async def test_us07_ca1_buyer_and_seller_exchange_messages(
    db_client: httpx.AsyncClient, make_token: TokenFactory
) -> None:
    article_id = await make_article(db_client, make_token)
    created = await open_conversation(db_client, chloe(make_token), article_id, f"  {HELLO}\n ")
    conversation_id = created["id"]
    assert set(created) == {
        "id",
        "article_id",
        "article_title",
        "shop_name",
        "my_role",
        "last_message",
        "created_at",
    }
    assert created["article_id"] == article_id
    assert created["article_title"] == "Boba Fett Kenner 1979"
    assert created["shop_name"].startswith("Boutique ")
    assert created["my_role"] == "BUYER"
    assert set(created["last_message"]) == {"id", "body", "mine", "created_at"}
    assert created["last_message"]["body"] == HELLO  # surrounding spaces removed
    assert created["last_message"]["mine"] is True
    assert created["last_message"]["created_at"] == created["created_at"]
    assert created["created_at"].endswith("Z")

    reply = await post(db_client, alice(make_token), conversation_id, "Oui, elle est complète.")
    assert set(reply) == {"id", "body", "mine", "created_at"}
    assert reply["mine"] is True

    for headers, role, mine in (
        (chloe(make_token), "BUYER", [False, True]),
        (alice(make_token), "SELLER", [True, False]),
    ):
        listing = await db_client.get(f"{CONVERSATIONS}/me", headers=headers)
        assert listing.json()["total"] == 1
        item = listing.json()["items"][0]
        assert item["id"] == conversation_id
        assert item["my_role"] == role
        assert item["last_message"]["id"] == reply["id"]
        detail = await db_client.get(f"{CONVERSATIONS}/{conversation_id}", headers=headers)
        assert detail.json() == item
        messages = await db_client.get(
            f"{CONVERSATIONS}/{conversation_id}/messages", headers=headers
        )
        assert messages.json()["total"] == 2
        assert [m["body"] for m in messages.json()["items"]] == ["Oui, elle est complète.", HELLO]
        assert [m["mine"] for m in messages.json()["items"]] == mine
        # No `sub` in the responses.
        for response in (listing, detail, messages):
            assert "alice-1" not in response.text
            assert "chloe-1" not in response.text


@pytest.mark.parametrize(
    ("body", "codes"),
    [
        (PHONE_TEXT, ["CONTACT_PHONE"]),
        ("Écrivez-moi : jean@example.com", ["CONTACT_EMAIL"]),
        ("jean@example.com ou 06 12 34 56 78", ["CONTACT_EMAIL", "CONTACT_PHONE"]),
    ],
)
async def test_us07_ca2_contact_details_are_refused_saved_nowhere_and_not_logged(
    db_client: httpx.AsyncClient,
    make_token: TokenFactory,
    db_url: str,
    capsys: pytest.CaptureFixture[str],
    body: str,
    codes: list[str],
) -> None:
    article_id = await make_article(db_client, make_token)
    capsys.readouterr()

    # First message: not even the conversation is created.
    first = await db_client.post(
        CONVERSATIONS, json={"article_id": article_id, "body": body}, headers=chloe(make_token)
    )
    assert_problem(first, 422, codes)
    assert [error["field"] for error in first.json()["errors"]] == ["body"] * len(codes)
    assert count(db_url, "conversations") == 0
    assert count(db_url, "messages") == 0

    conversation_id = (await open_conversation(db_client, chloe(make_token), article_id))["id"]
    url = f"{CONVERSATIONS}/{conversation_id}/messages"
    for headers in (chloe(make_token), alice(make_token)):
        refused = await db_client.post(url, json={"body": body}, headers=headers)
        assert_problem(refused, 422, codes)
    # Same refusal through the opening route of an existing conversation.
    again = await db_client.post(
        CONVERSATIONS, json={"article_id": article_id, "body": body}, headers=chloe(make_token)
    )
    assert_problem(again, 422, codes)
    assert count(db_url, "messages") == 1

    logs = capsys.readouterr().out
    assert "message_posted" in logs  # the logs are captured
    for secret in (body, "jean@example.com", "06 12 34 56 78", HELLO):
        assert secret not in logs


async def test_us07_ca3_third_party_admin_and_anonymous_are_kept_out(
    db_client: httpx.AsyncClient, make_token: TokenFactory, db_url: str
) -> None:
    article_id = await make_article(db_client, make_token)
    conversation_id = (await open_conversation(db_client, chloe(make_token), article_id))["id"]

    def routes(identifier: str) -> list[tuple[str, str, dict[str, str] | None]]:
        base = f"{CONVERSATIONS}/{identifier}"
        return [
            ("GET", base, None),
            ("GET", f"{base}/messages", None),
            ("POST", f"{base}/messages", {"body": "Je passe par là."}),
        ]

    for headers in (bob(make_token), admin(make_token), dave(make_token)):
        for (method, url, body), (_, missing_url, _body) in zip(
            routes(conversation_id), routes(UNKNOWN), strict=True
        ):
            headers_with_id = {**headers, "X-Request-ID": "same-id"}
            forbidden = await db_client.request(method, url, json=body, headers=headers_with_id)
            missing = await db_client.request(
                method, missing_url, json=body, headers=headers_with_id
            )
            assert_problem(forbidden, 404)
            assert forbidden.json() == missing.json()  # indistinguishable
        listing = await db_client.get(f"{CONVERSATIONS}/me", headers=headers)
        assert listing.json() == {"items": [], "total": 0}

    # Even with contact details, a third party learns nothing more than 404.
    refused = await db_client.post(
        f"{CONVERSATIONS}/{conversation_id}/messages",
        json={"body": PHONE_TEXT},
        headers=bob(make_token),
    )
    assert_problem(refused, 404)

    anonymous = [
        *routes(conversation_id),
        ("GET", f"{CONVERSATIONS}/me", None),
        ("POST", CONVERSATIONS, {"article_id": article_id, "body": HELLO}),
    ]
    for method, url, body in anonymous:
        assert_problem(await db_client.request(method, url, json=body), 401)
    assert count(db_url, "messages") == 1


async def test_us07_ca4_own_article_rejected_article_and_missing_role(
    db_client: httpx.AsyncClient, make_token: TokenFactory, db_url: str
) -> None:
    published = await make_article(db_client, make_token)
    rejected = await make_article(db_client, make_token, description=PHONE_TEXT)

    async def refused(headers: dict[str, str], article_id: str, body: str) -> httpx.Response:
        return await db_client.post(
            CONVERSATIONS, json={"article_id": article_id, "body": body}, headers=headers
        )

    own = await refused(alice(make_token), published, HELLO)
    assert_problem(own, 422, ["OWN_ARTICLE"])
    hidden = await refused(chloe(make_token), rejected, HELLO)
    assert_problem(hidden, 422, ["ARTICLE_NOT_FOUND"])
    unknown = await refused(chloe(make_token), UNKNOWN, HELLO)
    assert_problem(unknown, 422, ["ARTICLE_NOT_FOUND"])
    assert hidden.json()["errors"] == unknown.json()["errors"]
    assert hidden.json()["detail"] == unknown.json()["detail"]
    assert_problem(await refused(bob(make_token), published, HELLO), 403)

    # Order of the checks: role, validation, article, own article, contact details.
    assert_problem(await refused(bob(make_token), UNKNOWN, ""), 403)
    assert_problem(await refused(chloe(make_token), UNKNOWN, ""), 422, ["STRING_TOO_SHORT"])
    assert_problem(
        await refused(chloe(make_token), rejected, PHONE_TEXT), 422, ["ARTICLE_NOT_FOUND"]
    )
    assert_problem(await refused(alice(make_token), published, PHONE_TEXT), 422, ["OWN_ARTICLE"])
    assert count(db_url, "conversations") == 0
    assert count(db_url, "messages") == 0


# --- Validation, opening, ordering, pagination -------------------------------------------------


async def test_body_length_and_malformed_requests(
    db_client: httpx.AsyncClient, make_token: TokenFactory
) -> None:
    article_id = await make_article(db_client, make_token)
    conversation_id = (
        await open_conversation(db_client, chloe(make_token), article_id, "a" * 1000)
    )["id"]
    await post(db_client, alice(make_token), conversation_id, "  " + "b" * 1000 + "  ")
    url = f"{CONVERSATIONS}/{conversation_id}/messages"
    for payload, code in (
        ({"body": "a" * 1001}, "STRING_TOO_LONG"),
        ({"body": " \n\t "}, "STRING_TOO_SHORT"),
        ({"body": "a\x00b"}, "STRING_PATTERN_MISMATCH"),
        ({}, "MISSING"),
        ({"body": "ok", "author_id": "bob-1"}, "EXTRA_FORBIDDEN"),
    ):
        response = await db_client.post(url, json=payload, headers=chloe(make_token))
        assert_problem(response, 422, [code])
    for params in ({"limit": 0}, {"limit": 101}, {"offset": -1}):
        for target in (url, f"{CONVERSATIONS}/me"):
            response = await db_client.get(target, params=params, headers=chloe(make_token))
            assert_problem(response, 422)


async def test_opening_again_adds_to_the_same_conversation(
    db_client: httpx.AsyncClient, make_token: TokenFactory, db_url: str
) -> None:
    article_id = await make_article(db_client, make_token)
    first = await open_conversation(db_client, chloe(make_token), article_id)
    second = await open_conversation(db_client, chloe(make_token), article_id, "Toujours là ?")
    assert second["id"] == first["id"]
    assert second["created_at"] == first["created_at"]
    assert second["last_message"]["body"] == "Toujours là ?"
    other = await open_conversation(db_client, dave(make_token), article_id)
    assert other["id"] != first["id"]
    assert count(db_url, "conversations") == 2
    assert count(db_url, "messages") == 3


async def test_two_concurrent_openings_give_one_conversation_with_both_messages(
    db_client: httpx.AsyncClient, make_token: TokenFactory, db_url: str
) -> None:
    article_id = await make_article(db_client, make_token)
    for index in range(5):
        headers = roles_headers(make_token, f"buyer-{index}", "buyer")
        first, second = await asyncio.gather(
            open_conversation(db_client, headers, article_id, "Premier"),
            open_conversation(db_client, headers, article_id, "Second"),
        )
        assert first["id"] == second["id"]
    assert count(db_url, "conversations") == 5
    assert count(db_url, "messages") == 10


async def test_opening_waits_for_an_uncommitted_concurrent_conversation(
    db_client: httpx.AsyncClient, make_token: TokenFactory, db_url: str
) -> None:
    """Deterministic race: another transaction holds the (article, buyer) pair, not committed."""
    article_id = await make_article(db_client, make_token)
    other_id = str(uuid.uuid4())
    engine = create_engine(db_url)
    with engine.connect() as connection:
        connection.execute(
            text(
                "INSERT INTO conversations (id, article_id, buyer_id) "
                "VALUES (:id, :article, 'chloe-1')"
            ),
            {"id": other_id, "article": article_id},
        )
        request = asyncio.create_task(open_conversation(db_client, chloe(make_token), article_id))
        done, _ = await asyncio.wait({request}, timeout=0.5)
        assert not done  # ON CONFLICT waits for the other transaction
        connection.commit()
        created = await request
    engine.dispose()
    assert created["id"] == other_id
    assert count(db_url, "conversations") == 1


async def test_conversations_and_messages_are_ordered_and_paginated(
    db_client: httpx.AsyncClient, make_token: TokenFactory
) -> None:
    ids = []
    for _ in range(3):
        article_id = await make_article(db_client, make_token)
        ids.append((await open_conversation(db_client, chloe(make_token), article_id))["id"])
    await post(db_client, alice(make_token), ids[0], "Réponse 1")  # the oldest becomes first
    expected = [ids[0], ids[2], ids[1]]

    async def page(**params: int) -> dict[str, Any]:
        response = await db_client.get(
            f"{CONVERSATIONS}/me", params=params, headers=alice(make_token)
        )
        body: dict[str, Any] = response.json()
        return body

    assert [item["id"] for item in (await page())["items"]] == expected
    second = await page(limit=1, offset=1)
    assert [item["id"] for item in second["items"]] == [expected[1]]
    assert second["total"] == 3
    assert (await page(offset=3)) == {"items": [], "total": 3}

    for number in (2, 3):
        await post(db_client, chloe(make_token), ids[0], f"Réponse {number}")
    response = await db_client.get(
        f"{CONVERSATIONS}/{ids[0]}/messages",
        params={"limit": 2, "offset": 1},
        headers=chloe(make_token),
    )
    assert [m["body"] for m in response.json()["items"]] == ["Réponse 2", "Réponse 1"]
    assert response.json()["total"] == 4


async def test_messages_with_the_same_instant_keep_a_stable_order(
    db_client: httpx.AsyncClient,
    make_token: TokenFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    article_id = await make_article(db_client, make_token)
    instant = datetime(2026, 12, 29, 12, 0, tzinfo=UTC)
    monkeypatch.setattr("catalog.conversations.now", lambda: instant)
    conversation_id = (await open_conversation(db_client, chloe(make_token), article_id))["id"]
    for number in range(6):
        await post(db_client, alice(make_token), conversation_id, f"Message {number}")
    url = f"{CONVERSATIONS}/{conversation_id}/messages"
    full = (await db_client.get(url, headers=chloe(make_token))).json()["items"]
    paged = []
    for offset in range(7):
        response = await db_client.get(
            url, params={"limit": 1, "offset": offset}, headers=chloe(make_token)
        )
        paged += response.json()["items"]
    assert paged == full  # no message repeated or lost between pages
    assert [m["id"] for m in full] == sorted((m["id"] for m in full), reverse=True)
    detail = await db_client.get(f"{CONVERSATIONS}/{conversation_id}", headers=chloe(make_token))
    assert detail.json()["last_message"]["id"] == full[0]["id"]


@pytest.fixture
def statements() -> Iterator[list[str]]:
    executed: list[str] = []

    def record(*args: Any) -> None:
        executed.append(args[2])

    event.listen(Engine, "before_cursor_execute", record)
    yield executed
    event.remove(Engine, "before_cursor_execute", record)


async def test_my_conversations_has_no_n_plus_one(
    db_client: httpx.AsyncClient, make_token: TokenFactory, statements: list[str]
) -> None:
    async def queries() -> int:
        statements.clear()
        response = await db_client.get(f"{CONVERSATIONS}/me", headers=alice(make_token))
        assert response.status_code == 200
        return len([s for s in statements if s.lstrip().startswith("SELECT")])

    async def add() -> None:
        article_id = await make_article(db_client, make_token)
        await open_conversation(db_client, chloe(make_token), article_id)

    await add()
    with_one = await queries()
    for _ in range(4):
        await add()
    assert await queries() == with_one == 3  # count, page, last messages
