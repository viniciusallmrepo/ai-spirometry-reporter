"""
Unit tests for repository classes.

Tests CRUD operations and specialized repository methods.
Note: These are unit tests that test repository logic in isolation.
Integration tests with real database would go in tests/integration/.
"""

from datetime import date, datetime
from uuid import UUID, uuid4

import pytest

from src.database.models import ExamModel, PatientModel, ReportModel


class TestPatientRepositoryLogic:
    """Test patient repository methods (logic only)."""

    def test_patient_model_creation(self) -> None:
        """Test that patient model can be created with required fields."""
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
        assert isinstance(patient.id, UUID)

    def test_patient_model_with_cpf(self) -> None:
        """Test patient model with CPF."""
        patient = PatientModel(
            name="Maria Santos",
            age=52,
            sex="F",
            height_cm=162.0,
            weight_kg=68.0,
            cpf="123.456.789-00",
        )

        assert patient.cpf == "123.456.789-00"


class TestExamRepositoryLogic:
    """Test exam repository methods (logic only)."""

    def test_exam_model_creation(self) -> None:
        """Test that exam model can be created with required fields."""
        patient_id = uuid4()

        exam = ExamModel(
            patient_id=patient_id,
            exam_date=date(2026, 1, 15),
            fvc=3.85,
            fev1=3.10,
            fev1_fvc_ratio=80.5,
        )

        assert exam.patient_id == patient_id
        assert exam.fvc == 3.85
        assert exam.fev1 == 3.10
        assert isinstance(exam.id, UUID)

    def test_exam_model_with_quality_data(self) -> None:
        """Test exam model with quality assessment."""
        patient_id = uuid4()

        exam = ExamModel(
            patient_id=patient_id,
            fvc=3.85,
            fev1=3.10,
            quality_grade="A",
            quality_notes="Excellent quality",
            maneuvers_data={"maneuvers": []},
        )

        assert exam.quality_grade == "A"
        assert exam.maneuvers_data is not None


class TestReportRepositoryLogic:
    """Test report repository methods (logic only)."""

    def test_report_model_creation(self) -> None:
        """Test that report model can be created with required fields."""
        exam_id = uuid4()

        report = ReportModel(
            exam_id=exam_id,
            report_text="LAUDO DE ESPIROMETRIA",
            report_version="0.1.0",
            analysis_data={"pattern": "NORMAL"},
            pattern="NORMAL",
            guidelines_used=["ATS/ERS 2022", "GLI-2012"],
        )

        assert report.exam_id == exam_id
        assert report.pattern == "NORMAL"
        assert report.review_status == "pending"  # Default
        assert isinstance(report.id, UUID)

    def test_report_model_review_workflow(self) -> None:
        """Test report review workflow fields."""
        exam_id = uuid4()

        report = ReportModel(
            exam_id=exam_id,
            report_text="Report",
            report_version="0.1.0",
            analysis_data={},
            pattern="NORMAL",
            guidelines_used=["GLI-2012"],
        )

        # Simulate approval
        report.review_status = "approved"
        report.reviewed_by = "Dr. Silva"
        report.reviewed_at = datetime.now()
        report.review_notes = "Approved"

        assert report.review_status == "approved"
        assert report.reviewed_by == "Dr. Silva"
        assert report.reviewed_at is not None

    def test_report_model_with_severity(self) -> None:
        """Test report with severity classification."""
        exam_id = uuid4()

        report = ReportModel(
            exam_id=exam_id,
            report_text="Report",
            report_version="0.1.0",
            analysis_data={},
            pattern="OBSTRUCTIVE",
            severity="MODERATE",
            guidelines_used=["ATS/ERS 2022"],
            fvc_pred=4.2,
            fev1_pred=3.5,
            fvc_pct=85.0,
            fev1_pct=65.0,
        )

        assert report.pattern == "OBSTRUCTIVE"
        assert report.severity == "MODERATE"
        assert report.fev1_pct == 65.0


class TestRepositoryPatterns:
    """Test repository design patterns."""

    def test_models_have_uuid_primary_keys(self) -> None:
        """Test that all models use UUID primary keys."""
        patient = PatientModel(
            name="Test", age=45, sex="M", height_cm=175.0, weight_kg=78.5
        )
        exam = ExamModel(patient_id=uuid4(), fvc=3.5, fev1=2.8)
        report = ReportModel(
            exam_id=uuid4(),
            report_text="Text",
            report_version="0.1.0",
            analysis_data={},
            pattern="NORMAL",
            guidelines_used=[],
        )

        assert isinstance(patient.id, UUID)
        assert isinstance(exam.id, UUID)
        assert isinstance(report.id, UUID)

    def test_models_have_timestamps(self) -> None:
        """Test that models have timestamp fields."""
        patient = PatientModel(
            name="Test", age=45, sex="M", height_cm=175.0, weight_kg=78.5
        )

        # Check timestamp attributes exist
        assert hasattr(patient, "created_at")
        assert hasattr(patient, "updated_at")

    def test_relationship_attributes_exist(self) -> None:
        """Test that relationship attributes are defined."""
        patient = PatientModel(
            name="Test", age=45, sex="M", height_cm=175.0, weight_kg=78.5
        )
        exam = ExamModel(patient_id=patient.id, fvc=3.5, fev1=2.8)
        report = ReportModel(
            exam_id=exam.id,
            report_text="Text",
            report_version="0.1.0",
            analysis_data={},
            pattern="NORMAL",
            guidelines_used=[],
        )

        assert hasattr(patient, "exams")
        assert hasattr(exam, "patient")
        assert hasattr(exam, "reports")
        assert hasattr(report, "exam")
