"""Report output schemas for spirometry interpretation."""

from datetime import datetime

from pydantic import BaseModel, Field

from src.schemas.analysis import SpirometryAnalysis
from src.schemas.input import SpirometryInput


class SpirometryReport(BaseModel):
    """
    Complete spirometry report with formatted text output.

    Contains the full medical report in Brazilian Portuguese,
    along with structured analysis data and metadata.
    """

    # Report content
    report_text: str = Field(
        description="Complete formatted medical report in Portuguese"
    )

    # Structured data
    input_data: SpirometryInput = Field(
        description="Original input data used for analysis"
    )
    analysis: SpirometryAnalysis = Field(
        description="Structured analysis results"
    )

    # Metadata
    report_id: str | None = Field(
        None,
        description="Unique identifier for the report (UUID)",
    )
    generated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when report was generated (UTC)",
    )
    version: str = Field(
        default="0.1.0",
        description="System version used to generate report",
    )
    guidelines_used: list[str] = Field(
        default=["ATS/ERS 2022", "SBPT", "GLI-2012"],
        description="Medical guidelines and reference equations used",
    )

    # Review status (for medical review workflow)
    reviewed_by: str | None = Field(
        None,
        max_length=200,
        description="Name of physician who reviewed the report",
    )
    reviewed_at: datetime | None = Field(
        None,
        description="Timestamp of medical review",
    )
    review_status: str | None = Field(
        None,
        description="Review status: pending, approved, rejected",
    )
    review_notes: str | None = Field(
        None,
        max_length=2000,
        description="Physician's review notes or modifications",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "report_text": "LAUDO DE ESPIROMETRIA\n\nIDENTIFICAÇÃO...",
                    "input_data": {
                        "patient": {
                            "name": "Maria Santos",
                            "age": 52,
                            "sex": "F",
                            "height_cm": 162.0,
                            "weight_kg": 68.0,
                        },
                        "values": {
                            "fvc": 2.85,
                            "fev1": 1.95,
                            "fev1_fvc_ratio": 68.4,
                        },
                    },
                    "analysis": {
                        "pattern": "OBSTRUCTIVE",
                        "severity": "MODERATE",
                        "quality_grade": "A",
                    },
                    "generated_at": "2026-01-17T10:30:00Z",
                    "version": "0.1.0",
                    "guidelines_used": ["ATS/ERS 2022", "SBPT", "GLI-2012"],
                }
            ]
        }
    }


class ReportListItem(BaseModel):
    """
    Minimal report information for list endpoints.

    Used when returning multiple reports to reduce payload size.
    """

    report_id: str
    patient_name: str
    exam_date: datetime | None
    pattern: str
    severity: str | None
    generated_at: datetime
    reviewed: bool = False

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "report_id": "550e8400-e29b-41d4-a716-446655440000",
                    "patient_name": "Maria Santos",
                    "exam_date": "2026-01-15T00:00:00Z",
                    "pattern": "OBSTRUCTIVE",
                    "severity": "MODERATE",
                    "generated_at": "2026-01-17T10:30:00Z",
                    "reviewed": True,
                }
            ]
        }
    }


class ReviewSubmission(BaseModel):
    """
    Schema for submitting medical review of a report.

    Used by physicians to approve, reject, or modify AI-generated reports.
    """

    status: str = Field(
        description="Review status: approved, rejected, modified"
    )
    reviewed_by: str = Field(
        min_length=1,
        max_length=200,
        description="Name of reviewing physician",
    )
    notes: str | None = Field(
        None,
        max_length=2000,
        description="Review notes or justification",
    )
    modified_report_text: str | None = Field(
        None,
        description="Modified report text if physician made changes",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "status": "approved",
                    "reviewed_by": "Dr. João Carvalho (CRM 12345)",
                    "notes": "Análise e interpretação adequadas. Laudo aprovado.",
                }
            ]
        }
    }
