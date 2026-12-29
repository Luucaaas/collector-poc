"""US-07: a buyer and the seller of an article exchange messages (4 criteria)."""

from typing import Any

import httpx

from conftest import Api, Factory, Session

CONVERSATIONS = "/api/v1/conversations"
QUESTION = "Bonjour, la figurine a-t-elle sa boîte ?"
ANSWER = "Oui, elle est complète."


def published_article(make: Factory, seller: Session, shop: dict[str, Any]) -> dict[str, Any]:
    return make.article(seller, shop["id"], make.category("Figurines")["id"])


def ask(catalog: Api, user: Session | None, article_id: str) -> httpx.Response:
    return catalog.post(CONVERSATIONS, user, json={"article_id": article_id, "body": QUESTION})


def open_conversation(catalog: Api, buyer: Session, article_id: str) -> str:
    response = ask(catalog, buyer, article_id)
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def messages(catalog: Api, conversation_id: str, user: Session) -> list[str]:
    response = catalog.get(f"{CONVERSATIONS}/{conversation_id}/messages", user)
    assert response.status_code == 200, response.text
    return [message["body"] for message in response.json()["items"]]


def test_us07_ca1_buyer_and_seller_exchange_messages(
    catalog: Api,
    alice: Session,
    chloe: Session,
    alice_shop: dict[str, Any],
    make: Factory,
) -> None:
    article = published_article(make, alice, alice_shop)

    opened = ask(catalog, chloe, article["id"])
    assert opened.status_code == 201, opened.text
    conversation_id = opened.json()["id"]
    reply = catalog.post(
        f"{CONVERSATIONS}/{conversation_id}/messages", alice, json={"body": ANSWER}
    )
    assert reply.status_code == 201, reply.text

    for user, role in ((chloe, "BUYER"), (alice, "SELLER")):
        # The conversation has the most recent message: it is on the first page.
        listing = catalog.get(f"{CONVERSATIONS}/me", user)
        assert listing.status_code == 200
        found = [item for item in listing.json()["items"] if item["id"] == conversation_id]
        assert len(found) == 1
        assert found[0]["my_role"] == role
        assert found[0]["article_title"] == article["title"]
        assert found[0]["shop_name"] == alice_shop["name"]
        assert messages(catalog, conversation_id, user) == [ANSWER, QUESTION]


def test_us07_ca2_message_with_contact_details_refused(
    catalog: Api,
    alice: Session,
    chloe: Session,
    alice_shop: dict[str, Any],
    make: Factory,
) -> None:
    article = published_article(make, alice, alice_shop)
    conversation_id = open_conversation(catalog, chloe, article["id"])
    path = f"{CONVERSATIONS}/{conversation_id}/messages"

    for user, body, code in (
        (chloe, "Écrivez-moi à chloe@example.com", "CONTACT_EMAIL"),
        (alice, "Appelez-moi au 06 12 34 56 78", "CONTACT_PHONE"),
    ):
        response = catalog.post(path, user, json={"body": body})
        assert response.status_code == 422, response.text
        assert response.headers["content-type"].startswith("application/problem+json")
        assert [error["code"] for error in response.json()["errors"]] == [code]

    assert messages(catalog, conversation_id, chloe) == [QUESTION]


def test_us07_ca3_anonymous_and_third_party_kept_out(
    catalog: Api,
    alice: Session,
    bob: Session,
    chloe: Session,
    alice_shop: dict[str, Any],
    make: Factory,
) -> None:
    article = published_article(make, alice, alice_shop)
    conversation_id = open_conversation(catalog, chloe, article["id"])
    base = f"{CONVERSATIONS}/{conversation_id}"

    for user, status in ((None, 401), (bob, 404)):
        assert catalog.get(base, user).status_code == status
        assert catalog.get(f"{base}/messages", user).status_code == status
        written = catalog.post(f"{base}/messages", user, json={"body": "Je passe par là."})
        assert written.status_code == status

    assert messages(catalog, conversation_id, alice) == [QUESTION]


def test_us07_ca4_own_article_rejected_article_and_missing_role(
    catalog: Api,
    alice: Session,
    bob: Session,
    chloe: Session,
    alice_shop: dict[str, Any],
    make: Factory,
) -> None:
    published = published_article(make, alice, alice_shop)
    rejected = make.article(
        alice,
        alice_shop["id"],
        published["category_id"],
        description="Figurine de 1979 en bon état, appelez-moi au 06 12 34 56 78.",
    )
    assert rejected["status"] == "REJECTED"

    own = ask(catalog, alice, published["id"])
    hidden = ask(catalog, chloe, rejected["id"])
    seller_only = ask(catalog, bob, published["id"])

    assert own.status_code == 422, own.text
    assert [error["code"] for error in own.json()["errors"]] == ["OWN_ARTICLE"]
    assert hidden.status_code == 422, hidden.text
    assert [error["code"] for error in hidden.json()["errors"]] == ["ARTICLE_NOT_FOUND"]
    assert seller_only.status_code == 403, seller_only.text
