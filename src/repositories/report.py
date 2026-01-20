"""
Report repository for spirometry report database operations.

Provides CRUD operations and specialized queries for report data including
medical review workflow management.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.database.models import ReportModel
from src.repositories.base import BaseRepository


class ReportRepository(BaseRepository[ReportModel]):
    """
    Repository for spirometry report data access.

    Provides CRUD operations and report-specific queries including
    medical review workflow management.

    Example:
        ```python
        async with get_db() as session:
            repo = ReportRepository(session)
            report = await repo.create(
                exam_id=exam.id,
                report_text="LAUDO...",
                report_version="0.1.0",
                analysis_data={...},
                pattern="NORMAL",
                guidelines_used=["ATS/ERS 2022"]
            )
        ```
    """

    def __init__(self, session: AsyncSession):
        """Initialize report repository."""
        super().__init__(session, ReportModel)

    async def get_by_exam(self, exam_id: UUID) -> list[ReportModel]:
        """
        Get all reports for a specific exam.

        Args:
            exam_id: Exam UUID

        Returns:
            List of reports for the exam

        Example:
            ```python
            reports = await repo.get_by_exam(exam_id)
            ```
        """
        result = await self.session.execute(
            select(ReportModel)
            .where(ReportModel.exam_id == exam_id)
            .order_by(ReportModel.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_with_exam(self, report_id: UUID) -> ReportModel | None:
        """
        Get report with exam information loaded.

        Args:
            report_id: Report UUID

        Returns:
            Report with exam relationship loaded

        Example:
            ```python
            report = await repo.get_with_exam(report_id)
            if report:
                print(f"Exam date: {report.exam.exam_date}")
            ```
        """
        result = await self.session.execute(
            select(ReportModel)
            .options(selectinload(ReportModel.exam))
            .where(ReportModel.id == report_id)
        )
        return result.scalar_one_or_none()

    async def get_pending_reviews(self, limit: int = 50) -> list[ReportModel]:
        """
        Get reports pending medical review.

        Args:
            limit: Maximum number of reports to return

        Returns:
            List of reports with status 'pending'

        Example:
            ```python
            pending = await repo.get_pending_reviews()
            for report in pending:
                print(f"Report {report.id} needs review")
            ```
        """
        result = await self.session.execute(
            select(ReportModel)
            .options(selectinload(ReportModel.exam))
            .where(ReportModel.review_status == "pending")
            .order_by(ReportModel.created_at.asc())  # Oldest first
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_by_review_status(
        self, status: str, limit: int = 100
    ) -> list[ReportModel]:
        """
        Get reports by review status.

        Args:
            status: Review status (pending, approved, rejected, revised)
            limit: Maximum number of reports to return

        Returns:
            List of reports with the specified status

        Example:
            ```python
            approved = await repo.get_by_review_status("approved")
            ```
        """
        result = await self.session.execute(
            select(ReportModel)
            .where(ReportModel.review_status == status)
            .order_by(ReportModel.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_by_pattern(
        self, pattern: str, limit: int = 100
    ) -> list[ReportModel]:
        """
        Get reports by ventilatory pattern.

        Args:
            pattern: Ventilatory pattern (NORMAL, OBSTRUCTIVE, RESTRICTIVE, MIXED)
            limit: Maximum number of reports to return

        Returns:
            List of reports with the specified pattern

        Example:
            ```python
            obstructive_reports = await repo.get_by_pattern("OBSTRUCTIVE")
            ```
        """
        result = await self.session.execute(
            select(ReportModel)
            .where(ReportModel.pattern == pattern)
            .order_by(ReportModel.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def approve_report(
        self,
        report_id: UUID,
        reviewed_by: str,
        review_notes: str | None = None,
    ) -> ReportModel | None:
        """
        Approve a report (medical review workflow).

        Args:
            report_id: Report UUID
            reviewed_by: Name/ID of the reviewer
            review_notes: Optional review notes

        Returns:
            Updated report or None if not found

        Example:
            ```python
            report = await repo.approve_report(
                report_id,
                reviewed_by="Dr. Silva",
                review_notes="Laudo aprovado conforme."
            )
            ```
        """
        report = await self.get_by_id(report_id)
        if report is None:
            return None

        report.review_status = "approved"
        report.reviewed_by = reviewed_by
        report.reviewed_at = datetime.now()
        report.review_notes = review_notes

        await self.session.flush()
        await self.session.refresh(report)
        return report

    async def reject_report(
        self,
        report_id: UUID,
        reviewed_by: str,
        review_notes: str,
    ) -> ReportModel | None:
        """
        Reject a report (medical review workflow).

        Args:
            report_id: Report UUID
            reviewed_by: Name/ID of the reviewer
            review_notes: Reason for rejection (required)

        Returns:
            Updated report or None if not found

        Example:
            ```python
            report = await repo.reject_report(
                report_id,
                reviewed_by="Dr. Silva",
                review_notes="Valores de referência incorretos."
            )
            ```
        """
        report = await self.get_by_id(report_id)
        if report is None:
            return None

        report.review_status = "rejected"
        report.reviewed_by = reviewed_by
        report.reviewed_at = datetime.now()
        report.review_notes = review_notes

        await self.session.flush()
        await self.session.refresh(report)
        return report

    async def revise_report(
        self,
        report_id: UUID,
        revised_text: str,
        reviewed_by: str,
        review_notes: str | None = None,
    ) -> ReportModel | None:
        """
        Revise a report with physician edits (medical review workflow).

        Args:
            report_id: Report UUID
            revised_text: Revised report text
            reviewed_by: Name/ID of the reviewer
            review_notes: Optional revision notes

        Returns:
            Updated report or None if not found

        Example:
            ```python
            report = await repo.revise_report(
                report_id,
                revised_text="LAUDO REVISADO...",
                reviewed_by="Dr. Silva",
                review_notes="Conclusão ajustada."
            )
            ```
        """
        report = await self.get_by_id(report_id)
        if report is None:
            return None

        report.review_status = "revised"
        report.revised_text = revised_text
        report.reviewed_by = reviewed_by
        report.reviewed_at = datetime.now()
        report.review_notes = review_notes

        await self.session.flush()
        await self.session.refresh(report)
        return report

    async def get_approved_reports_for_training(
        self, limit: int = 1000
    ) -> list[ReportModel]:
        """
        Get approved reports for fine-tuning/RAG.

        Args:
            limit: Maximum number of reports to return

        Returns:
            List of approved reports

        Example:
            ```python
            training_data = await repo.get_approved_reports_for_training()
            ```
        """
        result = await self.session.execute(
            select(ReportModel)
            .options(selectinload(ReportModel.exam))
            .where(ReportModel.review_status == "approved")
            .order_by(ReportModel.reviewed_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_by_status(self, status: str) -> int:
        """
        Count reports by review status.

        Args:
            status: Review status

        Returns:
            Number of reports with the status

        Example:
            ```python
            pending_count = await repo.count_by_status("pending")
            ```
        """
        from sqlalchemy import func

        result = await self.session.execute(
            select(func.count())
            .select_from(ReportModel)
            .where(ReportModel.review_status == status)
        )
        return result.scalar_one()
