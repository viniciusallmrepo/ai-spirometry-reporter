"""
Unit tests for spirometry classifiers.

Tests verify:
1. Pattern classification using LLN-based criteria (per Dra. Milena's rules)
2. Severity grading based on FEV1 % predicted (SBPT 2024)
3. Bronchodilator response evaluation (SBPT 2024)
4. Clinical interpretation text generation
5. Edge cases and boundary conditions

Updated for new classification rules from Dra. Milena (2026-01-18):
- NO MIXED pattern - replaced with specific obstructive subtypes
- New patterns: OBSTRUCTIVE_MILD_REDUCED_FLOWS, OBSTRUCTIVE_WITH_REDUCED_FVC,
  OBSTRUCTIVE_WITH_AIR_TRAPPING, NONSPECIFIC, PROBABLE_RESTRICTIVE, INADEQUATE_QUALITY
"""

import pytest

from src.classifiers.spirometry import (
    BronchodilatorEvaluator,
    PatternClassifier,
    SeverityClassifier,
)
from src.schemas.enums import BronchodilatorResponse, QualityGrade, Severity, VentilatoryPattern


class TestPatternClassifier:
    """Test ventilatory pattern classification (per Dra. Milena's rules)."""

    # Regra 9: NORMAL
    def test_normal_pattern(self) -> None:
        """Test normal pattern: all values >= LLN (Regra 9)."""
        pattern = PatternClassifier.classify(
            fvc_observed=4.2,
            fvc_lln=3.5,
            fev1_fvc_observed=78.0,
            fev1_fvc_lln=72.0,
            fev1_observed=3.3,
            fev1_lln=2.8,
        )
        assert pattern == VentilatoryPattern.NORMAL

    # Regra 1: INADEQUATE_QUALITY
    def test_inadequate_quality_pattern(self) -> None:
        """Test inadequate quality: Grade F (Regra 1)."""
        pattern = PatternClassifier.classify(
            fvc_observed=4.2,
            fvc_lln=3.5,
            fev1_fvc_observed=78.0,
            fev1_fvc_lln=72.0,
            quality_grade=QualityGrade.F,
        )
        assert pattern == VentilatoryPattern.INADEQUATE_QUALITY

    def test_quality_grade_a_does_not_affect_classification(self) -> None:
        """Test that quality grade A does not change classification."""
        pattern = PatternClassifier.classify(
            fvc_observed=4.2,
            fvc_lln=3.5,
            fev1_fvc_observed=78.0,
            fev1_fvc_lln=72.0,
            fev1_observed=3.3,
            fev1_lln=2.8,
            quality_grade=QualityGrade.A,
        )
        assert pattern == VentilatoryPattern.NORMAL

    # Regra 2: OBSTRUCTIVE_MILD_REDUCED_FLOWS
    def test_obstructive_mild_reduced_flows(self) -> None:
        """Test obstructive with reduced flows: ratio < LLN, FEV1 >= LLN, FEF < LLN (Regra 2)."""
        pattern = PatternClassifier.classify(
            fvc_observed=4.0,
            fvc_lln=3.5,
            fev1_fvc_observed=68.0,
            fev1_fvc_lln=72.0,
            fev1_observed=2.9,
            fev1_lln=2.8,  # FEV1 >= LLN
            fef25_75_observed=1.5,
            fef25_75_lln=2.0,  # FEF < LLN
        )
        assert pattern == VentilatoryPattern.OBSTRUCTIVE_MILD_REDUCED_FLOWS

    # Regra 3: OBSTRUCTIVE (pure)
    def test_obstructive_pattern_fev1_below_lln(self) -> None:
        """Test obstructive pattern: ratio < LLN, FEV1 < LLN, FVC >= LLN (Regra 3)."""
        pattern = PatternClassifier.classify(
            fvc_observed=4.0,
            fvc_lln=3.5,
            fev1_fvc_observed=65.0,
            fev1_fvc_lln=72.0,
            fev1_observed=2.5,
            fev1_lln=2.8,  # FEV1 < LLN
        )
        assert pattern == VentilatoryPattern.OBSTRUCTIVE

    def test_obstructive_pattern_fev1_above_lln_no_fef(self) -> None:
        """Test obstructive pattern: ratio < LLN, FEV1 >= LLN, no FEF data (Regra 3)."""
        pattern = PatternClassifier.classify(
            fvc_observed=4.0,
            fvc_lln=3.5,
            fev1_fvc_observed=65.0,
            fev1_fvc_lln=72.0,
            fev1_observed=2.9,
            fev1_lln=2.8,  # FEV1 >= LLN
            # No FEF data
        )
        assert pattern == VentilatoryPattern.OBSTRUCTIVE

    # Regra 4: OBSTRUCTIVE_WITH_REDUCED_FVC
    def test_obstructive_with_reduced_fvc(self) -> None:
        """Test obstructive with reduced FVC: ratio < LLN, FEV1 < LLN, FVC < LLN, diff < 25% (Regra 4)."""
        pattern = PatternClassifier.classify(
            fvc_observed=3.0,
            fvc_lln=3.5,  # FVC < LLN
            fev1_fvc_observed=60.0,
            fev1_fvc_lln=72.0,  # ratio < LLN
            fev1_observed=2.0,
            fev1_lln=2.8,  # FEV1 < LLN
            fev1_pct=55.0,  # VEF1 55%
            fvc_pct=70.0,   # CVF 70%
            # diff = 70 - 55 = 15 < 25
        )
        assert pattern == VentilatoryPattern.OBSTRUCTIVE_WITH_REDUCED_FVC

    # Regra 5: OBSTRUCTIVE_WITH_AIR_TRAPPING
    def test_obstructive_with_air_trapping(self) -> None:
        """Test obstructive with air trapping: diff >= 25% (Regra 5)."""
        pattern = PatternClassifier.classify(
            fvc_observed=3.0,
            fvc_lln=3.5,  # FVC < LLN
            fev1_fvc_observed=60.0,
            fev1_fvc_lln=72.0,  # ratio < LLN
            fev1_observed=2.0,
            fev1_lln=2.8,  # FEV1 < LLN
            fev1_pct=45.0,  # VEF1 45%
            fvc_pct=75.0,   # CVF 75%
            # diff = 75 - 45 = 30 >= 25 -> air trapping
        )
        assert pattern == VentilatoryPattern.OBSTRUCTIVE_WITH_AIR_TRAPPING

    # Regra 6: NONSPECIFIC
    def test_nonspecific_pattern(self) -> None:
        """Test nonspecific pattern: ratio >= LLN, FVC < LLN, no fibrosis (Regra 6)."""
        pattern = PatternClassifier.classify(
            fvc_observed=3.0,
            fvc_lln=3.5,  # FVC < LLN
            fev1_fvc_observed=82.0,
            fev1_fvc_lln=72.0,  # ratio >= LLN
            fev1_observed=2.5,
            fev1_lln=2.8,  # FEV1 < LLN
            fibrosis_suspicion=False,
        )
        assert pattern == VentilatoryPattern.NONSPECIFIC

    # Regra 7/8: PROBABLE_RESTRICTIVE
    def test_probable_restrictive_with_fibrosis(self) -> None:
        """Test probable restrictive: ratio >= LLN, FVC < LLN, with fibrosis (Regra 7/8)."""
        pattern = PatternClassifier.classify(
            fvc_observed=3.0,
            fvc_lln=3.5,  # FVC < LLN
            fev1_fvc_observed=82.0,
            fev1_fvc_lln=72.0,  # ratio >= LLN
            fev1_observed=2.5,
            fev1_lln=2.8,  # FEV1 < LLN
            fibrosis_suspicion=True,
        )
        assert pattern == VentilatoryPattern.PROBABLE_RESTRICTIVE

    def test_boundary_case_at_lln(self) -> None:
        """Test boundary case: values exactly at LLN should be normal."""
        pattern = PatternClassifier.classify(
            fvc_observed=3.5,  # Exactly at LLN
            fvc_lln=3.5,
            fev1_fvc_observed=72.0,  # Exactly at LLN
            fev1_fvc_lln=72.0,
            fev1_observed=2.8,
            fev1_lln=2.8,
        )
        assert pattern == VentilatoryPattern.NORMAL

    def test_just_below_lln_obstructive(self) -> None:
        """Test that values just below LLN are classified correctly."""
        pattern = PatternClassifier.classify(
            fvc_observed=4.0,
            fvc_lln=3.5,
            fev1_fvc_observed=71.9,  # Just below LLN
            fev1_fvc_lln=72.0,
            fev1_observed=2.5,
            fev1_lln=2.8,
        )
        assert pattern == VentilatoryPattern.OBSTRUCTIVE

    def test_interpretation_texts_new_patterns(self) -> None:
        """Test that interpretation texts are generated for all new patterns."""
        new_patterns = [
            VentilatoryPattern.NORMAL,
            VentilatoryPattern.INADEQUATE_QUALITY,
            VentilatoryPattern.OBSTRUCTIVE,
            VentilatoryPattern.OBSTRUCTIVE_MILD_REDUCED_FLOWS,
            VentilatoryPattern.OBSTRUCTIVE_WITH_REDUCED_FVC,
            VentilatoryPattern.OBSTRUCTIVE_WITH_AIR_TRAPPING,
            VentilatoryPattern.NONSPECIFIC,
            VentilatoryPattern.PROBABLE_RESTRICTIVE,
        ]

        for pattern in new_patterns:
            interpretation = PatternClassifier.get_interpretation(pattern)
            assert isinstance(interpretation, str)
            assert len(interpretation) > 0

    def test_is_obstructive_pattern_helper(self) -> None:
        """Test is_obstructive_pattern helper method."""
        assert PatternClassifier.is_obstructive_pattern(VentilatoryPattern.OBSTRUCTIVE) is True
        assert PatternClassifier.is_obstructive_pattern(VentilatoryPattern.OBSTRUCTIVE_MILD_REDUCED_FLOWS) is True
        assert PatternClassifier.is_obstructive_pattern(VentilatoryPattern.OBSTRUCTIVE_WITH_REDUCED_FVC) is True
        assert PatternClassifier.is_obstructive_pattern(VentilatoryPattern.OBSTRUCTIVE_WITH_AIR_TRAPPING) is True
        assert PatternClassifier.is_obstructive_pattern(VentilatoryPattern.NORMAL) is False
        assert PatternClassifier.is_obstructive_pattern(VentilatoryPattern.NONSPECIFIC) is False
        assert PatternClassifier.is_obstructive_pattern(VentilatoryPattern.PROBABLE_RESTRICTIVE) is False


