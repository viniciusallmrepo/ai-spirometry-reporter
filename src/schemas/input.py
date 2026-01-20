"""Input schemas for spirometry data."""

from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field, field_validator

from src.schemas.enums import Sex


class PatientData(BaseModel):
    """Patient demographic and anthropometric data required for GLI-2012 calculations."""

    name: Annotated[str, Field(min_length=1, max_length=200)]
    age: Annotated[int, Field(ge=3, le=95, description="Age in years (3-95 for GLI-2012)")]
    sex: Sex
    height_cm: Annotated[
        float,
        Field(ge=50.0, le=250.0, description="Height in centimeters"),
    ]
    weight_kg: Annotated[
        float,
        Field(ge=10.0, le=300.0, description="Weight in kilograms"),
    ]

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "name": "João Silva",
                    "age": 45,
                    "sex": "M",
                    "height_cm": 175.0,
                    "weight_kg": 78.5,
                }
            ]
        }
    }


class SpirometryValues(BaseModel):
    """
    Spirometry measurement values.

    All volume measurements in liters (L).
    Flow measurements in liters per second (L/s).
    Ratios in percentage (%).
    """

    # Pre-bronchodilator values
    fvc: Annotated[
        float | None,
        Field(ge=0.0, le=10.0, description="Forced Vital Capacity in liters"),
    ] = None
    fev1: Annotated[
        float | None,
        Field(ge=0.0, le=10.0, description="Forced Expiratory Volume in 1 second (liters)"),
    ] = None
    fev1_fvc_ratio: Annotated[
        float | None,
        Field(ge=0.0, le=100.0, description="FEV1/FVC ratio as percentage"),
    ] = None
    fef25_75: Annotated[
        float | None,
        Field(ge=0.0, le=15.0, description="Forced Expiratory Flow 25-75% (L/s)"),
    ] = None
    pef: Annotated[
        float | None,
        Field(ge=0.0, le=20.0, description="Peak Expiratory Flow (L/s)"),
    ] = None

    # Post-bronchodilator values (optional)
    fvc_post_bd: Annotated[
        float | None,
        Field(ge=0.0, le=10.0, description="FVC after bronchodilator (liters)"),
    ] = None
    fev1_post_bd: Annotated[
        float | None,
        Field(ge=0.0, le=10.0, description="FEV1 after bronchodilator (liters)"),
    ] = None

    @field_validator("fev1_fvc_ratio")
    @classmethod
    def validate_ratio(cls, v: float | None) -> float | None:
        """Ensure FEV1/FVC ratio is between 0 and 100%."""
        if v is not None and (v < 0 or v > 100):
            raise ValueError("FEV1/FVC ratio must be between 0 and 100%")
        return v

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "fvc": 3.85,
                    "fev1": 2.95,
                    "fev1_fvc_ratio": 76.6,
                    "fef25_75": 2.45,
                    "pef": 8.2,
                    "fvc_post_bd": 3.92,
                    "fev1_post_bd": 3.15,
                }
            ]
        }
    }


class ClinicalContext(BaseModel):
    """
    Clinical context for spirometry interpretation.

    This information helps guide pattern classification, especially
    for differentiating nonspecific vs probable restrictive patterns.
    """

    fibrosis_suspicion: bool = Field(
        default=False,
        description="Clinical suspicion of pulmonary fibrosis (ILD, IPF, etc.)",
    )
    clinical_notes: str | None = Field(
        default=None,
        max_length=1000,
        description="Additional clinical notes or history",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "fibrosis_suspicion": True,
                    "clinical_notes": "Paciente com TC de tórax sugestiva de fibrose pulmonar",
                }
            ]
        }
    }


class SpirometryInput(BaseModel):
    """
    Complete input data for spirometry analysis.

    Combines patient demographics with spirometry measurements and metadata.
    """

    patient: PatientData
    values: SpirometryValues

    # Clinical context (optional)
    clinical_context: ClinicalContext | None = Field(
        default=None,
        description="Clinical context for interpretation (fibrosis suspicion, etc.)",
    )

    # Metadata
    exam_date: date | None = Field(
        default=None,
        description="Date of examination",
    )
    equipment: str | None = Field(
        default=None,
        max_length=100,
        description="Spirometer equipment name/model",
    )
    technician: str | None = Field(
        default=None,
        max_length=200,
        description="Technician who performed the exam",
    )

    @field_validator("values")
    @classmethod
    def validate_minimum_values(cls, v: SpirometryValues) -> SpirometryValues:
        """
        Ensure at minimum FVC and FEV1 are provided for analysis.

        These are the minimum required values for ventilatory pattern classification.
        """
        if v.fvc is None or v.fev1 is None:
            raise ValueError("At minimum, FVC and FEV1 values are required for analysis")
        return v

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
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
                        "fef25_75": 1.25,
                        "pef": 5.8,
                    },
                    "exam_date": "2026-01-15",
                    "equipment": "MicroLab MK8",
                }
            ]
        }
    }
