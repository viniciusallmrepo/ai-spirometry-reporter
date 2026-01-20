"""Analysis result schemas for spirometry interpretation."""

from pydantic import BaseModel, Field

from src.schemas.enums import BronchodilatorResponse, QualityGrade, Severity, VentilatoryPattern


class ReferenceValues(BaseModel):
    """
    Predicted (reference) values calculated using GLI-2012 equations.

    All values in liters (L) or liters per second (L/s).
    """

    fvc_pred: float | None = Field(None, description="Predicted FVC (L)")
    fev1_pred: float | None = Field(None, description="Predicted FEV1 (L)")
    fev1_fvc_pred: float | None = Field(None, description="Predicted FEV1/FVC ratio (%)")
    fef25_75_pred: float | None = Field(None, description="Predicted FEF25-75% (L/s)")
    pef_pred: float | None = Field(None, description="Predicted PEF (L/s)")

    # Lower Limit of Normal (LLN) - critical for pattern classification
    fvc_lln: float | None = Field(None, description="FVC Lower Limit of Normal (L)")
    fev1_lln: float | None = Field(None, description="FEV1 Lower Limit of Normal (L)")
    fev1_fvc_lln: float | None = Field(None, description="FEV1/FVC LLN (%)")
    fef25_75_lln: float | None = Field(None, description="FEF25-75% LLN (L/s)")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "fvc_pred": 3.42,
                    "fev1_pred": 2.78,
                    "fev1_fvc_pred": 81.3,
                    "fef25_75_pred": 2.85,
                    "fvc_lln": 2.68,
                    "fev1_lln": 2.12,
                    "fev1_fvc_lln": 72.5,
                    "fef25_75_lln": 1.45,
                }
            ]
        }
    }


class Percentages(BaseModel):
    """
    Measured values as percentage of predicted values.

    Used for severity grading and clinical interpretation.
    """

    fvc_pct: float | None = Field(None, ge=0, le=300, description="FVC % of predicted")
    fev1_pct: float | None = Field(None, ge=0, le=300, description="FEV1 % of predicted")
    fev1_fvc_pct: float | None = Field(None, ge=0, le=200, description="FEV1/FVC % of predicted")
    fef25_75_pct: float | None = Field(None, ge=0, le=300, description="FEF25-75% % of predicted")
    pef_pct: float | None = Field(None, ge=0, le=300, description="PEF % of predicted")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "fvc_pct": 83.3,
                    "fev1_pct": 70.1,
                    "fev1_fvc_pct": 84.2,
                    "fef25_75_pct": 43.9,
                    "pef_pct": 82.5,
                }
            ]
        }
    }


class ZScores(BaseModel):
    """
    Z-scores for spirometry values.

    Z-score represents how many standard deviations the measured value
    is from the predicted value. Critical for LLN-based classification.

    LLN is defined as z-score = -1.645 (5th percentile).
    """

    fvc_z: float | None = Field(None, ge=-10, le=10, description="FVC z-score")
    fev1_z: float | None = Field(None, ge=-10, le=10, description="FEV1 z-score")
    fev1_fvc_z: float | None = Field(None, ge=-10, le=10, description="FEV1/FVC z-score")
    fef25_75_z: float | None = Field(None, ge=-10, le=10, description="FEF25-75% z-score")
    pef_z: float | None = Field(None, ge=-10, le=10, description="PEF z-score")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "fvc_z": -1.23,
                    "fev1_z": -2.15,
                    "fev1_fvc_z": -1.82,
                    "fef25_75_z": -3.45,
                    "pef_z": -1.05,
                }
            ]
        }
    }


class BDResponseData(BaseModel):
    """
    Bronchodilator response analysis.

    Response is POSITIVE if BOTH criteria are met:
    - Absolute increase ≥ 200 mL in FEV1
    - Relative increase ≥ 12% from baseline FEV1
    """

    classification: BronchodilatorResponse
    fev1_change_ml: float | None = Field(
        None,
        description="Absolute change in FEV1 (mL)",
    )
    fev1_change_pct: float | None = Field(
        None,
        ge=-100,
        le=500,
        description="Relative change in FEV1 (%)",
    )
    fvc_change_ml: float | None = Field(
        None,
        description="Absolute change in FVC (mL)",
    )
    fvc_change_pct: float | None = Field(
        None,
        ge=-100,
        le=500,
        description="Relative change in FVC (%)",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "classification": "POSITIVE",
                    "fev1_change_ml": 250,
                    "fev1_change_pct": 15.3,
                    "fvc_change_ml": 180,
                    "fvc_change_pct": 8.2,
                }
            ]
        }
    }


class SpirometryAnalysis(BaseModel):
    """
    Complete spirometry analysis results.

    Includes pattern classification, severity grading, reference values,
    and bronchodilator response if applicable.
    """

    # Primary classification
    pattern: VentilatoryPattern = Field(
        description="Ventilatory pattern based on LLN criteria"
    )
    severity: Severity | None = Field(
        None,
        description="Severity grade based on FEV1 % predicted (only for obstructive/mixed)",
    )

    # Calculated values
    reference_values: ReferenceValues
    percentages: Percentages
    z_scores: ZScores

    # Quality assessment
    quality_grade: QualityGrade = Field(
        description="Technical quality grade (A-F)"
    )
    quality_notes: str | None = Field(
        None,
        max_length=500,
        description="Notes about technical quality and acceptability",
    )

    # Bronchodilator response
    bd_response: BDResponseData | None = Field(
        None,
        description="Bronchodilator response analysis if post-BD values available",
    )

    # Interpretation aids
    interpretation_notes: str | None = Field(
        None,
        max_length=1000,
        description="Additional clinical interpretation notes",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "pattern": "OBSTRUCTIVE",
                    "severity": "MODERATE",
                    "reference_values": {
                        "fvc_pred": 3.42,
                        "fev1_pred": 2.78,
                        "fev1_fvc_lln": 72.5,
                    },
                    "percentages": {
                        "fvc_pct": 83.3,
                        "fev1_pct": 65.8,
                    },
                    "z_scores": {
                        "fvc_z": -1.23,
                        "fev1_z": -2.15,
                    },
                    "quality_grade": "A",
                    "bd_response": {
                        "classification": "POSITIVE",
                        "fev1_change_ml": 250,
                        "fev1_change_pct": 13.7,
                    },
                }
            ]
        }
    }
