"""
Unit tests for Pydantic schemas.

Tests validate:
1. Correct input validation and range checking
2. Field constraints (min/max, patterns)
3. Custom validators
4. Serialization/deserialization
5. Edge cases and error handling
"""

from datetime import date, datetime

import pytest
from pydantic import ValidationError

from src.schemas import (
    BDResponseData,
    BronchodilatorResponse,
    PatientData,
    Percentages,
    QualityGrade,
    ReferenceValues,
    Sex,
    Severity,
    SpirometryAnalysis,
    SpirometryInput,
    SpirometryReport,
    SpirometryValues,
    VentilatoryPattern,
    ZScores,
)


class TestPatientData:
    """Test PatientData schema validation."""

    def test_valid_patient_data(self) -> None:
        """Test creation with valid patient data."""
        patient = PatientData(
            name="João Silva",
            age=45,
            sex=Sex.MALE,
            height_cm=175.0,
            weight_kg=78.5,
        )
        assert patient.name == "João Silva"
        assert patient.age == 45
        assert patient.sex == Sex.MALE

    def test_age_below_minimum(self) -> None:
        """Test that age below 3 is rejected (GLI-2012 minimum)."""
        with pytest.raises(ValidationError) as exc_info:
            PatientData(
                name="Criança",
                age=2,
                sex=Sex.MALE,
                height_cm=90.0,
                weight_kg=15.0,
            )
        errors = exc_info.value.errors()
        assert any(e["loc"] == ("age",) for e in errors)

    def test_age_above_maximum(self) -> None:
        """Test that age above 95 is rejected (GLI-2012 maximum)."""
        with pytest.raises(ValidationError) as exc_info:
            PatientData(
                name="Idoso",
                age=96,
                sex=Sex.FEMALE,
                height_cm=160.0,
                weight_kg=65.0,
            )
        errors = exc_info.value.errors()
        assert any(e["loc"] == ("age",) for e in errors)

    def test_height_validation(self) -> None:
        """Test height range validation."""
        with pytest.raises(ValidationError):
            PatientData(
                name="Test",
                age=40,
                sex=Sex.MALE,
                height_cm=30.0,  # Too short
                weight_kg=70.0,
            )

        with pytest.raises(ValidationError):
            PatientData(
                name="Test",
                age=40,
                sex=Sex.MALE,
                height_cm=300.0,  # Too tall
                weight_kg=70.0,
            )

    def test_weight_validation(self) -> None:
        """Test weight range validation."""
        with pytest.raises(ValidationError):
            PatientData(
                name="Test",
                age=40,
                sex=Sex.MALE,
                height_cm=175.0,
                weight_kg=5.0,  # Too light
            )


class TestSpirometryValues:
    """Test SpirometryValues schema validation."""

    def test_valid_spirometry_values(self) -> None:
        """Test creation with valid spirometry measurements."""
        values = SpirometryValues(
            fvc=3.85,
            fev1=2.95,
            fev1_fvc_ratio=76.6,
            fef25_75=2.45,
            pef=8.2,
        )
        assert values.fvc == 3.85
        assert values.fev1 == 2.95

    def test_optional_values(self) -> None:
        """Test that values are optional (can be None)."""
        values = SpirometryValues(
            fvc=3.0,
            fev1=2.5,
        )
        assert values.fvc == 3.0
        assert values.fev1 == 2.5
        assert values.fef25_75 is None
        assert values.pef is None

    def test_fev1_fvc_ratio_range(self) -> None:
        """Test FEV1/FVC ratio must be 0-100%."""
        # Valid ratio
        values = SpirometryValues(fvc=3.0, fev1=2.5, fev1_fvc_ratio=83.3)
        assert values.fev1_fvc_ratio == 83.3

        # Invalid ratio > 100%
        with pytest.raises(ValidationError):
            SpirometryValues(fvc=3.0, fev1=2.5, fev1_fvc_ratio=105.0)

        # Invalid negative ratio
        with pytest.raises(ValidationError):
            SpirometryValues(fvc=3.0, fev1=2.5, fev1_fvc_ratio=-5.0)

    def test_post_bd_values(self) -> None:
        """Test post-bronchodilator values."""
        values = SpirometryValues(
            fvc=3.0,
            fev1=2.0,
            fvc_post_bd=3.2,
            fev1_post_bd=2.3,
        )
        assert values.fvc_post_bd == 3.2
        assert values.fev1_post_bd == 2.3


