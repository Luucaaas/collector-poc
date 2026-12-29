"""Shared fixtures. The RSA keys are generated when the tests run and never versioned."""

import json
import os
import time
from collections.abc import Callable, Iterator
from typing import Annotated, Any

import httpx
import jwt
import pytest
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import APIRouter, Depends, FastAPI
from jwt.algorithms import RSAAlgorithm
from sqlalchemy import create_engine, text
from testcontainers.community.postgres import PostgresContainer

from catalog.auth import CurrentUser, JwksCache, TokenVerifier, require_role
from catalog.config import Settings
from catalog.events import Event
from catalog.main import create_app
from catalog.schemas import ApiModel

ISSUER = "https://auth.test.invalid/realms/collector"
AUDIENCE = "collector-api"
JWKS_URL = "http://keycloak.test.invalid/certs"
KID = "test-key-1"


class TestKey:
    """A test RSA pair and its public JWK."""

    __test__ = False

    def __init__(self, kid: str) -> None:
        self.kid = kid
        self.private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        jwk = json.loads(RSAAlgorithm.to_jwk(self.private.public_key()))
        jwk.update({"kid": kid, "use": "sig", "alg": "RS256"})
        self.jwk: dict[str, Any] = jwk


@pytest.fixture(scope="session")
def key() -> TestKey:
    return TestKey(KID)


@pytest.fixture(scope="session")
def other_key() -> TestKey:
    """Key that the JWKS does not publish, same possible `kid`."""
    return TestKey("other-key")


class ProbeBody(ApiModel):
    name: str


def make_probe_router() -> APIRouter:
    """Protected test routes: added by the tests only, never in the application."""
    router = APIRouter(prefix="/api/v1/_probe")

    @router.get("/me")
    async def me(user: Annotated[CurrentUser, Depends(require_role("buyer"))]) -> dict[str, Any]:
        return {"sub": user.sub, "roles": sorted(user.roles)}

    @router.get("/admin")
    async def admin(user: Annotated[CurrentUser, Depends(require_role("admin"))]) -> dict[str, str]:
        return {"sub": user.sub}

    @router.post("/body", status_code=201)
    async def body(payload: ProbeBody) -> dict[str, str]:
        return {"name": payload.name}

    @router.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret interne")

    return router


class JwksServer:
    """Fake Keycloak: serves the current JWKS and counts the calls."""

    def __init__(self, *keys: TestKey) -> None:
        self.keys = list(keys)
        self.calls = 0
        self.fail = False
        self.body: Any = None  # if not None, replaces the JWKS (malformed body)

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.calls += 1
        if self.fail:
            return httpx.Response(500)
        if self.body is not None:
            return httpx.Response(200, json=self.body)
        return httpx.Response(200, json={"keys": [k.jwk for k in self.keys]})


@pytest.fixture
def jwks_server(key: TestKey) -> JwksServer:
    return JwksServer(key)


def build_settings(database_url: str = "postgresql+psycopg://u:p@127.0.0.1:1/db") -> Settings:
    return Settings(
        database_url=database_url,
        # Unreachable: the tests inject a fake producer or start a real broker.
        rabbitmq_url="amqp://guest:guest@127.0.0.1:1/",
        issuer=ISSUER,
        jwks_url=JWKS_URL,
        audience=AUDIENCE,
        cors_origin="https://app.test.invalid",
    )


@pytest.fixture
def app(jwks_server: JwksServer) -> FastAPI:
    application = create_app(build_settings())
    jwks = JwksCache(JWKS_URL, 600, 30, transport=httpx.MockTransport(jwks_server.handler))
    application.state.verifier = TokenVerifier(ISSUER, AUDIENCE, jwks)
    application.include_router(make_probe_router())
    return application


@pytest.fixture
async def client(app: FastAPI):  # type: ignore[no-untyped-def]
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://testserver",
    ) as http_client:
        yield http_client


TokenFactory = Callable[..., str]


@pytest.fixture
def make_token(key: TestKey) -> TokenFactory:
    def factory(
        *,
        signing_key: TestKey | None = None,
        algorithm: str = "RS256",
        headers: dict[str, Any] | None = None,
        remove: tuple[str, ...] = (),
        **overrides: Any,
    ) -> str:
        now = int(time.time())
        claims: dict[str, Any] = {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "sub": "user-1",
            "iat": now,
            "exp": now + 300,
            "realm_access": {"roles": ["buyer"]},
        }
        claims.update(overrides)
        for name in remove:
            claims.pop(name, None)
        signer = signing_key or key
        return jwt.encode(
            claims,
            signer.private,
            algorithm=algorithm,
            headers={"kid": signer.kid, **(headers or {})},
        )

    return factory


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


POSTGRES_IMAGE = "postgres:18.4-alpine"  # version chosen for the POC (ADR 0008)


@pytest.fixture(scope="session")
def migrated_database_url() -> Iterator[str]:
    """A real PostgreSQL for the whole test session, schema created by Alembic (`head`)."""
    with PostgresContainer(POSTGRES_IMAGE, driver="psycopg") as container:
        url = container.get_connection_url()
        previous = os.environ.get("DATABASE_URL")
        os.environ["DATABASE_URL"] = url
        try:
            command.upgrade(Config("alembic.ini"), "head")
        finally:
            if previous is None:
                os.environ.pop("DATABASE_URL")
            else:
                os.environ["DATABASE_URL"] = previous
        yield url


@pytest.fixture
def db_url(migrated_database_url: str) -> Iterator[str]:
    """Database emptied before each test."""
    engine = create_engine(migrated_database_url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE messages, conversations, price_history, article_photos, articles, "
                "shops, categories"
            )
        )
    engine.dispose()
    yield migrated_database_url


class RecordingPublisher:
    """Fake producer: keeps the events. `on_publish` runs at the moment of publication
    (to check the database state at that instant); `ok = False` simulates an unavailable broker."""

    def __init__(self) -> None:
        self.events: list[Event] = []
        self.ok = True
        self.on_publish: Callable[[Event], None] | None = None

    async def start(self) -> None:
        pass

    async def close(self) -> None:
        pass

    async def publish(self, event: Event) -> bool:
        if self.on_publish is not None:
            self.on_publish(event)
        if not self.ok:
            return False
        self.events.append(event)
        return True


@pytest.fixture
def publisher() -> RecordingPublisher:
    return RecordingPublisher()


@pytest.fixture
async def db_client(  # type: ignore[no-untyped-def]
    db_url: str, jwks_server: JwksServer, publisher: RecordingPublisher
):
    """HTTP client on the complete application, with real PostgreSQL, fake JWKS and fake broker."""
    application = create_app(build_settings(db_url))
    application.state.publisher = publisher
    jwks = JwksCache(JWKS_URL, 600, 30, transport=httpx.MockTransport(jwks_server.handler))
    application.state.verifier = TokenVerifier(ISSUER, AUDIENCE, jwks)
    async with application.router.lifespan_context(application):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application, raise_app_exceptions=False),
            base_url="http://testserver",
        ) as http_client:
            yield http_client


def roles_headers(make_token: Callable[..., str], sub: str, *roles: str) -> dict[str, str]:
    """Bearer header of a demo user (alice, bob, chloe, admin)."""
    return bearer(make_token(sub=sub, realm_access={"roles": list(roles)}))
