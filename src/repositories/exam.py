"""
Exam repository for spirometry exam database operations.

Provides CRUD operations and specialized queries for exam data.
"""

from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.database.models import ExamModel
from src.repositories.base import BaseRepository


class ExamRepository(BaseRepository[ExamModel]):
    """
    Repository for spirometry exam data access.

    Provides CRUD operations and exam-specific queries.

    Example:
        ```python
        async with get_db() as session:
            repo = ExamRepository(session)
            exam = await repo.create(
                patient_id=patient.id,
                exam_date=date.today(),
                fvc=3.85,
                fev1=3.10
            )
        ```
    """

    def __init__(self, session: AsyncSession):
        """Initialize exam repository."""
        super().__init__(session, ExamModel)

    async def get_by_patient(
        self, patient_id: UUID, limit: int = 50
    ) -> list[ExamModel]:
        """
        Get all exams for a specific patient.

        Args:
            patient_id: Patient UUID
            limit: Maximum number of exams to return

        Returns:
            List of exams for the patient

        Example:
            ```python
            exams = await repo.get_by_patient(patient_id)
            ```
        """
        result = await self.session.execute(
            select(ExamModel)
            .where(ExamModel.patient_id == patient_id)
            .order_by(ExamModel.exam_date.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_with_reports(self, exam_id: UUID) -> ExamModel | None:
        """
        Get exam with reports loaded.

        Args:
            exam_id: Exam UUID

        Returns:
            Exam with reports relationship loaded

        Example:
            ```python
            exam = await repo.get_with_reports(exam_id)
            if exam:
                for report in exam.reports:
                    print(report.pattern)
            ```
        """
        result = await self.session.execute(
            select(ExamModel)
            .options(selectinload(ExamModel.reports))
            .where(ExamModel.id == exam_id)
        )
        return result.scalar_one_or_none()

    async def get_with_patient(self, exam_id: UUID) -> ExamModel | None:
        """
        Get exam with patient information loaded.

        Args:
            exam_id: Exam UUID

        Returns:
            Exam with patient relationship loaded

        Example:
            ```python
            exam = await repo.get_with_patient(exam_id)
            if exam:
                print(f"Patient: {exam.patient.name}")
            ```
        """
        result = await self.session.execute(
            select(ExamModel)
            .options(selectinload(ExamModel.patient))
            .where(ExamModel.id == exam_id)
        )
        return result.scalar_one_or_none()

    async def get_by_date_range(
        self, start_date: date, end_date: date, limit: int = 100
    ) -> list[ExamModel]:
        """
        Get exams within a date range.

        Args:
            start_date: Start date (inclusive)
            end_date: End date (inclusive)
            limit: Maximum number of exams to return

        Returns:
            List of exams in the date range

        Example:
            ```python
            from datetime import date, timedelta
            today = date.today()
            week_ago = today - timedelta(days=7)
            recent_exams = await repo.get_by_date_range(week_ago, today)
            ```
        """
        result = await self.session.execute(
            select(ExamModel)
            .where(ExamModel.exam_date >= start_date)
            .where(ExamModel.exam_date <= end_date)
            .order_by(ExamModel.exam_date.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_recent_exams(self, limit: int = 20) -> list[ExamModel]:
        """
        Get most recent exams across all patients.

        Args:
            limit: Number of exams to return

        Returns:
            List of recent exams

        Example:
            ```python
            recent = await repo.get_recent_exams(10)
            ```
        """
        result = await self.session.execute(
            select(ExamModel)
            .options(selectinload(ExamModel.patient))
            .order_by(ExamModel.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_by_patient(self, patient_id: UUID) -> int:
        """
        Count total exams for a patient.

        Args:
            patient_id: Patient UUID

        Returns:
            Number of exams

        Example:
            ```python
            count = await repo.count_by_patient(patient_id)
            print(f"Patient has {count} exams")
            ```
        """
        from sqlalchemy import func

        result = await self.session.execute(
            select(func.count())
            .select_from(ExamModel)
            .where(ExamModel.patient_id == patient_id)
        )
        return result.scalar_one()
