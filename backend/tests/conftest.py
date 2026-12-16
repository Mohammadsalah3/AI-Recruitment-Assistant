import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.database.session import get_db
from app.main import app


@pytest_asyncio.fixture
async def db_session():
    # A fresh engine per test (rather than the app's module-level singleton) avoids asyncpg
    # connections becoming bound to a stale event loop across pytest-asyncio's function-scoped loops.
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    async with engine.connect() as connection:
        await connection.begin()
        async_session = async_sessionmaker(
            bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        async with async_session() as session:
            yield session
        await connection.rollback()
    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test/api/v1") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def _rate_limits_off_by_default(monkeypatch):
    # Every test client shares one IP, so rate limits would make unrelated tests flaky. Tests that
    # exercise limiting turn them back on explicitly.
    from app.api.rate_limit import limiter

    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", False)
    limiter.reset()
    yield
    limiter.reset()
