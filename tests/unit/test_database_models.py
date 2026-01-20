"""
Unit tests for database models.

Tests model creation, relationships, and basic validation.
"""

from datetime import date, datetime
from uuid import UUID

import pytest

from src.database.models import ExamModel, PatientModel, ReportModel


class TestPatientModel:
    """Test PatientModel creation and fields."""

    def test_create_patient_model(self) -> None:
        """Test creating a patient model instance."""
        patient = PatientModel(
            name="João Silva",
            age=45,
            sex="M",
            height_cm=175.0,
            weight_kg=78.5,
        )

        assert patient.name == "João Silva"
        assert patient.age == 45
        assert patient.sex == "M"
        assert patient.height_cm == 175.0
        assert patient.weight_kg == 78.5
        assert isinstance(patient.id, UUID)

    def test_patient_optional_fields(self) -> None:
        """Test patient model with optional fields."""
        patient = PatientModel(
            name="Maria Santos",
            age=52,
            sex="F",
            height_cm=162.0,
            weight_kg=68.0,
            cpf="123.456.789-00",
            email="maria@example.com",
            phone="(11) 98765-4321",
        )

        assert patient.cpf == "123.456.789-00"
        assert patient.email == "maria@example.com"
        assert patient.phone == "(11) 98765-4321"

    def test_patient_repr(self) -> None:
        """Test patient model string representation."""
        patient = PatientModel(
            name="Test Patient",
            age=40,
            sex="M",
            height_cm=170.0,
            weight_kg=75.0,
        )

        repr_str = repr(patient)
        assert "Patient" in repr_str
        assert "Test Patient" in repr_str
        assert "40" in repr_str


class TestExamModel:
    """Test ExamModel creation and fields."""

    def test_create_exam_model(self) -> None:
        """Test creating an exam model instance."""
        patient = PatientModel(
            name="Test",
            age=45,
            sex="M",
            height_cm=175.0,
            weight_kg=78.5,
        )

        exam = ExamModel(
            patient_id=patient.id,
            exam_date=date(2026, 1, 15),
            fvc=3.85,
            fev1=3.10,
            fev1_fvc_ratio=80.5,
        )

        assert exam.patient_id == patient.id
        assert exam.exam_date == date(2026, 1, 15)
        assert exam.fvc == 3.85
        assert exam.fev1 == 3.10
        assert exam.fev1_fvc_ratio == 80.5
        assert isinstance(exam.id, UUID)

    def test_exam_with_post_bd_values(self) -> None:
        """Test exam model with post-bronchodilator values."""
        patient_id = UUID("12345678-1234-5678-1234-567812345678")

        exam = ExamModel(
            patient_id=patient_id,
            fvc=3.5,
            fev1=2.0,
            fvc_post_bd=3.6,
            fev1_post_bd=2.3,
        )

        assert exam.fvc_post_bd == 3.6
        assert exam.fev1_post_bd == 2.3

    def test_exam_with_quality_data(self) -> None:
        """Test exam model with quality assessment data."""
        patient_id = UUID("12345678-1234-5678-1234-567812345678")

        maneuvers = [
            {"fvc": 3.85, "fev1": 3.10, "is_acceptable": True},
            {"fvc": 3.92, "fev1": 3.15, "is_acceptable": True},
            {"fvc": 3.88, "fev1": 3.12, "is_acceptable": True},
        ]

        exam = ExamModel(
            patient_id=patient_id,
            fvc=3.92,
            fev1=3.15,
            quality_grade="A",
            quality_notes="Exame de excelente qualidade",
            maneuvers_data={"maneuvers": maneuvers},
        )

        assert exam.quality_grade == "A"
        assert "excelente" in exam.quality_notes
        assert len(exam.maneuvers_data["maneuvers"]) == 3


class TestReportModel:
    """Test ReportModel creation and fields."""

    def test_create_report_model(self) -> None:
        """Test creating a report model instance."""
        exam_id = UUID("12345678-1234-5678-1234-567812345678")

        report = ReportModel(
            exam_id=exam_id,
            report_text="LAUDO DE ESPIROMETRIA\n...",
            report_version="0.1.0",
            analysis_data={
                "pattern": "NORMAL",
                "severity": None,
            },
            pattern="NORMAL",
            guidelines_used=["ATS/ERS 2022", "GLI-2012"],
        )

        assert report.exam_id == exam_id
        assert "LAUDO" in report.report_text
        assert report.report_version == "0.1.0"
        assert report.pattern == "NORMAL"
        assert report.review_status == "pending"  # Default
        assert isinstance(report.id, UUID)

    def test_report_with_review_data(self) -> None:
        """Test report model with medical review data."""
        exam_id = UUID("12345678-1234-5678-1234-567812345678")

        report = ReportModel(
            exam_id=exam_id,
            report_text="Report text",
            report_version="0.1.0",
            analysis_data={"pattern": "OBSTRUCTIVE"},
            pattern="OBSTRUCTIVE",
            severity="MODERATE",
            guidelines_used=["ATS/ERS 2022"],
            review_status="approved",
            reviewed_by="Dr. Silva",
            reviewed_at=datetime(2026, 1, 17, 10, 30),
            review_notes="Laudo aprovado sem modificações",
        )

        assert report.review_status == "approved"
        assert report.reviewed_by == "Dr. Silva"
        assert report.review_notes == "Laudo aprovado sem modificações"
        assert report.reviewed_at is not None

    def test_report_with_reference_values(self) -> None:
        """Test report model with reference values for queries."""
        exam_id = UUID("12345678-1234-5678-1234-567812345678")

        report = ReportModel(
            exam_id=exam_id,
            report_text="Report",
            report_version="0.1.0",
            analysis_data={},
            pattern="NORMAL",
            guidelines_used=["GLI-2012"],
            fvc_pred=4.2,
            fev1_pred=3.5,
            fvc_pct=92.0,
            fev1_pct=89.0,
        )

        assert report.fvc_pred == 4.2
        assert report.fev1_pred == 3.5
        assert report.fvc_pct == 92.0
        assert report.fev1_pct == 89.0


class TestModelRelationships:
    """Test relationships between models."""

    def test_patient_exam_relationship_attributes(self) -> None:
        """Test that relationship attributes exist."""
        patient = PatientModel(
            name="Test",
            age=45,
            sex="M",
            height_cm=175.0,
            weight_kg=78.5,
        )

        # Check relationship attribute exists
        assert hasattr(patient, "exams")

    def test_exam_report_relationship_attributes(self) -> None:
        """Test that exam-report relationship attributes exist."""
        exam = ExamModel(
            patient_id=UUID("12345678-1234-5678-1234-567812345678"),
            fvc=3.5,
            fev1=2.8,
        )

        # Check relationship attributes exist
        assert hasattr(exam, "patient")
        assert hasattr(exam, "reports")
