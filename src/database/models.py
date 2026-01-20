"""
SQLAlchemy models for spirometry data persistence.

Models:
- PatientModel: Patient demographics
- ExamModel: Spirometry exam data
- ReportModel: Generated reports with medical review status
"""

from datetime import date, datetime
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database.base import Base, TimestampMixin


class PatientModel(Base, TimestampMixin):
    """
    Patient demographic and anthropometric data.

    Stores patient information required for GLI-2012 calculations
    and report generation.
    """

    __tablename__ = "patients"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    sex: Mapped[str] = mapped_column(String(1), nullable=False)  # M or F
    height_cm: Mapped[float] = mapped_column(Float, nullable=False)
    weight_kg: Mapped[float] = mapped_column(Float, nullable=False)

    # Optional fields
    birth_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    cpf: Mapped[Optional[str]] = mapped_column(String(14), nullable=True, unique=True, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)

    # Relationships
    exams: Mapped[list["ExamModel"]] = relationship(
        "ExamModel", back_populates="patient", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Patient(id={self.id}, name='{self.name}', age={self.age})>"


class ExamModel(Base, TimestampMixin):
    """
    Spirometry exam data with measurements and metadata.

    Stores raw spirometry values, equipment info, and exam metadata.
    Links to patient and generated reports.
    """

    __tablename__ = "exams"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    patient_id: Mapped[UUID] = mapped_column(ForeignKey("patients.id"), nullable=False, index=True)
    exam_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today, index=True)

    # Equipment and technician info
    equipment: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    technician: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    # Pre-bronchodilator values (liters and L/s)
    fvc: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fev1: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fev1_fvc_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fef25_75: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pef: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Post-bronchodilator values (optional)
    fvc_post_bd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fev1_post_bd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Quality data (JSON for maneuver-level data)
    quality_grade: Mapped[Optional[str]] = mapped_column(String(1), nullable=True)  # A-F
    quality_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    maneuvers_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # PDF source if uploaded
    source_pdf_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Relationships
    patient: Mapped["PatientModel"] = relationship("PatientModel", back_populates="exams")
    reports: Mapped[list["ReportModel"]] = relationship(
        "ReportModel", back_populates="exam", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Exam(id={self.id}, patient_id={self.patient_id}, date={self.exam_date})>"


class ReportModel(Base, TimestampMixin):
    """
    Generated spirometry report with medical review status.

    Stores AI-generated reports, analysis data, and medical review workflow.
    """

    __tablename__ = "reports"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    exam_id: Mapped[UUID] = mapped_column(ForeignKey("exams.id"), nullable=False, index=True)

    # Report content
    report_text: Mapped[str] = mapped_column(Text, nullable=False)
    report_version: Mapped[str] = mapped_column(String(20), nullable=False)

    # Analysis data (JSON for structured results)
    analysis_data: Mapped[dict] = mapped_column(JSON, nullable=False)

    # Pattern classification results
    pattern: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    severity: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)

    # Reference values (for quick queries)
    fvc_pred: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fev1_pred: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fvc_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fev1_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Medical review workflow
    review_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", index=True
    )  # pending, approved, rejected, revised
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Revised report (if modified by physician)
    revised_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Guidelines used
    guidelines_used: Mapped[list[str]] = mapped_column(JSON, nullable=False)

    # Relationships
    exam: Mapped["ExamModel"] = relationship("ExamModel", back_populates="reports")

    def __repr__(self) -> str:
        return f"<Report(id={self.id}, exam_id={self.exam_id}, status='{self.review_status}')>"
