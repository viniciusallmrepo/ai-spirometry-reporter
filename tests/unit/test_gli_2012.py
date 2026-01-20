"""
Unit tests for GLI-2012 reference value calculator.

Tests verify:
1. Predicted values are calculated correctly
2. LLN (Lower Limit of Normal) is properly computed
3. Z-scores are accurate
4. Percent predicted values are correct
5. Edge cases (children, elderly, different sexes)
"""

import pytest

from src.calculators.gli_2012 import GLI2012Calculator
from src.schemas.enums import Sex


class TestGLI2012Calculator:
    """Test GLI-2012 reference value calculations."""

    @pytest.fixture
    def calculator(self) -> GLI2012Calculator:
        """Create a GLI-2012 calculator instance."""
        return GLI2012Calculator()

    def test_fvc_adult_male(self, calculator: GLI2012Calculator) -> None:
        """
        Test FVC calculation for adult male.

        Reference case: 45-year-old male, 175cm tall.
        """
        result = calculator.calculate_fvc(
            height_cm=175.0,
            age=45,
            sex=Sex.MALE,
        )

        # Verify predicted value is reasonable
        assert "predicted" in result
        assert 3.0 < result["predicted"] < 6.0, "FVC predicted should be in typical range"

        # Verify LLN is less than predicted
        assert "lln" in result
        assert result["lln"] < result["predicted"], "LLN should be less than predicted"

        # LLN should be roughly 80% of predicted for adults
        lln_ratio = result["lln"] / result["predicted"]
        assert 0.70 < lln_ratio < 0.90, "LLN should be 70-90% of predicted"

    def test_fvc_with_observed_value(self, calculator: GLI2012Calculator) -> None:
        """Test FVC calculation with observed value."""
        result = calculator.calculate_fvc(
            height_cm=175.0,
            age=45,
            sex=Sex.MALE,
            observed=4.2,
        )

        # Should include z-score and percent predicted
        assert "z_score" in result
        assert "percent_predicted" in result

        # Percent predicted should be reasonable
        assert result["percent_predicted"] > 0
        assert result["percent_predicted"] < 200

        # Z-score should be reasonable (-5 to +5)
        assert -5 < result["z_score"] < 5

    def test_fev1_adult_female(self, calculator: GLI2012Calculator) -> None:
        """
        Test FEV1 calculation for adult female.

        Reference case: 52-year-old female, 162cm tall.
        """
        result = calculator.calculate_fev1(
            height_cm=162.0,
            age=52,
            sex=Sex.FEMALE,
        )

        # Verify predicted value is reasonable
        assert "predicted" in result
        assert 1.5 < result["predicted"] < 4.0, "FEV1 predicted should be in typical range"

        # Verify LLN
        assert "lln" in result
        assert result["lln"] < result["predicted"]

    def test_fev1_fvc_ratio(self, calculator: GLI2012Calculator) -> None:
        """Test FEV1/FVC ratio calculation."""
        result = calculator.calculate_fev1_fvc_ratio(
            height_cm=175.0,
            age=45,
            sex=Sex.MALE,
        )

        # FEV1/FVC ratio should be percentage
        assert "predicted" in result
        assert 70 < result["predicted"] < 95, "FEV1/FVC predicted should be 70-95%"

        # LLN should be lower
        assert "lln" in result
        assert 60 < result["lln"] < 85, "FEV1/FVC LLN should be 60-85%"

    def test_fev1_fvc_ratio_with_observed(self, calculator: GLI2012Calculator) -> None:
        """Test FEV1/FVC ratio with observed value."""
        result = calculator.calculate_fev1_fvc_ratio(
            height_cm=175.0,
            age=45,
            sex=Sex.MALE,
            observed=78.5,
        )

        assert "z_score" in result
        assert "percent_predicted" in result

        # For ratio close to predicted, z-score should be near 0
        assert -2 < result["z_score"] < 2

    def test_fef25_75(self, calculator: GLI2012Calculator) -> None:
        """Test FEF25-75% calculation."""
        result = calculator.calculate_fef25_75(
            height_cm=170.0,
            age=40,
            sex=Sex.FEMALE,
        )

        # FEF25-75 should be in typical range
        assert "predicted" in result
        assert 1.0 < result["predicted"] < 6.0, "FEF25-75 should be 1-6 L/s"

        assert "lln" in result
        assert result["lln"] < result["predicted"]

    def test_child_values(self, calculator: GLI2012Calculator) -> None:
        """Test calculations for child (age 8)."""
        result = calculator.calculate_fvc(
            height_cm=130.0,
            age=8,
            sex=Sex.MALE,
        )

        # Child should have smaller predicted values
        assert "predicted" in result
        assert 1.0 < result["predicted"] < 3.0, "Child FVC should be smaller"

    def test_elderly_values(self, calculator: GLI2012Calculator) -> None:
        """Test calculations for elderly person (age 80)."""
        result = calculator.calculate_fev1(
            height_cm=165.0,
            age=80,
            sex=Sex.FEMALE,
        )

        # Elderly should have reduced predicted values
        assert "predicted" in result
        assert 1.0 < result["predicted"] < 3.0, "Elderly FEV1 should be reduced"

    def test_height_effect(self, calculator: GLI2012Calculator) -> None:
        """Test that taller individuals have higher predicted values."""
        short_result = calculator.calculate_fvc(
            height_cm=160.0,
            age=40,
            sex=Sex.MALE,
        )

        tall_result = calculator.calculate_fvc(
            height_cm=190.0,
            age=40,
            sex=Sex.MALE,
        )

        # Taller person should have higher predicted FVC
        assert tall_result["predicted"] > short_result["predicted"]

    def test_age_effect(self, calculator: GLI2012Calculator) -> None:
        """Test that predicted values decline with age."""
        young_result = calculator.calculate_fev1(
            height_cm=175.0,
            age=25,
            sex=Sex.MALE,
        )

        older_result = calculator.calculate_fev1(
            height_cm=175.0,
            age=65,
            sex=Sex.MALE,
        )

        # Older person should have lower predicted FEV1
        assert older_result["predicted"] < young_result["predicted"]

    def test_sex_difference(self, calculator: GLI2012Calculator) -> None:
        """Test that males have higher predicted values than females (same height/age)."""
        male_result = calculator.calculate_fvc(
            height_cm=170.0,
            age=40,
            sex=Sex.MALE,
        )

        female_result = calculator.calculate_fvc(
            height_cm=170.0,
            age=40,
            sex=Sex.FEMALE,
        )

        # Males typically have higher predicted values
        assert male_result["predicted"] > female_result["predicted"]

    def test_lln_corresponds_to_z_score(self, calculator: GLI2012Calculator) -> None:
        """
        Test that LLN corresponds to z-score of -1.645.

        When observed value equals LLN, z-score should be approximately -1.645.
        """
        result = calculator.calculate_fev1(
            height_cm=175.0,
            age=45,
            sex=Sex.MALE,
        )

        lln = result["lln"]

        # Calculate z-score when observed equals LLN
        result_at_lln = calculator.calculate_fev1(
            height_cm=175.0,
            age=45,
            sex=Sex.MALE,
            observed=lln,
        )

        # Z-score should be approximately -1.645 (5th percentile)
        assert -1.8 < result_at_lln["z_score"] < -1.5

    def test_percent_predicted_at_predicted_value(self, calculator: GLI2012Calculator) -> None:
        """Test that percent predicted is 100% when observed equals predicted."""
        result_no_obs = calculator.calculate_fvc(
            height_cm=170.0,
            age=50,
            sex=Sex.FEMALE,
        )

        predicted = result_no_obs["predicted"]

        # Use predicted as observed
        result_with_obs = calculator.calculate_fvc(
            height_cm=170.0,
            age=50,
            sex=Sex.FEMALE,
            observed=predicted,
        )

        # Should be 100% (allowing small rounding error)
        assert 99.5 < result_with_obs["percent_predicted"] < 100.5

        # Z-score should be near 0
        assert -0.1 < result_with_obs["z_score"] < 0.1

    def test_calculate_all_parameters(self, calculator: GLI2012Calculator) -> None:
        """Test calculating all parameters at once."""
        results = calculator.calculate_all_parameters(
            height_cm=175.0,
            age=45,
            sex=Sex.MALE,
            fvc_observed=4.2,
            fev1_observed=3.1,
            fev1_fvc_observed=73.8,
            fef25_75_observed=2.5,
        )

        # Should return all four parameters
        assert "fvc" in results
        assert "fev1" in results
        assert "fev1_fvc" in results
        assert "fef25_75" in results

        # Each should have all fields
        for param_name, param_data in results.items():
            assert "predicted" in param_data
            assert "lln" in param_data
            assert "z_score" in param_data
            assert "percent_predicted" in param_data

    def test_obstructive_pattern_detection(self, calculator: GLI2012Calculator) -> None:
        """
        Test values typical of obstructive pattern.

        In obstruction, FEV1/FVC ratio is reduced below LLN.
        """
        # Get reference values
        ratio_ref = calculator.calculate_fev1_fvc_ratio(
            height_cm=170.0,
            age=55,
            sex=Sex.MALE,
        )

        # Simulate obstructive pattern: ratio below LLN
        obstructive_ratio = ratio_ref["lln"] - 5.0

        result = calculator.calculate_fev1_fvc_ratio(
            height_cm=170.0,
            age=55,
            sex=Sex.MALE,
            observed=obstructive_ratio,
        )

        # Z-score should be negative (below predicted)
        assert result["z_score"] < -1.645, "Obstructive pattern should have z-score < -1.645"

    def test_normal_pattern_values(self, calculator: GLI2012Calculator) -> None:
        """
        Test values typical of normal pattern.

        Normal: FEV1, FVC, and FEV1/FVC all above LLN.
        """
        results = calculator.calculate_all_parameters(
            height_cm=175.0,
            age=40,
            sex=Sex.MALE,
        )

        # Get normal values (100% of predicted)
        normal_fvc = results["fvc"]["predicted"]
        normal_fev1 = results["fev1"]["predicted"]
        normal_ratio = results["fev1_fvc"]["predicted"]

        # Calculate with normal observed values
        results_normal = calculator.calculate_all_parameters(
            height_cm=175.0,
            age=40,
            sex=Sex.MALE,
            fvc_observed=normal_fvc,
            fev1_observed=normal_fev1,
            fev1_fvc_observed=normal_ratio,
        )

        # All should be at or above LLN (z-score > -1.645)
        assert results_normal["fvc"]["z_score"] > -1.645
        assert results_normal["fev1"]["z_score"] > -1.645
        assert results_normal["fev1_fvc"]["z_score"] > -1.645