class TestSpirometryInput:
    """Test SpirometryInput schema validation."""

    def test_valid_complete_input(self) -> None:
        """Test creation with complete valid input."""
        input_data = SpirometryInput(
            patient=PatientData(
                name="Maria Santos",
                age=52,
                sex=Sex.FEMALE,
                height_cm=162.0,
                weight_kg=68.0,
            ),
            values=SpirometryValues(
                fvc=2.85,
                fev1=1.95,
                fev1_fvc_ratio=68.4,
                fef25_75=1.25,
            ),
            exam_date=date(2026, 1, 15),
            equipment="MicroLab MK8",
        )
        assert input_data.patient.name == "Maria Santos"
        assert input_data.values.fvc == 2.85
        assert input_data.exam_date == date(2026, 1, 15)

    def test_missing_minimum_required_values(self) -> None:
        """Test that FVC and FEV1 are required for analysis."""
        with pytest.raises(ValidationError) as exc_info:
            SpirometryInput(
                patient=PatientData(
                    name="Test",
                    age=40,
                    sex=Sex.MALE,
                    height_cm=175.0,
                    weight_kg=70.0,
                ),
                values=SpirometryValues(
                    fvc=None,  # Missing required value
                    fev1=2.5,
                ),
            )
        errors = exc_info.value.errors()
        assert any("FVC and FEV1" in str(e.get("msg", "")) for e in errors)

    def test_optional_metadata(self) -> None:
        """Test that metadata fields are optional."""
        input_data = SpirometryInput(
            patient=PatientData(
                name="Test",
                age=40,
                sex=Sex.MALE,
                height_cm=175.0,
                weight_kg=70.0,
            ),
            values=SpirometryValues(fvc=3.0, fev1=2.5),
        )
        assert input_data.exam_date is None
        assert input_data.equipment is None


class TestReferenceValues:
    """Test ReferenceValues schema."""

    def test_valid_reference_values(self) -> None:
        """Test creation with predicted and LLN values."""
        ref = ReferenceValues(
            fvc_pred=3.42,
            fev1_pred=2.78,
            fev1_fvc_pred=81.3,
            fvc_lln=2.68,
            fev1_lln=2.12,
            fev1_fvc_lln=72.5,
        )
        assert ref.fvc_pred == 3.42
        assert ref.fvc_lln == 2.68

    def test_optional_reference_values(self) -> None:
        """Test that all reference values are optional."""
        ref = ReferenceValues()
        assert ref.fvc_pred is None
        assert ref.fev1_lln is None


class TestBDResponseData:
    """Test BronchodilatorResponse schema."""

    def test_positive_bd_response(self) -> None:
        """Test positive bronchodilator response."""
        bd = BDResponseData(
            classification=BronchodilatorResponse.POSITIVE,
            fev1_change_ml=250,
            fev1_change_pct=15.3,
            fvc_change_ml=180,
            fvc_change_pct=8.2,
        )
        assert bd.classification == BronchodilatorResponse.POSITIVE
        assert bd.fev1_change_ml == 250
        assert bd.fev1_change_pct == 15.3

    def test_negative_bd_response(self) -> None:
        """Test negative bronchodilator response."""
        bd = BDResponseData(
            classification=BronchodilatorResponse.NEGATIVE,
            fev1_change_ml=150,
            fev1_change_pct=8.5,
        )
        assert bd.classification == BronchodilatorResponse.NEGATIVE

    def test_not_performed(self) -> None:
        """Test BD response when not performed."""
        bd = BDResponseData(
            classification=BronchodilatorResponse.NOT_PERFORMED,
        )
        assert bd.classification == BronchodilatorResponse.NOT_PERFORMED
        assert bd.fev1_change_ml is None


