"""
Database connection and session management for async SQLAlchemy.

Provides database initialization and async session factory.
Supports both SQLite (standalone) and PostgreSQL (production).
"""

from collections.abc import AsyncGenerator
from pathlib import Path

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from src.config import settings
from src.database.base import Base

# Global engine and session factory
_engine: AsyncEngine | None = None
_async_session_factory: async_sessionmaker[AsyncSession] | None = None


def _is_sqlite() -> bool:
    """Check if using SQLite database."""
    return settings.database_url.startswith("sqlite")


def get_engine() -> AsyncEngine:
    """
    Get or create the database engine.

    Returns:
        AsyncEngine instance

    Example:
        ```python
        engine = get_engine()
        ```
    """
    global _engine

    if _engine is None:
        # SQLite-specific configuration
        if _is_sqlite():
            # Ensure data directory exists for SQLite
            db_path = settings.database_url.replace("sqlite+aiosqlite:///", "")
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)

            _engine = create_async_engine(
                settings.database_url,
                echo=settings.database_echo,
                connect_args={"check_same_thread": False},
            )
        else:
            # PostgreSQL configuration
            _engine = create_async_engine(
                settings.database_url,
                echo=settings.database_echo,
                pool_pre_ping=True,  # Verify connections before using
                pool_size=10,
                max_overflow=20,
            )

    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """
    Get or create the async session factory.

    Returns:
        Async session factory

    Example:
        ```python
        factory = get_session_factory()
        async with factory() as session:
            # Use session
            pass
        ```
    """
    global _async_session_factory

    if _async_session_factory is None:
        engine = get_engine()
        _async_session_factory = async_sessionmaker(
            engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    return _async_session_factory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency for FastAPI to get database session.

    Yields:
        AsyncSession for database operations

    Example:
        ```python
        @router.get("/patients")
        async def get_patients(db: AsyncSession = Depends(get_db)):
            result = await db.execute(select(PatientModel))
            return result.scalars().all()
        ```
    """
    session_factory = get_session_factory()

    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db() -> None:
    """
    Initialize database by creating all tables.

    Should be called on application startup.

    Note:
        In production, use Alembic migrations instead of create_all.

    Example:
        ```python
        @app.on_event("startup")
        async def startup():
            await init_db()
        ```
    """
    engine = get_engine()

    async with engine.begin() as conn:
        # Create all tables
        await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    """
    Close database connections.

    Should be called on application shutdown.

    Example:
        ```python
        @app.on_event("shutdown")
        async def shutdown():
            await close_db()
        ```
    """
    global _engine, _async_session_factory

    if _engine is not None:
        await _engine.dispose()
        _engine = None

    _async_session_factory = None
