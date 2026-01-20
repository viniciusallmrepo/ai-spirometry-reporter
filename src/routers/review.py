"""
Medical review endpoints for physician validation of AI-generated reports.

Provides REST API for the medical review workflow:
- Get report for review
- Submit review (approve/reject/revise)
- List pending reports
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.connection import get_db
from src.repositories.report import ReportRepository
from src.schemas.review import (
    PendingReportListItem,
    ReportReviewInfo,
    ReviewResponse,
    ReviewSubmission,
)

router = APIRouter(
    prefix="/reports",
    tags=["review"],
)


@router.get(
    "/pending",
    response_model=list[PendingReportListItem],
    summary="Get pending reports for review",
    description="""
    Get list of reports pending physician review.

    Returns reports ordered by creation time (oldest first) to ensure
    fair review queue processing.

    Use this endpoint to populate the review queue in the physician interface.
    """,
)
async def get_pending_reports(
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
) -> list[PendingReportListItem]:
    """
    Get reports pending medical review.

    Args:
        limit: Maximum number of reports to return (default: 50)
        db: Database session

    Returns:
        List of pending reports with patient and exam context

    Example:
        ```bash
        curl http://localhost:8000/reports/pending?limit=10
        ```
    """
    repo = ReportRepository(db)
    pending_reports = await repo.get_pending_reviews(limit=limit)

    # Build response with patient context
    result = []
    for report in pending_reports:
        # Eager loading should have loaded exam and patient
        patient = report.exam.patient if report.exam else None

        result.append(
            PendingReportListItem(
                report_id=report.id,
                exam_id=report.exam_id,
                patient_name=patient.name if patient else "Unknown",
                exam_date=str(report.exam.exam_date) if report.exam else "Unknown",
                pattern=report.pattern,
                severity=report.severity,
                created_at=report.created_at,
            )
        )

    return result


@router.get(
    "/{report_id}/review",
    response_model=ReportReviewInfo,
    summary="Get report for review",
    description="""
    Get detailed report information for physician review.

    Returns:
    - Full report text (AI-generated and revised if applicable)
    - Analysis summary (pattern, severity)
    - Current review status
    - Patient and exam context

    Use this endpoint to display the report in the review interface.
    """,
)
async def get_report_for_review(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> ReportReviewInfo:
    """
    Get report details for review.

    Args:
        report_id: Report UUID
        db: Database session

    Returns:
        Detailed report information for review

    Raises:
        HTTPException: 404 if report not found

    Example:
        ```bash
        curl http://localhost:8000/reports/{report_id}/review
        ```
    """
    repo = ReportRepository(db)
    report = await repo.get_with_exam(report_id)

    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report {report_id} not found",
        )

    # Get patient context
    patient = report.exam.patient if report.exam else None

    return ReportReviewInfo(
        report_id=report.id,
        exam_id=report.exam_id,
        report_text=report.report_text,
        report_version=report.version,
        pattern=report.pattern,
        severity=report.severity,
        review_status=report.review_status,
        reviewed_by=report.reviewed_by,
        reviewed_at=report.reviewed_at,
        review_notes=report.review_notes,
        revised_text=report.revised_text,
        created_at=report.created_at,
        updated_at=report.updated_at,
        patient_name=patient.name if patient else None,
        patient_age=patient.age if patient else None,
        exam_date=str(report.exam.exam_date) if report.exam else None,
    )


@router.put(
    "/{report_id}/review",
    response_model=ReviewResponse,
    summary="Submit medical review",
    description="""
    Submit physician review for a report.

    Actions:
    - **approve**: Accept AI-generated report as-is
    - **reject**: Reject report (requires review_notes explaining why)
    - **revise**: Accept with modifications (requires revised_text)

    Workflow:
    1. Physician reviews AI-generated report
    2. Makes decision (approve/reject/revise)
    3. Submits review via this endpoint
    4. System updates report status and timestamps

    Approved and revised reports can be used for:
    - RAG similarity search (few-shot learning)
    - Fine-tuning data collection
    - Quality metrics and model improvement
    """,
)
async def submit_review(
    report_id: UUID,
    review: ReviewSubmission,
    db: AsyncSession = Depends(get_db),
) -> ReviewResponse:
    """
    Submit physician review for a report.

    Args:
        report_id: Report UUID
        review: Review submission data
        db: Database session

    Returns:
        Review response with updated status

    Raises:
        HTTPException: 404 if report not found
        HTTPException: 400 if validation fails

    Example:
        ```bash
        curl -X PUT http://localhost:8000/reports/{id}/review \\
          -H "Content-Type: application/json" \\
          -d '{
            "action": "approve",
            "reviewed_by": "Dr. Silva",
            "review_notes": "Approved"
          }'
        ```
    """
    repo = ReportRepository(db)

    # Validate revise action has revised_text
    if review.action == "revise" and not review.revised_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="revised_text is required when action='revise'",
        )

    # Validate reject action has review_notes
    if review.action == "reject" and not review.review_notes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="review_notes is required when action='reject'",
        )

    # Process review based on action
    updated_report = None

    if review.action == "approve":
        updated_report = await repo.approve_report(
            report_id=report_id,
            reviewed_by=review.reviewed_by,
            review_notes=review.review_notes,
        )
        message = "Report approved successfully"

    elif review.action == "reject":
        updated_report = await repo.reject_report(
            report_id=report_id,
            reviewed_by=review.reviewed_by,
            review_notes=review.review_notes,  # type: ignore
        )
        message = "Report rejected successfully"

    elif review.action == "revise":
        updated_report = await repo.revise_report(
            report_id=report_id,
            revised_text=review.revised_text,  # type: ignore
            reviewed_by=review.reviewed_by,
            review_notes=review.review_notes,
        )
        message = "Report revised successfully"

    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid action: {review.action}",
        )

    if updated_report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report {report_id} not found",
        )

    await db.commit()

    return ReviewResponse(
        report_id=updated_report.id,
        review_status=updated_report.review_status,
        reviewed_by=updated_report.reviewed_by,  # type: ignore
        reviewed_at=updated_report.reviewed_at,  # type: ignore
        review_notes=updated_report.review_notes,
        message=message,
    )


@router.get(
    "/statistics/by-status",
    summary="Get review statistics",
    description="""
    Get counts of reports by review status.

    Useful for dashboard metrics showing:
    - How many reports are pending review
    - How many have been approved/rejected/revised
    - Review workflow throughput

    Example response:
    ```json
    {
      "pending": 15,
      "approved": 234,
      "rejected": 8,
      "revised": 42
    }
    ```
    """,
)
async def get_review_statistics(
    db: AsyncSession = Depends(get_db),
) -> dict[str, int]:
    """
    Get report counts by review status.

    Args:
        db: Database session

    Returns:
        Dictionary with counts for each status

    Example:
        ```bash
        curl http://localhost:8000/reports/statistics/by-status
        ```
    """
    repo = ReportRepository(db)

    pending_count = await repo.count_by_status("pending")
    approved_count = await repo.count_by_status("approved")
    rejected_count = await repo.count_by_status("rejected")
    revised_count = await repo.count_by_status("revised")

    return {
        "pending": pending_count,
        "approved": approved_count,
        "rejected": rejected_count,
        "revised": revised_count,
    }
