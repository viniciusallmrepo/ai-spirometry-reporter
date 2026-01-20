"""
Quality assessment schemas for spirometry maneuvers.

Defines data structures for individual maneuvers and quality evaluation
according to ATS/ERS 2022 technical standards.
"""

from typing import Annotated

from pydantic import BaseModel, Field

from src.schemas.enums import QualityGrade


class ManeuverData(BaseModel):
    """
    Data from a single spirometry maneuver attempt.

    Used for quality assessment according to ATS/ERS criteria.
    """

    fvc: Annotated[
        float,
        Field(ge=0.0, le=10.0, description="FVC value for this maneuver (liters)"),
    ]
    fev1: Annotated[
        float,
        Field(ge=0.0, le=10.0, description="FEV1 value for this maneuver (liters)"),
    ]
    pef: Annotated[
        float | None,
        Field(ge=0.0, le=20.0, description="PEF for this maneuver (L/s)"),
    ] = None

    # Acceptability criteria
    is_acceptable: Annotated[
        bool,
        Field(description="Whether maneuver meets ATS/ERS acceptability criteria"),
    ] = True
    extrapolated_volume: Annotated[
        float | None,
        Field(ge=0.0, le=1.0, description="Back-extrapolated volume (liters)"),
    ] = None
    expiratory_time: Annotated[
        float | None,
        Field(ge=0.0, le=30.0, description="Duration of expiration (seconds)"),
    ] = None

    # Quality issues (if any)
    has_cough: bool = False
    has_glottis_closure: bool = False
    has_leak: bool = False
    has_early_termination: bool = False

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "fvc": 3.85,
                    "fev1": 3.10,
                    "pef": 6.5,
                    "is_acceptable": True,
                    "extrapolated_volume": 0.08,
                    "expiratory_time": 8.2,
                    "has_cough": False,
                    "has_glottis_closure": False,
                    "has_leak": False,
                    "has_early_termination": False,
                }
            ]
        }
    }


class QualityAssessmentInput(BaseModel):
    """
    Input data for quality assessment evaluation.

    Contains all maneuvers performed during the spirometry test.
    """

    maneuvers: Annotated[
        list[ManeuverData],
        Field(min_length=1, max_length=10, description="List of all maneuver attempts"),
    ]

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "maneuvers": [
                        {"fvc": 3.85, "fev1": 3.10, "is_acceptable": True},
                        {"fvc": 3.92, "fev1": 3.15, "is_acceptable": True},
                        {"fvc": 3.88, "fev1": 3.12, "is_acceptable": True},
                    ]
                }
            ]
        }
    }


class QualityAssessmentResult(BaseModel):
    """
    Result of spirometry quality assessment.

    Contains quality grade and detailed explanation according to ATS/ERS criteria.
    """

    quality_grade: QualityGrade
    acceptable_maneuvers_count: Annotated[
        int,
        Field(ge=0, description="Number of acceptable maneuvers"),
    ]
    total_maneuvers_count: Annotated[
        int,
        Field(ge=0, description="Total number of maneuvers attempted"),
    ]
    fvc_variability_ml: Annotated[
        float,
        Field(ge=0.0, description="FVC variability between best maneuvers (mL)"),
    ]
    fev1_variability_ml: Annotated[
        float,
        Field(ge=0.0, description="FEV1 variability between best maneuvers (mL)"),
    ]

    quality_notes: Annotated[
        str,
        Field(description="Detailed notes about quality assessment"),
    ]
    quality_issues: Annotated[
        list[str],
        Field(description="List of quality issues detected"),
    ] = []

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "quality_grade": "A",
                    "acceptable_maneuvers_count": 3,
                    "total_maneuvers_count": 3,
                    "fvc_variability_ml": 70.0,
                    "fev1_variability_ml": 50.0,
                    "quality_notes": "Exame de excelente qualidade. 3 manobras aceitáveis com variabilidade de 70mL na CVF.",
                    "quality_issues": [],
                }
            ]
        }
    }