class TestSeverityClassifier:
    """Test severity grading based on SBPT 2024 criteria."""

    # Tests for DVO (Obstructive) severity - based on FEV1 % predicted
    def test_dvo_mild_severity(self) -> None:
        """Test DVO mild severity: FEV1 >= 60% (SBPT 2024)."""
        severity = SeverityClassifier.classify_obstructive(85.0)
        assert severity == Severity.MILD

        severity = SeverityClassifier.classify_obstructive(60.0)  # Boundary
        assert severity == Severity.MILD

    def test_dvo_moderate_severity(self) -> None:
        """Test DVO moderate severity: FEV1 41-59% (SBPT 2024)."""
        severity = SeverityClassifier.classify_obstructive(50.0)
        assert severity == Severity.MODERATE

        severity = SeverityClassifier.classify_obstructive(41.0)  # Lower boundary
        assert severity == Severity.MODERATE

        severity = SeverityClassifier.classify_obstructive(59.9)  # Upper boundary
        assert severity == Severity.MODERATE

    def test_dvo_severe_severity(self) -> None:
        """Test DVO severe (acentuado): FEV1 <= 40% (SBPT 2024)."""
        severity = SeverityClassifier.classify_obstructive(40.0)
        assert severity == Severity.SEVERE

        severity = SeverityClassifier.classify_obstructive(30.0)
        assert severity == Severity.SEVERE

        severity = SeverityClassifier.classify_obstructive(20.0)
        assert severity == Severity.SEVERE

    # Tests for DVR (Restrictive) severity - based on CVF % predicted
    def test_dvr_mild_severity(self) -> None:
        """Test DVR mild severity: CVF > 65% (SBPT 2024)."""
        severity = SeverityClassifier.classify_restrictive(70.0)
        assert severity == Severity.MILD

        severity = SeverityClassifier.classify_restrictive(66.0)  # Just above boundary
        assert severity == Severity.MILD

    def test_dvr_moderate_severity(self) -> None:
        """Test DVR moderate severity: CVF 51-65% (SBPT 2024)."""
        severity = SeverityClassifier.classify_restrictive(60.0)
        assert severity == Severity.MODERATE

        severity = SeverityClassifier.classify_restrictive(51.0)  # Lower boundary
        assert severity == Severity.MODERATE

        severity = SeverityClassifier.classify_restrictive(65.0)  # Upper boundary
        assert severity == Severity.MODERATE

    def test_dvr_severe_severity(self) -> None:
        """Test DVR severe (acentuado): CVF <= 50% (SBPT 2024)."""
        severity = SeverityClassifier.classify_restrictive(50.0)
        assert severity == Severity.SEVERE

        severity = SeverityClassifier.classify_restrictive(40.0)
        assert severity == Severity.SEVERE

        severity = SeverityClassifier.classify_restrictive(30.0)
        assert severity == Severity.SEVERE

    # Test backward compatibility with classify() method
    def test_classify_uses_obstructive_criteria(self) -> None:
        """Test that classify() defaults to obstructive criteria."""
        assert SeverityClassifier.classify(60.0) == Severity.MILD
        assert SeverityClassifier.classify(50.0) == Severity.MODERATE
        assert SeverityClassifier.classify(40.0) == Severity.SEVERE

    def test_should_grade_severity_obstructive_patterns(self) -> None:
        """Test that severity grading applies to all obstructive patterns."""
        assert SeverityClassifier.should_grade_severity(VentilatoryPattern.OBSTRUCTIVE) is True
        assert SeverityClassifier.should_grade_severity(VentilatoryPattern.OBSTRUCTIVE_MILD_REDUCED_FLOWS) is True
        assert SeverityClassifier.should_grade_severity(VentilatoryPattern.OBSTRUCTIVE_WITH_REDUCED_FVC) is True
        assert SeverityClassifier.should_grade_severity(VentilatoryPattern.OBSTRUCTIVE_WITH_AIR_TRAPPING) is True

    def test_should_not_grade_severity_non_obstructive(self) -> None:
        """Test that severity grading does not apply to non-obstructive patterns."""
        assert SeverityClassifier.should_grade_severity(VentilatoryPattern.NORMAL) is False
        assert SeverityClassifier.should_grade_severity(VentilatoryPattern.NONSPECIFIC) is False
        assert SeverityClassifier.should_grade_severity(VentilatoryPattern.PROBABLE_RESTRICTIVE) is False
        assert SeverityClassifier.should_grade_severity(VentilatoryPattern.INADEQUATE_QUALITY) is False

    def test_has_air_trapping_positive(self) -> None:
        """Test air trapping detection: CVF% - VEF1% >= 25 (SBPT 2024)."""
        # CVF 80%, VEF1 50% -> difference = 30 >= 25 -> air trapping
        assert SeverityClassifier.has_air_trapping(80.0, 50.0) is True
        # CVF 70%, VEF1 45% -> difference = 25 >= 25 -> air trapping
        assert SeverityClassifier.has_air_trapping(70.0, 45.0) is True

    def test_has_air_trapping_negative(self) -> None:
        """Test no air trapping: CVF% - VEF1% < 25."""
        # CVF 75%, VEF1 60% -> difference = 15 < 25 -> no air trapping
        assert SeverityClassifier.has_air_trapping(75.0, 60.0) is False
        # CVF 80%, VEF1 56% -> difference = 24 < 25 -> no air trapping
        assert SeverityClassifier.has_air_trapping(80.0, 56.0) is False

    def test_interpretation_texts_obstructive(self) -> None:
        """Test interpretation texts for obstructive patterns."""
        for severity in Severity:
            interpretation = SeverityClassifier.get_interpretation(
                severity, VentilatoryPattern.OBSTRUCTIVE
            )
            assert isinstance(interpretation, str)
            assert len(interpretation) > 0
            assert "obstrutivo" in interpretation.lower()


