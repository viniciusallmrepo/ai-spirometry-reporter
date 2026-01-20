"""
Medical review workflow schemas.

Defines request/response models for physician review of AI-generated reports.
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field


class ReviewSubmission(BaseModel):
    """
    Physician review submission for a report.

    Used when a physician reviews an AI-generated report and decides to
    approve, reject, or revise it.
    """

    action: Annotated[
        str,
        Field(
            description="Review action: 'approve', 'reject', or 'revise'",
            pattern="^(approve|reject|revise)$",
        ),
    ]
    reviewed_by: Annotated[
        str,
        Field(min_length=1, max_length=200, description="Name or ID of the reviewer"),
    ]
    review_notes: Annotated[
        str | None,
        Field(max_length=2000, description="Optional review notes or feedback"),
    ] = None
    revised_text: Annotated[
        str | None,
        Field(description="Revised report text (required if action='revise')"),
    ] = None

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "action": "approve",
                    "reviewed_by": "Dr. Maria Silva",
                    "review_notes": "Laudo aprovado conforme apresentado.",
                },
                {
                    "action": "revise",
                    "reviewed_by": "Dr. João Santos",
                    "review_notes": "Ajustada conclusão para incluir recomendação de acompanhamento.",
                    "revised_text": "LAUDO DE ESPIROMETRIA\n\n[texto revisado...]",
                },
            ]
        }
    }


class ReviewResponse(BaseModel):
    """
    Response after review submission.

    Contains the updated report status and review details.
    """

    report_id: UUID
    review_status: str
    reviewed_by: str
    reviewed_at: datetime
    review_notes: str | None
    message: str

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "report_id": "123e4567-e89b-12d3-a456-426614174000",
                    "review_status": "approved",
                    "reviewed_by": "Dr. Maria Silva",
                    "reviewed_at": "2026-01-17T14:30:00",
                    "review_notes": "Laudo aprovado conforme.",
                    "message": "Report approved successfully",
                }
            ]
        }
    }


class ReportReviewInfo(BaseModel):
    """
    Detailed report information for review workflow.

    Includes report content, analysis, and current review status.
    """

    report_id: UUID
    exam_id: UUID

    # Report content
    report_text: str
    report_version: str

    # Analysis summary
    pattern: str
    severity: str | None

    # Review workflow
    review_status: str
    reviewed_by: str | None
    reviewed_at: datetime | None
    review_notes: str | None
    revised_text: str | None

    # Timestamps
    created_at: datetime
    updated_at: datetime

    # Patient context (for display)
    patient_name: str | None = None
    patient_age: int | None = None
    exam_date: str | None = None

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "report_id": "123e4567-e89b-12d3-a456-426614174000",
                    "exam_id": "223e4567-e89b-12d3-a456-426614174000",
                    "report_text": "LAUDO DE ESPIROMETRIA...",
                    "report_version": "0.1.0",
                    "pattern": "OBSTRUCTIVE",
                    "severity": "MODERATE",
                    "review_status": "pending",
                    "reviewed_by": None,
                    "reviewed_at": None,
                    "review_notes": None,
                    "revised_text": None,
                    "created_at": "2026-01-17T10:00:00",
                    "updated_at": "2026-01-17T10:00:00",
                    "patient_name": "João Silva",
                    "patient_age": 45,
                    "exam_date": "2026-01-15",
                }
            ]
        }
    }


class PendingReportListItem(BaseModel):
    """
    Summary of a report pending review.

    Used in lists of reports awaiting physician review.
    """

    report_id: UUID
    exam_id: UUID
    patient_name: str
    exam_date: str
    pattern: str
    severity: str | None
    created_at: datetime

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "report_id": "123e4567-e89b-12d3-a456-426614174000",
                    "exam_id": "223e4567-e89b-12d3-a456-426614174000",
                    "patient_name": "Maria Santos",
                    "exam_date": "2026-01-16",
                    "pattern": "RESTRICTIVE",
                    "severity": None,
                    "created_at": "2026-01-16T14:20:00",
                }
            ]
        }
    }
