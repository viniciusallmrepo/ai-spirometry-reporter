"""
Unit tests for quality evaluator.

Tests the QualityEvaluator class for ATS/ERS quality grading.
"""

import pytest

from src.classifiers.quality import QualityEvaluator
from src.schemas.enums import QualityGrade
from src.schemas.quality import ManeuverData, QualityAssessmentInput


class TestQualityEvaluator:
    """Test quality evaluation according to ATS/ERS criteria."""

    def test_grade_a_excellent_quality(self) -> None:
        """Test Grade A: 3+ acceptable, variability ≤100mL."""
        maneuvers = [
            ManeuverData(fvc=3.85, fev1=3.10, is_acceptable=True),
            ManeuverData(fvc=3.92, fev1=3.15, is_acceptable=True),
            ManeuverData(fvc=3.88, fev1=3.12, is_acceptable=True),
        ]

        input_data = QualityAssessmentInput(maneuvers=maneuvers)
        result = QualityEvaluator.evaluate_quality(input_data)

        assert result.quality_grade == QualityGrade.A
        assert result.acceptable_maneuvers_count == 3
        assert result.fvc_variability_ml <= 100
        assert "excelente qualidade" in result.quality_notes.lower()

    def test_grade_b_good_quality(self) -> None:
        """Test Grade B: 3+ acceptable, variability 101-150mL."""
        maneuvers = [
            ManeuverData(fvc=3.85, fev1=3.10, is_acceptable=True),
            ManeuverData(fvc=4.00, fev1=3.20, is_acceptable=True),  # 150mL diff
            ManeuverData(fvc=3.92, fev1=3.15, is_acceptable=True),
        ]

        input_data = QualityAssessmentInput(maneuvers=maneuvers)
        result = QualityEvaluator.evaluate_quality(input_data)

        assert result.quality_grade == QualityGrade.B
        assert result.acceptable_maneuvers_count == 3
        assert 100 < result.fvc_variability_ml <= 150
        assert "boa qualidade" in result.quality_notes.lower()

    def test_grade_c_acceptable_quality(self) -> None:
        """Test Grade C: 2+ acceptable, variability ≤200mL."""
        maneuvers = [
            ManeuverData(fvc=3.85, fev1=3.10, is_acceptable=True),
            ManeuverData(fvc=4.00, fev1=3.25, is_acceptable=True),  # 150mL diff
            ManeuverData(fvc=3.50, fev1=2.80, is_acceptable=False),  # Not acceptable
        ]

        input_data = QualityAssessmentInput(maneuvers=maneuvers)
        result = QualityEvaluator.evaluate_quality(input_data)

        assert result.quality_grade == QualityGrade.C
        assert result.acceptable_maneuvers_count == 2
        assert result.fvc_variability_ml <= 200
        assert "aceitável" in result.quality_notes.lower()

    def test_grade_d_marginal_quality(self) -> None:
        """Test Grade D: 2+ acceptable, variability 201-250mL."""
        maneuvers = [
            ManeuverData(fvc=3.85, fev1=3.10, is_acceptable=True),
            ManeuverData(fvc=4.10, fev1=3.30, is_acceptable=True),  # 250mL diff
        ]

        input_data = QualityAssessmentInput(maneuvers=maneuvers)
        result = QualityEvaluator.evaluate_quality(input_data)

        assert result.quality_grade == QualityGrade.D
        assert result.acceptable_maneuvers_count == 2
        assert 200 < result.fvc_variability_ml <= 250
        assert "marginal" in result.quality_notes.lower()

    def test_grade_f_insufficient_maneuvers(self) -> None:
        """Test Grade F: < 2 acceptable maneuvers."""
        maneuvers = [
            ManeuverData(fvc=3.85, fev1=3.10, is_acceptable=True),
            ManeuverData(fvc=3.50, fev1=2.80, is_acceptable=False),
            ManeuverData(fvc=3.40, fev1=2.70, is_acceptable=False),
        ]

        input_data = QualityAssessmentInput(maneuvers=maneuvers)
        result = QualityEvaluator.evaluate_quality(input_data)

        assert result.quality_grade == QualityGrade.F
        assert result.acceptable_maneuvers_count == 1
        assert "inadequada" in result.quality_notes.lower()

    def test_grade_f_excessive_variability(self) -> None:
        """Test Grade F: variability > 250mL."""
        maneuvers = [
            ManeuverData(fvc=3.50, fev1=3.00, is_acceptable=True),
            ManeuverData(fvc=4.00, fev1=3.40, is_acceptable=True),  # 500mL diff
            ManeuverData(fvc=3.75, fev1=3.20, is_acceptable=True),
        ]

        input_data = QualityAssessmentInput(maneuvers=maneuvers)
        result = QualityEvaluator.evaluate_quality(input_data)

        assert result.quality_grade == QualityGrade.F
        assert result.fvc_variability_ml > 250
        assert "inadequada" in result.quality_notes.lower()

    def test_variability_calculation(self) -> None:
        """Test that variability is calculated correctly."""
        maneuvers = [
            ManeuverData(fvc=3.80, fev1=3.00, is_acceptable=True),
            ManeuverData(fvc=3.90, fev1=3.05, is_acceptable=True),
            ManeuverData(fvc=3.85, fev1=3.02, is_acceptable=True),
        ]

        input_data = QualityAssessmentInput(maneuvers=maneuvers)
        result = QualityEvaluator.evaluate_quality(input_data)

        # FVC: 3.90 - 3.85 = 0.05L = 50mL
        # FEV1: 3.05 - 3.02 = 0.03L = 30mL
        assert result.fvc_variability_ml == pytest.approx(50.0, abs=1.0)
        assert result.fev1_variability_ml == pytest.approx(30.0, abs=1.0)

    def test_quality_issues_detection(self) -> None:
        """Test detection of quality issues."""
        maneuvers = [
            ManeuverData(fvc=3.85, fev1=3.10, is_acceptable=True, has_cough=False),
            ManeuverData(fvc=3.50, fev1=2.80, is_acceptable=False, has_cough=True),
            ManeuverData(fvc=3.40, fev1=2.70, is_acceptable=False, has_leak=True),
        ]

        input_data = QualityAssessmentInput(maneuvers=maneuvers)
        result = QualityEvaluator.evaluate_quality(input_data)

        assert len(result.quality_issues) > 0
        assert any("tosse" in issue.lower() for issue in result.quality_issues)
        assert any("vazamento" in issue.lower() for issue in result.quality_issues)

    def test_short_expiratory_time_detected(self) -> None:
        """Test detection of short expiratory time."""
        maneuvers = [
            ManeuverData(fvc=3.85, fev1=3.10, is_acceptable=True, expiratory_time=8.0),
            ManeuverData(fvc=3.90, fev1=3.12, is_acceptable=True, expiratory_time=5.0),
            ManeuverData(fvc=3.88, fev1=3.11, is_acceptable=True, expiratory_time=7.0),
        ]

        input_data = QualityAssessmentInput(maneuvers=maneuvers)
        result = QualityEvaluator.evaluate_quality(input_data)

        # Should detect one maneuver with < 6 seconds
        assert any("duração < 6" in issue.lower() for issue in result.quality_issues)

    def test_default_assessment_creation(self) -> None:
        """Test creation of default assessment when maneuver data unavailable."""
        result = QualityEvaluator.create_default_assessment(
            fvc=3.85, fev1=3.10, quality_grade=QualityGrade.A
        )

        assert result.quality_grade == QualityGrade.A
        assert result.acceptable_maneuvers_count == 3
        assert "ATS/ERS" in result.quality_notes

    def test_total_maneuvers_count(self) -> None:
        """Test that total maneuvers count is correct."""
        maneuvers = [
            ManeuverData(fvc=3.85, fev1=3.10, is_acceptable=True),
            ManeuverData(fvc=3.90, fev1=3.12, is_acceptable=True),
            ManeuverData(fvc=3.50, fev1=2.80, is_acceptable=False),
            ManeuverData(fvc=3.40, fev1=2.70, is_acceptable=False),
        ]

        input_data = QualityAssessmentInput(maneuvers=maneuvers)
        result = QualityEvaluator.evaluate_quality(input_data)

        assert result.total_maneuvers_count == 4
        assert result.acceptable_maneuvers_count == 2

    def test_exact_threshold_boundaries(self) -> None:
        """Test grading at exact threshold boundaries."""
        # Exactly 100mL variability should be Grade A
        maneuvers_100ml = [
            ManeuverData(fvc=3.80, fev1=3.00, is_acceptable=True),
            ManeuverData(fvc=3.90, fev1=3.05, is_acceptable=True),
            ManeuverData(fvc=3.85, fev1=3.02, is_acceptable=True),
        ]

        input_data = QualityAssessmentInput(maneuvers=maneuvers_100ml)
        result = QualityEvaluator.evaluate_quality(input_data)

        assert result.quality_grade == QualityGrade.A

        # Exactly 150mL variability should be Grade B
        maneuvers_150ml = [
            ManeuverData(fvc=3.75, fev1=3.00, is_acceptable=True),
            ManeuverData(fvc=3.90, fev1=3.10, is_acceptable=True),
            ManeuverData(fvc=3.82, fev1=3.05, is_acceptable=True),
        ]

        input_data = QualityAssessmentInput(maneuvers=maneuvers_150ml)
        result = QualityEvaluator.evaluate_quality(input_data)

        assert result.quality_grade == QualityGrade.B

    def test_portuguese_quality_notes_format(self) -> None:
        """Test that quality notes are in Portuguese with proper format."""
        maneuvers = [
            ManeuverData(fvc=3.85, fev1=3.10, is_acceptable=True),
            ManeuverData(fvc=3.92, fev1=3.15, is_acceptable=True),
            ManeuverData(fvc=3.88, fev1=3.12, is_acceptable=True),
        ]

        input_data = QualityAssessmentInput(maneuvers=maneuvers)
        result = QualityEvaluator.evaluate_quality(input_data)

        # Should contain Portuguese terms
        notes_lower = result.quality_notes.lower()
        assert any(
            term in notes_lower
            for term in ["manobras", "variabilidade", "cvf", "vef1", "qualidade"]
        )
        # Should end with period
        assert result.quality_notes.endswith(".")
