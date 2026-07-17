from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from config import settings

# 1. CRITICAL: Ensure settings.DATABASE_URL starts with an async driver prefix
# E.g., "postgresql+asyncpg://user:password@localhost:5432/orders_db"
# If it is missing "+asyncpg", modify your config load file to add it.

engine = create_async_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    echo=False
)

# 2. Use async_sessionmaker and explicitly declare the AsyncSession class
SessionLocal = async_sessionmaker(
    autoflush=False,
    autocommit=False,
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False  # Crucial for microservices so models don't expire after commits
)

# 3. Modern Declarative Base syntax for modern SQLAlchemy
class Base(DeclarativeBase):
    pass

# 4. Correctly structured Async DB dependency generator
async def get_db():
    async with SessionLocal() as db:
        try:
            yield db
        finally:
            await db.close()