class TestBronchodilatorEvaluator:
    """Test bronchodilator response evaluation using SBPT 2024 criteria."""

    def test_positive_response_abnormal_exam(self) -> None:
        """Test positive response in abnormal exam: >=7% of predicted (SBPT 2024)."""
        # Pre: 2.0L, Post: 2.3L, Predicted: 3.0L
        # Variation = (2.3 - 2.0) / 3.0 * 100 = 10% >= 7% threshold
        classification, abs_change, pct_pred_change = BronchodilatorEvaluator.evaluate(
            fev1_pre_bd=2.0,
            fev1_post_bd=2.3,
            fev1_predicted=3.0,
            exam_is_normal=False,
        )

        assert classification == BronchodilatorResponse.POSITIVE
        assert abs_change == pytest.approx(300.0, abs=0.1)
        assert pct_pred_change == pytest.approx(10.0, abs=0.1)

    def test_positive_response_exact_threshold_abnormal(self) -> None:
        """Test positive response at 7% threshold for abnormal exam."""
        # Pre: 2.0L, Post: 2.22L, Predicted: 3.0L
        # Variation = (2.22 - 2.0) / 3.0 * 100 = 7.33% >= 7% threshold
        classification, abs_change, pct_pred_change = BronchodilatorEvaluator.evaluate(
            fev1_pre_bd=2.0,
            fev1_post_bd=2.22,
            fev1_predicted=3.0,
            exam_is_normal=False,
        )

        assert classification == BronchodilatorResponse.POSITIVE
        assert abs_change == pytest.approx(220.0, abs=0.1)
        assert pct_pred_change == pytest.approx(7.33, abs=0.1)

    def test_positive_response_normal_exam(self) -> None:
        """Test positive response in normal exam: >=10% of predicted (SBPT 2024)."""
        # Pre: 3.5L, Post: 3.95L, Predicted: 4.0L
        # Variation = (3.95 - 3.5) / 4.0 * 100 = 11.25% >= 10% threshold
        classification, abs_change, pct_pred_change = BronchodilatorEvaluator.evaluate(
            fev1_pre_bd=3.5,
            fev1_post_bd=3.95,
            fev1_predicted=4.0,
            exam_is_normal=True,
        )

        assert classification == BronchodilatorResponse.POSITIVE
        assert abs_change == pytest.approx(450.0, abs=0.1)
        assert pct_pred_change == pytest.approx(11.25, abs=0.1)

    def test_negative_response_abnormal_exam_below_threshold(self) -> None:
        """Test negative response in abnormal exam: <7% of predicted."""
        # Pre: 2.0L, Post: 2.15L, Predicted: 3.0L
        # Variation = (2.15 - 2.0) / 3.0 * 100 = 5% < 7%
        classification, abs_change, pct_pred_change = BronchodilatorEvaluator.evaluate(
            fev1_pre_bd=2.0,
            fev1_post_bd=2.15,
            fev1_predicted=3.0,
            exam_is_normal=False,
        )

        assert classification == BronchodilatorResponse.NEGATIVE
        assert abs_change == pytest.approx(150.0, abs=0.1)
        assert pct_pred_change == pytest.approx(5.0, abs=0.1)

    def test_negative_response_normal_exam_below_threshold(self) -> None:
        """Test negative response in normal exam: <10% of predicted."""
        # Pre: 3.5L, Post: 3.7L, Predicted: 4.0L
        # Variation = (3.7 - 3.5) / 4.0 * 100 = 5% < 10%
        classification, abs_change, pct_pred_change = BronchodilatorEvaluator.evaluate(
            fev1_pre_bd=3.5,
            fev1_post_bd=3.7,
            fev1_predicted=4.0,
            exam_is_normal=True,
        )

        assert classification == BronchodilatorResponse.NEGATIVE
        assert abs_change == pytest.approx(200.0, abs=0.1)
        assert pct_pred_change == pytest.approx(5.0, abs=0.1)

    def test_negative_response_no_change(self) -> None:
        """Test negative response: no change after bronchodilator."""
        classification, abs_change, pct_pred_change = BronchodilatorEvaluator.evaluate(
            fev1_pre_bd=2.0,
            fev1_post_bd=2.0,
            fev1_predicted=3.0,
            exam_is_normal=False,
        )

        assert classification == BronchodilatorResponse.NEGATIVE
        assert abs_change == 0.0
        assert pct_pred_change == 0.0

    def test_negative_response_decrease(self) -> None:
        """Test negative response: FEV1 decreases after bronchodilator."""
        classification, abs_change, pct_pred_change = BronchodilatorEvaluator.evaluate(
            fev1_pre_bd=2.0,
            fev1_post_bd=1.9,
            fev1_predicted=3.0,
            exam_is_normal=False,
        )

        assert classification == BronchodilatorResponse.NEGATIVE
        assert abs_change == pytest.approx(-100.0, abs=0.1)
        assert pct_pred_change == pytest.approx(-3.33, abs=0.1)

    def test_not_performed(self) -> None:
        """Test when bronchodilator test was not performed."""
        classification, abs_change, pct_pred_change = BronchodilatorEvaluator.evaluate(
            fev1_pre_bd=2.0,
            fev1_post_bd=None,
        )

        assert classification == BronchodilatorResponse.NOT_PERFORMED
        assert abs_change is None
        assert pct_pred_change is None

    def test_fallback_without_predicted(self) -> None:
        """Test fallback to 12% baseline criteria when no predicted value."""
        # Without predicted, falls back to relative change from baseline
        # Pre: 2.0L, Post: 2.3L -> 15% increase >= 12%
        classification, abs_change, rel_change = BronchodilatorEvaluator.evaluate(
            fev1_pre_bd=2.0,
            fev1_post_bd=2.3,
            fev1_predicted=None,
            exam_is_normal=False,
        )

        assert classification == BronchodilatorResponse.POSITIVE
        assert abs_change == pytest.approx(300.0, abs=0.1)
        assert rel_change == pytest.approx(15.0, abs=0.1)

    def test_interpretation_positive_abnormal(self) -> None:
        """Test interpretation text for positive response in abnormal exam."""
        interpretation = BronchodilatorEvaluator.get_interpretation(
            BronchodilatorResponse.POSITIVE,
            300.0,
            10.0,
            exam_is_normal=False,
        )

        assert "POSITIVA" in interpretation
        assert "300" in interpretation
        assert "10" in interpretation
        assert "reversibilidade" in interpretation.lower()
        assert "SBPT 2024" in interpretation
        assert "7%" in interpretation  # threshold for abnormal

    def test_interpretation_positive_normal(self) -> None:
        """Test interpretation text for positive response in normal exam."""
        interpretation = BronchodilatorEvaluator.get_interpretation(
            BronchodilatorResponse.POSITIVE,
            400.0,
            12.0,
            exam_is_normal=True,
        )

        assert "POSITIVA" in interpretation
        assert "10%" in interpretation  # threshold for normal exam

    def test_interpretation_negative_with_increase(self) -> None:
        """Test interpretation text for negative response with small increase."""
        interpretation = BronchodilatorEvaluator.get_interpretation(
            BronchodilatorResponse.NEGATIVE,
            150.0,
            5.0,
            exam_is_normal=False,
        )

        assert "NEGATIVA" in interpretation
        assert "150" in interpretation
        assert "5.0" in interpretation

    def test_interpretation_negative_with_decrease(self) -> None:
        """Test interpretation text for negative response with decrease."""
        interpretation = BronchodilatorEvaluator.get_interpretation(
            BronchodilatorResponse.NEGATIVE,
            -100.0,
            -3.3,
            exam_is_normal=False,
        )

        assert "NEGATIVA" in interpretation
        assert "Redução" in interpretation or "redução" in interpretation

    def test_interpretation_not_performed(self) -> None:
        """Test interpretation text when not performed."""
        interpretation = BronchodilatorEvaluator.get_interpretation(
            BronchodilatorResponse.NOT_PERFORMED,
            None,
            None,
        )

        assert "não realizada" in interpretation.lower()