class TestSpirometryAnalysis:
    """Test SpirometryAnalysis schema."""

    def test_obstructive_pattern_with_severity(self) -> None:
        """Test obstructive pattern includes severity grading."""
        analysis = SpirometryAnalysis(
            pattern=VentilatoryPattern.OBSTRUCTIVE,
            severity=Severity.MODERATE,
            reference_values=ReferenceValues(
                fvc_pred=3.42,
                fev1_pred=2.78,
            ),
            percentages=Percentages(
                fvc_pct=83.3,
                fev1_pct=65.8,
            ),
            z_scores=ZScores(
                fvc_z=-1.23,
                fev1_z=-2.15,
            ),
            quality_grade=QualityGrade.A,
        )
        assert analysis.pattern == VentilatoryPattern.OBSTRUCTIVE
        assert analysis.severity == Severity.MODERATE
        assert analysis.quality_grade == QualityGrade.A

    def test_normal_pattern_no_severity(self) -> None:
        """Test normal pattern has no severity grade."""
        analysis = SpirometryAnalysis(
            pattern=VentilatoryPattern.NORMAL,
            severity=None,
            reference_values=ReferenceValues(),
            percentages=Percentages(),
            z_scores=ZScores(),
            quality_grade=QualityGrade.B,
        )
        assert analysis.pattern == VentilatoryPattern.NORMAL
        assert analysis.severity is None


class TestSpirometryReport:
    """Test SpirometryReport schema."""

    def test_complete_report(self) -> None:
        """Test creation of complete spirometry report."""
        report = SpirometryReport(
            report_text="LAUDO DE ESPIROMETRIA\n\nTeste completo...",
            input_data=SpirometryInput(
                patient=PatientData(
                    name="Test Patient",
                    age=45,
                    sex=Sex.MALE,
                    height_cm=175.0,
                    weight_kg=75.0,
                ),
                values=SpirometryValues(fvc=3.5, fev1=2.8),
            ),
            analysis=SpirometryAnalysis(
                pattern=VentilatoryPattern.NORMAL,
                severity=None,
                reference_values=ReferenceValues(),
                percentages=Percentages(),
                z_scores=ZScores(),
                quality_grade=QualityGrade.A,
            ),
            version="0.1.0",
        )
        assert "LAUDO DE ESPIROMETRIA" in report.report_text
        assert report.version == "0.1.0"
        assert "GLI-2012" in report.guidelines_used

    def test_report_default_generated_at(self) -> None:
        """Test that generated_at defaults to current UTC time."""
        report = SpirometryReport(
            report_text="Test",
            input_data=SpirometryInput(
                patient=PatientData(
                    name="Test",
                    age=45,
                    sex=Sex.MALE,
                    height_cm=175.0,
                    weight_kg=75.0,
                ),
                values=SpirometryValues(fvc=3.5, fev1=2.8),
            ),
            analysis=SpirometryAnalysis(
                pattern=VentilatoryPattern.NORMAL,
                severity=None,
                reference_values=ReferenceValues(),
                percentages=Percentages(),
                z_scores=ZScores(),
                quality_grade=QualityGrade.A,
            ),
        )
        assert isinstance(report.generated_at, datetime)
        # Should be very recent (within last minute)
        time_diff = (datetime.utcnow() - report.generated_at).total_seconds()
        assert time_diff < 60


class TestEnums:
    """Test enumeration types."""

    def test_sex_enum(self) -> None:
        """Test Sex enumeration."""
        assert Sex.MALE.value == "M"
        assert Sex.FEMALE.value == "F"

    def test_ventilatory_pattern_enum(self) -> None:
        """Test VentilatoryPattern enumeration."""
        assert VentilatoryPattern.NORMAL.value == "NORMAL"
        assert VentilatoryPattern.OBSTRUCTIVE.value == "OBSTRUCTIVE"
        assert VentilatoryPattern.RESTRICTIVE.value == "RESTRICTIVE"
        assert VentilatoryPattern.MIXED.value == "MIXED"

    def test_severity_enum(self) -> None:
        """Test Severity enumeration."""
        assert Severity.MILD.value == "MILD"
        assert Severity.MODERATE.value == "MODERATE"
        assert Severity.VERY_SEVERE.value == "VERY_SEVERE"

    def test_quality_grade_enum(self) -> None:
        """Test QualityGrade enumeration."""
        assert QualityGrade.A.value == "A"
        assert QualityGrade.F.value == "F"
