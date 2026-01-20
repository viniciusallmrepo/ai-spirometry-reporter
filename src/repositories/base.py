"""
Base repository class with common CRUD operations.

Provides generic database operations that can be inherited by specific repositories.
"""

from typing import Generic, TypeVar
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.base import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    """
    Base repository with common CRUD operations.

    Provides generic methods for Create, Read, Update, Delete operations
    that can be inherited by specific model repositories.

    Type Parameters:
        ModelType: The SQLAlchemy model class

    Example:
        ```python
        class PatientRepository(BaseRepository[PatientModel]):
            def __init__(self, session: AsyncSession):
                super().__init__(session, PatientModel)
        ```
    """

    def __init__(self, session: AsyncSession, model: type[ModelType]):
        """
        Initialize repository with database session and model.

        Args:
            session: Async SQLAlchemy session
            model: SQLAlchemy model class
        """
        self.session = session
        self.model = model

    async def create(self, **kwargs) -> ModelType:
        """
        Create a new record.

        Args:
            **kwargs: Field values for the new record

        Returns:
            Created model instance

        Example:
            ```python
            patient = await repo.create(
                name="João Silva",
                age=45,
                sex="M",
                height_cm=175.0,
                weight_kg=78.5
            )
            ```
        """
        instance = self.model(**kwargs)
        self.session.add(instance)
        await self.session.flush()
        await self.session.refresh(instance)
        return instance

    async def get_by_id(self, id: UUID) -> ModelType | None:
        """
        Get a record by its ID.

        Args:
            id: UUID of the record

        Returns:
            Model instance or None if not found

        Example:
            ```python
            patient = await repo.get_by_id(patient_id)
            if patient:
                print(patient.name)
            ```
        """
        result = await self.session.execute(
            select(self.model).where(self.model.id == id)
        )
        return result.scalar_one_or_none()

    async def get_all(self, limit: int = 100, offset: int = 0) -> list[ModelType]:
        """
        Get all records with pagination.

        Args:
            limit: Maximum number of records to return (default: 100)
            offset: Number of records to skip (default: 0)

        Returns:
            List of model instances

        Example:
            ```python
            patients = await repo.get_all(limit=50, offset=0)
            ```
        """
        result = await self.session.execute(
            select(self.model).limit(limit).offset(offset)
        )
        return list(result.scalars().all())

    async def update(self, id: UUID, **kwargs) -> ModelType | None:
        """
        Update a record by ID.

        Args:
            id: UUID of the record to update
            **kwargs: Fields to update

        Returns:
            Updated model instance or None if not found

        Example:
            ```python
            updated_patient = await repo.update(
                patient_id,
                weight_kg=80.0
            )
            ```
        """
        instance = await self.get_by_id(id)
        if instance is None:
            return None

        for key, value in kwargs.items():
            if hasattr(instance, key):
                setattr(instance, key, value)

        await self.session.flush()
        await self.session.refresh(instance)
        return instance

    async def delete(self, id: UUID) -> bool:
        """
        Delete a record by ID.

        Args:
            id: UUID of the record to delete

        Returns:
            True if deleted, False if not found

        Example:
            ```python
            success = await repo.delete(patient_id)
            ```
        """
        instance = await self.get_by_id(id)
        if instance is None:
            return False

        await self.session.delete(instance)
        await self.session.flush()
        return True

    async def count(self) -> int:
        """
        Count total records.

        Returns:
            Total number of records

        Example:
            ```python
            total = await repo.count()
            print(f"Total patients: {total}")
            ```
        """
        from sqlalchemy import func

        result = await self.session.execute(
            select(func.count()).select_from(self.model)
        )
        return result.scalar_one()