class TestIntegratedClassification:
    """Test integrated scenarios combining multiple classifiers (SBPT 2024 / Dra. Milena)."""

    def test_mild_obstructive_with_positive_bd(self) -> None:
        """
        Test scenario: Mild obstructive pattern with positive BD response.

        This is a typical asthma pattern.
        """
        # Pattern classification
        pattern = PatternClassifier.classify(
            fvc_observed=4.0,
            fvc_lln=3.5,
            fev1_fvc_observed=65.0,
            fev1_fvc_lln=72.0,
            fev1_observed=2.5,
            fev1_lln=2.8,
        )
        assert pattern == VentilatoryPattern.OBSTRUCTIVE

        # Severity (FEV1 75% predicted) -> MILD (>=60%)
        severity = SeverityClassifier.classify_obstructive(75.0)
        assert severity == Severity.MILD

        # Should grade severity for obstructive
        assert SeverityClassifier.should_grade_severity(pattern) is True

        # Bronchodilator response (SBPT 2024: use % of predicted)
        # Pre: 2.5L, Post: 2.85L, Predicted: 3.5L
        # Variation = (2.85 - 2.5) / 3.5 * 100 = 10% >= 7%
        bd_class, _, _ = BronchodilatorEvaluator.evaluate(
            fev1_pre_bd=2.5,
            fev1_post_bd=2.85,
            fev1_predicted=3.5,
            exam_is_normal=False,
        )
        assert bd_class == BronchodilatorResponse.POSITIVE

    def test_severe_obstructive_with_air_trapping(self) -> None:
        """
        Test scenario: Severe obstructive with air trapping (per Dra. Milena rules).

        This is typically seen in advanced COPD.
        """
        # Pattern classification
        pattern = PatternClassifier.classify(
            fvc_observed=2.5,
            fvc_lln=3.5,  # FVC < LLN
            fev1_fvc_observed=55.0,
            fev1_fvc_lln=72.0,  # ratio < LLN
            fev1_observed=1.4,
            fev1_lln=2.8,  # FEV1 < LLN
            fev1_pct=40.0,  # VEF1 40%
            fvc_pct=70.0,   # CVF 70%
            # diff = 70 - 40 = 30 >= 25 -> air trapping
        )
        assert pattern == VentilatoryPattern.OBSTRUCTIVE_WITH_AIR_TRAPPING

        # Severity (FEV1 40% predicted) -> SEVERE (<=40%)
        severity = SeverityClassifier.classify_obstructive(40.0)
        assert severity == Severity.SEVERE

        # Should grade severity for obstructive with air trapping
        assert SeverityClassifier.should_grade_severity(pattern) is True

        # Bronchodilator response negative (SBPT 2024)
        # Pre: 1.4L, Post: 1.45L, Predicted: 3.5L
        # Variation = (1.45 - 1.4) / 3.5 * 100 = 1.4% < 7%
        bd_class, _, _ = BronchodilatorEvaluator.evaluate(
            fev1_pre_bd=1.4,
            fev1_post_bd=1.45,
            fev1_predicted=3.5,
            exam_is_normal=False,
        )
        assert bd_class == BronchodilatorResponse.NEGATIVE

    def test_normal_pattern_no_severity_grading(self) -> None:
        """Test normal pattern: no severity grading needed."""
        # Pattern classification
        pattern = PatternClassifier.classify(
            fvc_observed=4.5,
            fvc_lln=3.5,
            fev1_fvc_observed=80.0,
            fev1_fvc_lln=72.0,
            fev1_observed=3.6,
            fev1_lln=2.8,
        )
        assert pattern == VentilatoryPattern.NORMAL

        # Should NOT grade severity for normal
        assert SeverityClassifier.should_grade_severity(pattern) is False

    def test_nonspecific_pattern_no_fibrosis(self) -> None:
        """Test nonspecific pattern: no fibrosis suspicion (Regra 6)."""
        pattern = PatternClassifier.classify(
            fvc_observed=2.8,
            fvc_lln=3.5,  # FVC < LLN
            fev1_fvc_observed=85.0,
            fev1_fvc_lln=72.0,  # ratio >= LLN
            fev1_observed=2.3,
            fev1_lln=2.8,  # FEV1 < LLN
            fibrosis_suspicion=False,
        )
        assert pattern == VentilatoryPattern.NONSPECIFIC

        # Non-specific patterns do NOT have severity grading
        assert SeverityClassifier.should_grade_severity(pattern) is False

    def test_probable_restrictive_with_fibrosis(self) -> None:
        """Test probable restrictive pattern with fibrosis suspicion (Regra 7/8)."""
        pattern = PatternClassifier.classify(
            fvc_observed=2.8,
            fvc_lln=3.5,  # FVC < LLN
            fev1_fvc_observed=85.0,
            fev1_fvc_lln=72.0,  # ratio >= LLN
            fev1_observed=2.3,
            fev1_lln=2.8,  # FEV1 < LLN
            fibrosis_suspicion=True,  # With fibrosis
        )
        assert pattern == VentilatoryPattern.PROBABLE_RESTRICTIVE

        # Probable restrictive patterns do NOT have severity grading
        assert SeverityClassifier.should_grade_severity(pattern) is False

    def test_inadequate_quality_overrides_classification(self) -> None:
        """Test that inadequate quality (Grade F) overrides any pattern classification."""
        # Even with normal values, Grade F should return INADEQUATE_QUALITY
        pattern = PatternClassifier.classify(
            fvc_observed=4.5,
            fvc_lln=3.5,
            fev1_fvc_observed=80.0,
            fev1_fvc_lln=72.0,
            fev1_observed=3.6,
            fev1_lln=2.8,
            quality_grade=QualityGrade.F,
        )
        assert pattern == VentilatoryPattern.INADEQUATE_QUALITY

        # Inadequate quality patterns should NOT have severity grading
        assert SeverityClassifier.should_grade_severity(pattern) is False

    def test_obstructive_with_reduced_fvc_suggests_pletismography(self) -> None:
        """Test that obstructive with reduced FVC (Regra 4) pattern is classified correctly."""
        pattern = PatternClassifier.classify(
            fvc_observed=3.0,
            fvc_lln=3.5,  # FVC < LLN
            fev1_fvc_observed=60.0,
            fev1_fvc_lln=72.0,  # ratio < LLN
            fev1_observed=2.0,
            fev1_lln=2.8,  # FEV1 < LLN
            fev1_pct=57.0,  # VEF1 57%
            fvc_pct=75.0,   # CVF 75%
            # diff = 75 - 57 = 18 < 25 -> no air trapping -> suggests pletismography
        )
        assert pattern == VentilatoryPattern.OBSTRUCTIVE_WITH_REDUCED_FVC

        # Should still have severity grading
        assert SeverityClassifier.should_grade_severity(pattern) is True

        # Interpretation should mention pletismography
        interpretation = PatternClassifier.get_interpretation(pattern, Severity.MODERATE)
        assert "pletismografia" in interpretation.lower()
