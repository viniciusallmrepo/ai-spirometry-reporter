"""
Patient repository for database operations.

Provides CRUD operations and specialized queries for patient data.
"""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.database.models import PatientModel
from src.repositories.base import BaseRepository


class PatientRepository(BaseRepository[PatientModel]):
    """
    Repository for patient data access.

    Provides CRUD operations and patient-specific queries.

    Example:
        ```python
        async with get_db() as session:
            repo = PatientRepository(session)
            patient = await repo.create(
                name="João Silva",
                age=45,
                sex="M",
                height_cm=175.0,
                weight_kg=78.5
            )
        ```
    """

    def __init__(self, session: AsyncSession):
        """Initialize patient repository."""
        super().__init__(session, PatientModel)

    async def get_by_cpf(self, cpf: str) -> PatientModel | None:
        """
        Get patient by CPF (Brazilian ID number).

        Args:
            cpf: Patient's CPF

        Returns:
            Patient model or None if not found

        Example:
            ```python
            patient = await repo.get_by_cpf("123.456.789-00")
            ```
        """
        result = await self.session.execute(
            select(PatientModel).where(PatientModel.cpf == cpf)
        )
        return result.scalar_one_or_none()

    async def search_by_name(
        self, name_query: str, limit: int = 20
    ) -> list[PatientModel]:
        """
        Search patients by name (case-insensitive partial match).

        Args:
            name_query: Name search query
            limit: Maximum results to return

        Returns:
            List of matching patients

        Example:
            ```python
            patients = await repo.search_by_name("Silva")
            ```
        """
        result = await self.session.execute(
            select(PatientModel)
            .where(PatientModel.name.ilike(f"%{name_query}%"))
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_with_exams(self, patient_id: UUID) -> PatientModel | None:
        """
        Get patient with their exams loaded.

        Args:
            patient_id: Patient UUID

        Returns:
            Patient with exams relationship loaded

        Example:
            ```python
            patient = await repo.get_with_exams(patient_id)
            if patient:
                for exam in patient.exams:
                    print(exam.exam_date)
            ```
        """
        result = await self.session.execute(
            select(PatientModel)
            .options(selectinload(PatientModel.exams))
            .where(PatientModel.id == patient_id)
        )
        return result.scalar_one_or_none()

    async def get_recent_patients(self, limit: int = 10) -> list[PatientModel]:
        """
        Get most recently created patients.

        Args:
            limit: Number of patients to return

        Returns:
            List of recent patients

        Example:
            ```python
            recent = await repo.get_recent_patients(5)
            ```
        """
        result = await self.session.execute(
            select(PatientModel)
            .order_by(PatientModel.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
