"""Enumerations for medical classification in spirometry interpretation."""

from enum import Enum


class Sex(str, Enum):
    """Biological sex for GLI-2012 reference equations."""

    MALE = "M"
    FEMALE = "F"


class VentilatoryPattern(str, Enum):
    """
    Ventilatory pattern classification based on SBPT 2024 and feedback Dra. Milena.

    Classification uses LLN (Lower Limit of Normal), NOT fixed percentages.
    NOTE: "MIXED" pattern is NOT used per pneumologist guidance.

    Patterns:
    - NORMAL: All values >= LLN
    - OBSTRUCTIVE: FEV1/FVC < LLN, FEV1 < LLN, FVC >= LLN
    - OBSTRUCTIVE_MILD_REDUCED_FLOWS: FEV1/FVC < LLN, FEV1 >= LLN, FEF25-75 < LLN
    - OBSTRUCTIVE_WITH_REDUCED_FVC: FEV1/FVC < LLN, FEV1 < LLN, FVC < LLN, (FVC%-FEV1%) < 25%
    - OBSTRUCTIVE_WITH_AIR_TRAPPING: FEV1/FVC < LLN, FEV1 < LLN, FVC < LLN, (FVC%-FEV1%) >= 25%
    - NONSPECIFIC: FEV1/FVC >= LLN, FEV1 < LLN, FVC < LLN, no fibrosis
    - PROBABLE_RESTRICTIVE: FEV1/FVC >= LLN, FEV1 < LLN, FVC < LLN, with fibrosis suspicion
    - INADEQUATE_QUALITY: Quality grade F (cannot interpret)
    """

    NORMAL = "NORMAL"

    # Obstructive patterns
    OBSTRUCTIVE = "OBSTRUCTIVE"
    OBSTRUCTIVE_MILD_REDUCED_FLOWS = "OBSTRUCTIVE_MILD_REDUCED_FLOWS"
    OBSTRUCTIVE_WITH_REDUCED_FVC = "OBSTRUCTIVE_WITH_REDUCED_FVC"
    OBSTRUCTIVE_WITH_AIR_TRAPPING = "OBSTRUCTIVE_WITH_AIR_TRAPPING"

    # Non-obstructive patterns with reduced FVC
    NONSPECIFIC = "NONSPECIFIC"
    PROBABLE_RESTRICTIVE = "PROBABLE_RESTRICTIVE"

    # Quality issues
    INADEQUATE_QUALITY = "INADEQUATE_QUALITY"

    # Legacy (kept for backward compatibility but should not be used)
    RESTRICTIVE = "RESTRICTIVE"
    MIXED = "MIXED"


class Severity(str, Enum):
    """
    Severity grading based on SBPT 2024 guidelines.

    For Obstructive (DVO) - based on FEV1 % predicted:
    - MILD (Leve): FEV1 ≥ 60% predicted
    - MODERATE (Moderado): FEV1 41-59% predicted
    - SEVERE (Acentuado): FEV1 ≤ 40% predicted

    For Restrictive (DVR) - based on CVF % predicted:
    - MILD (Leve): CVF > 65% predicted (up to LLN)
    - MODERATE (Moderado): CVF 51-65% predicted
    - SEVERE (Acentuado): CVF ≤ 50% predicted

    Reference: SBPT 2024 - Quadro 7
    """

    MILD = "MILD"
    MODERATE = "MODERATE"
    SEVERE = "SEVERE"


class QualityGrade(str, Enum):
    """
    Technical quality grading based on ATS/ERS criteria.

    Grades:
    - A: 3+ acceptable maneuvers, variability ≤ 100mL
    - B: 3+ acceptable maneuvers, variability 101-150mL
    - C: 2+ acceptable maneuvers, variability ≤ 200mL
    - D: 2+ acceptable maneuvers, variability 201-250mL
    - F: < 2 acceptable maneuvers or variability > 250mL
    """

    A = "A"
    B = "B"
    C = "C"
    D = "D"
    F = "F"


class BronchodilatorResponse(str, Enum):
    """
    Bronchodilator response classification.

    POSITIVE: Increase ≥ 200mL AND ≥ 12% from baseline FEV1
    NEGATIVE: Does not meet positive criteria
    NOT_PERFORMED: No post-BD measurements available
    """

    POSITIVE = "POSITIVE"
    NEGATIVE = "NEGATIVE"
    NOT_PERFORMED = "NOT_PERFORMED"
