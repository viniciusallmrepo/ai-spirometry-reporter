"""Pydantic schemas for spirometry data models."""

from src.schemas.analysis import (
    BDResponseData,
    Percentages,
    ReferenceValues,
    SpirometryAnalysis,
    ZScores,
)
from src.schemas.enums import (
    BronchodilatorResponse,
    QualityGrade,
    Sex,
    Severity,
    VentilatoryPattern,
)
from src.schemas.input import PatientData, SpirometryInput, SpirometryValues
from src.schemas.quality import (
    ManeuverData,
    QualityAssessmentInput,
    QualityAssessmentResult,
)
from src.schemas.report import SpirometryReport

__all__ = [
    # Enums
    "Sex",
    "VentilatoryPattern",
    "Severity",
    "QualityGrade",
    "BronchodilatorResponse",
    # Input schemas
    "PatientData",
    "SpirometryValues",
    "SpirometryInput",
    # Analysis schemas
    "ReferenceValues",
    "Percentages",
    "ZScores",
    "BDResponseData",
    "SpirometryAnalysis",
    # Report schemas
    "SpirometryReport",
    # Quality schemas
    "ManeuverData",
    "QualityAssessmentInput",
    "QualityAssessmentResult",
]
