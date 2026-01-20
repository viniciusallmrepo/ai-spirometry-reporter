"""
Technical quality assessment for spirometry tests.

Evaluates spirometry test quality according to ATS/ERS 2022 standards
based on number of acceptable maneuvers and variability between them.

References:
- ATS/ERS Technical Standards 2019: Standardisation of spirometry
- Graham et al. (2019) - ERS/ATS standards for single-breath DLCO
"""

from src.schemas.enums import QualityGrade
from src.schemas.quality import ManeuverData, QualityAssessmentInput, QualityAssessmentResult


class QualityEvaluator:
    """
    Evaluate spirometry test quality according to ATS/ERS criteria.

    Quality grading based on:
    1. Number of acceptable maneuvers (≥3 for A/B, ≥2 for C/D, <2 for F)
    2. Variability in FVC and FEV1 between best maneuvers

    Grading Criteria (ATS/ERS 2022):
    - Grade A: ≥3 acceptable, variability ≤100mL
    - Grade B: ≥3 acceptable, variability 101-150mL
    - Grade C: ≥2 acceptable, variability ≤200mL
    - Grade D: ≥2 acceptable, variability 201-250mL
    - Grade F: <2 acceptable OR variability >250mL

    Example Usage:
        ```python
        evaluator = QualityEvaluator()

        maneuvers = [
            ManeuverData(fvc=3.85, fev1=3.10, is_acceptable=True),
            ManeuverData(fvc=3.92, fev1=3.15, is_acceptable=True),
            ManeuverData(fvc=3.88, fev1=3.12, is_acceptable=True),
        ]

        input_data = QualityAssessmentInput(maneuvers=maneuvers)
        result = evaluator.evaluate_quality(input_data)

        print(result.quality_grade)  # QualityGrade.A
        print(result.quality_notes)  # Portuguese explanation
        ```
    """

    # Quality grade thresholds (in mL)
    GRADE_A_MAX_VARIABILITY = 100
    GRADE_B_MAX_VARIABILITY = 150
    GRADE_C_MAX_VARIABILITY = 200
    GRADE_D_MAX_VARIABILITY = 250

    # Minimum acceptable maneuvers
    MIN_MANEUVERS_FOR_AB = 3
    MIN_MANEUVERS_FOR_CD = 2

    @staticmethod
    def evaluate_quality(assessment_input: QualityAssessmentInput) -> QualityAssessmentResult:
        """
        Evaluate spirometry test quality based on maneuvers.

        Args:
            assessment_input: Quality assessment input with all maneuvers

        Returns:
            QualityAssessmentResult with grade and detailed notes

        Example:
            ```python
            input_data = QualityAssessmentInput(maneuvers=[...])
            result = QualityEvaluator.evaluate_quality(input_data)
            ```
        """
        maneuvers = assessment_input.maneuvers
        total_count = len(maneuvers)

        # Filter acceptable maneuvers
        acceptable_maneuvers = [m for m in maneuvers if m.is_acceptable]
        acceptable_count = len(acceptable_maneuvers)

        # Calculate variability if we have at least 2 acceptable maneuvers
        if acceptable_count >= 2:
            fvc_variability_ml = QualityEvaluator._calculate_variability(
                acceptable_maneuvers, "fvc"
            )
            fev1_variability_ml = QualityEvaluator._calculate_variability(
                acceptable_maneuvers, "fev1"
            )
            # Use the larger variability for grading (more conservative)
            max_variability_ml = max(fvc_variability_ml, fev1_variability_ml)
        else:
            fvc_variability_ml = 0.0
            fev1_variability_ml = 0.0
            max_variability_ml = 0.0

        # Determine quality grade
        quality_grade = QualityEvaluator._determine_grade(
            acceptable_count, max_variability_ml
        )

        # Generate quality notes and issues
        quality_notes = QualityEvaluator._generate_quality_notes(
            quality_grade,
            acceptable_count,
            total_count,
            fvc_variability_ml,
            fev1_variability_ml,
        )

        quality_issues = QualityEvaluator._identify_quality_issues(
            maneuvers, acceptable_count, max_variability_ml
        )

        return QualityAssessmentResult(
            quality_grade=quality_grade,
            acceptable_maneuvers_count=acceptable_count,
            total_maneuvers_count=total_count,
            fvc_variability_ml=fvc_variability_ml,
            fev1_variability_ml=fev1_variability_ml,
            quality_notes=quality_notes,
            quality_issues=quality_issues,
        )

    @staticmethod
    def _calculate_variability(maneuvers: list[ManeuverData], parameter: str) -> float:
        """
        Calculate variability between best two maneuvers.

        Variability = difference between highest and second-highest values.

        Args:
            maneuvers: List of acceptable maneuvers
            parameter: Parameter to evaluate ('fvc' or 'fev1')

        Returns:
            Variability in mL (milliliters)
        """
        values = [getattr(m, parameter) for m in maneuvers]
        values_sorted = sorted(values, reverse=True)

        # Get two best values
        best = values_sorted[0]
        second_best = values_sorted[1] if len(values_sorted) > 1 else best

        # Calculate variability in mL (convert from liters)
        variability_ml = abs(best - second_best) * 1000

        return round(variability_ml, 1)

    @staticmethod
    def _determine_grade(acceptable_count: int, variability_ml: float) -> QualityGrade:
        """
        Determine quality grade based on ATS/ERS criteria.

        Args:
            acceptable_count: Number of acceptable maneuvers
            variability_ml: Maximum variability between maneuvers (mL)

        Returns:
            Quality grade (A, B, C, D, or F)
        """
        # Grade F: < 2 acceptable maneuvers OR variability > 250mL
        if acceptable_count < QualityEvaluator.MIN_MANEUVERS_FOR_CD:
            return QualityGrade.F

        if variability_ml > QualityEvaluator.GRADE_D_MAX_VARIABILITY:
            return QualityGrade.F

        # Grades A/B require ≥ 3 acceptable maneuvers
        if acceptable_count >= QualityEvaluator.MIN_MANEUVERS_FOR_AB:
            if variability_ml <= QualityEvaluator.GRADE_A_MAX_VARIABILITY:
                return QualityGrade.A
            elif variability_ml <= QualityEvaluator.GRADE_B_MAX_VARIABILITY:
                return QualityGrade.B

        # Grades C/D require ≥ 2 acceptable maneuvers
        if acceptable_count >= QualityEvaluator.MIN_MANEUVERS_FOR_CD:
            if variability_ml <= QualityEvaluator.GRADE_C_MAX_VARIABILITY:
                return QualityGrade.C
            elif variability_ml <= QualityEvaluator.GRADE_D_MAX_VARIABILITY:
                return QualityGrade.D

        # Fallback (should not reach here)
        return QualityGrade.F

    @staticmethod
    def _generate_quality_notes(
        grade: QualityGrade,
        acceptable_count: int,
        total_count: int,
        fvc_variability_ml: float,
        fev1_variability_ml: float,
    ) -> str:
        """
        Generate Portuguese quality notes explaining the grade.

        Args:
            grade: Assigned quality grade
            acceptable_count: Number of acceptable maneuvers
            total_count: Total maneuvers attempted
            fvc_variability_ml: FVC variability in mL
            fev1_variability_ml: FEV1 variability in mL

        Returns:
            Portuguese text explaining quality assessment
        """
        # Base description
        notes_parts = []

        # Maneuver count
        if acceptable_count == total_count:
            notes_parts.append(
                f"{acceptable_count} manobras aceitáveis de {total_count} realizadas"
            )
        else:
            notes_parts.append(
                f"{acceptable_count} manobras aceitáveis de {total_count} realizadas "
                f"({total_count - acceptable_count} não aceitáveis)"
            )

        # Variability
        if acceptable_count >= 2:
            notes_parts.append(
                f"Variabilidade: CVF {fvc_variability_ml:.0f}mL, "
                f"VEF1 {fev1_variability_ml:.0f}mL"
            )

        # Grade-specific comment
        grade_comments = {
            QualityGrade.A: "Exame de excelente qualidade técnica.",
            QualityGrade.B: "Exame de boa qualidade técnica.",
            QualityGrade.C: "Exame de qualidade técnica aceitável.",
            QualityGrade.D: "Exame de qualidade técnica marginal. Interpretação com cautela.",
            QualityGrade.F: "Exame de qualidade técnica inadequada. Repetição recomendada.",
        }

        notes_parts.insert(0, grade_comments[grade])

        return " ".join(notes_parts) + "."

    @staticmethod
    def _identify_quality_issues(
        maneuvers: list[ManeuverData],
        acceptable_count: int,
        variability_ml: float,
    ) -> list[str]:
        """
        Identify specific quality issues in the test.

        Args:
            maneuvers: All maneuvers (acceptable and not)
            acceptable_count: Number of acceptable maneuvers
            variability_ml: Variability in mL

        Returns:
            List of quality issue descriptions in Portuguese
        """
        issues = []

        # Check for insufficient acceptable maneuvers
        if acceptable_count < 3:
            if acceptable_count < 2:
                issues.append("Menos de 2 manobras aceitáveis")
            else:
                issues.append("Apenas 2 manobras aceitáveis (recomendado ≥3)")

        # Check for excessive variability
        if variability_ml > 250:
            issues.append(f"Variabilidade excessiva ({variability_ml:.0f}mL > 250mL)")
        elif variability_ml > 150:
            issues.append(f"Variabilidade elevada ({variability_ml:.0f}mL)")

        # Check for specific artifacts
        cough_count = sum(1 for m in maneuvers if m.has_cough)
        if cough_count > 0:
            issues.append(f"Tosse detectada em {cough_count} manobra(s)")

        glottis_count = sum(1 for m in maneuvers if m.has_glottis_closure)
        if glottis_count > 0:
            issues.append(f"Fechamento de glote em {glottis_count} manobra(s)")

        leak_count = sum(1 for m in maneuvers if m.has_leak)
        if leak_count > 0:
            issues.append(f"Vazamento em {leak_count} manobra(s)")

        early_term_count = sum(1 for m in maneuvers if m.has_early_termination)
        if early_term_count > 0:
            issues.append(f"Término precoce em {early_term_count} manobra(s)")

        # Check expiratory time if available
        maneuvers_with_short_time = [
            m for m in maneuvers if m.expiratory_time and m.expiratory_time < 6.0
        ]
        if maneuvers_with_short_time:
            issues.append(
                f"{len(maneuvers_with_short_time)} manobra(s) com duração < 6 segundos"
            )

        return issues

    @staticmethod
    def create_default_assessment(
        fvc: float, fev1: float, quality_grade: QualityGrade = QualityGrade.A
    ) -> QualityAssessmentResult:
        """
        Create a default quality assessment when maneuver data is not available.

        Used when only final spirometry values are provided without individual maneuvers.

        Args:
            fvc: Best FVC value
            fev1: Best FEV1 value
            quality_grade: Assumed quality grade (defaults to A)

        Returns:
            QualityAssessmentResult with assumed quality

        Note:
            This is a fallback for systems that don't provide maneuver-level data.
            Real quality assessment requires individual maneuver data.
        """
        quality_notes = {
            QualityGrade.A: "Exame realizado conforme critérios de aceitabilidade e reprodutibilidade da ATS/ERS.",
            QualityGrade.B: "Exame de boa qualidade. Manobras aceitáveis com variabilidade dentro dos limites.",
            QualityGrade.C: "Exame de qualidade aceitável. Variabilidade ou número de manobras no limite.",
            QualityGrade.D: "Exame de qualidade marginal. Interpretação deve ser feita com cautela.",
            QualityGrade.F: "Qualidade técnica inadequada. Recomenda-se repetição do exame.",
        }

        return QualityAssessmentResult(
            quality_grade=quality_grade,
            acceptable_maneuvers_count=3,  # Assumed
            total_maneuvers_count=3,  # Assumed
            fvc_variability_ml=0.0,  # Unknown
            fev1_variability_ml=0.0,  # Unknown
            quality_notes=quality_notes[quality_grade],
            quality_issues=[],
        )
