"""
Spirometry classifiers for pattern, severity, and bronchodilator response.

Implements classification according to:
- SBPT 2024 guidelines for spirometry interpretation
- Feedback from Dra. Milena (Pneumologist)
- LLN (Lower Limit of Normal) approach, NOT fixed percentages

NOTE: "MIXED" pattern is NOT used per pneumologist guidance.
"""

from src.schemas.enums import BronchodilatorResponse, QualityGrade, Severity, VentilatoryPattern


class PatternClassifier:
    """
    Classifies ventilatory patterns using LLN-based criteria.

    Updated classification based on SBPT 2024 and feedback from Dra. Milena.
    NOTE: "MIXED" pattern is NOT used - replaced by more specific patterns.

    Patterns:
    - NORMAL: All values >= LLN (Regra 9)
    - OBSTRUCTIVE_MILD_REDUCED_FLOWS: ratio < LLN, FEV1 >= LLN, FEF25-75 < LLN (Regra 2)
    - OBSTRUCTIVE: ratio < LLN, FEV1 < LLN, FVC >= LLN (Regra 3)
    - OBSTRUCTIVE_WITH_REDUCED_FVC: ratio < LLN, FEV1 < LLN, FVC < LLN, diff < 25% (Regra 4)
    - OBSTRUCTIVE_WITH_AIR_TRAPPING: ratio < LLN, FEV1 < LLN, FVC < LLN, diff >= 25% (Regra 5)
    - NONSPECIFIC: ratio >= LLN, FEV1 < LLN, FVC < LLN, no fibrosis (Regra 6)
    - PROBABLE_RESTRICTIVE: ratio >= LLN, FVC < LLN, with fibrosis suspicion (Regra 7/8)
    - INADEQUATE_QUALITY: Quality grade F (Regra 1)

    Reference:
    - SBPT 2024 - Novas recomendações de espirometria
    - Feedback Dra. Milena (Pneumologista) - 18/01/2026
    """

    @staticmethod
    def classify(
        fvc_observed: float,
        fvc_lln: float,
        fev1_fvc_observed: float,
        fev1_fvc_lln: float,
        fev1_observed: float | None = None,
        fev1_lln: float | None = None,
        fev1_pct: float | None = None,
        fvc_pct: float | None = None,
        fef25_75_observed: float | None = None,
        fef25_75_lln: float | None = None,
        quality_grade: QualityGrade | None = None,
        fibrosis_suspicion: bool = False,
    ) -> VentilatoryPattern:
        """
        Classify ventilatory pattern based on LLN criteria and clinical context.

        Args:
            fvc_observed: Observed FVC value (liters)
            fvc_lln: FVC Lower Limit of Normal (liters)
            fev1_fvc_observed: Observed FEV1/FVC ratio (percentage)
            fev1_fvc_lln: FEV1/FVC Lower Limit of Normal (percentage)
            fev1_observed: Observed FEV1 value (liters), optional
            fev1_lln: FEV1 Lower Limit of Normal (liters), optional
            fev1_pct: FEV1 as percentage of predicted, optional
            fvc_pct: FVC as percentage of predicted, optional
            fef25_75_observed: Observed FEF25-75% (L/s), optional
            fef25_75_lln: FEF25-75% Lower Limit of Normal (L/s), optional
            quality_grade: Technical quality grade, optional
            fibrosis_suspicion: Clinical suspicion of pulmonary fibrosis

        Returns:
            VentilatoryPattern enum
        """
        # REGRA 1: Curva inadequada (Qualidade F)
        if quality_grade == QualityGrade.F:
            return VentilatoryPattern.INADEQUATE_QUALITY

        # Calculate flags
        ratio_below_lln = fev1_fvc_observed < fev1_fvc_lln
        fvc_below_lln = fvc_observed < fvc_lln
        fev1_below_lln = (fev1_observed < fev1_lln) if (fev1_observed and fev1_lln) else False
        fef_below_lln = (fef25_75_observed < fef25_75_lln) if (fef25_75_observed and fef25_75_lln) else False

        # PADRÕES OBSTRUTIVOS (ratio < LLN)
        if ratio_below_lln:
            if not fev1_below_lln:
                # VEF1 >= LLN
                if fef_below_lln:
                    # REGRA 2: Obstrutivo leve com fluxos médios reduzidos
                    return VentilatoryPattern.OBSTRUCTIVE_MILD_REDUCED_FLOWS
                else:
                    # REGRA 3: Obstrutivo (leve, pois VEF1 >= LLN)
                    return VentilatoryPattern.OBSTRUCTIVE
            else:
                # VEF1 < LLN
                if not fvc_below_lln:
                    # REGRA 3: Obstrutivo puro
                    return VentilatoryPattern.OBSTRUCTIVE
                else:
                    # CVF < LLN também - verificar aprisionamento aéreo
                    if fvc_pct is not None and fev1_pct is not None:
                        air_trapping_diff = fvc_pct - fev1_pct
                        if air_trapping_diff >= 25:
                            # REGRA 5: Com aprisionamento aéreo
                            return VentilatoryPattern.OBSTRUCTIVE_WITH_AIR_TRAPPING
                        else:
                            # REGRA 4: Sem aprisionamento (sugerir pletismografia)
                            return VentilatoryPattern.OBSTRUCTIVE_WITH_REDUCED_FVC
                    else:
                        # Fallback se não tiver % predicted
                        return VentilatoryPattern.OBSTRUCTIVE_WITH_REDUCED_FVC

        # PADRÕES NÃO-OBSTRUTIVOS (ratio >= LLN)
        else:
            if fvc_below_lln:
                # CVF < LLN, ratio normal
                if fibrosis_suspicion:
                    # REGRAS 7/8: Provável restritivo
                    return VentilatoryPattern.PROBABLE_RESTRICTIVE
                else:
                    # REGRA 6: Inespecífico
                    return VentilatoryPattern.NONSPECIFIC
            else:
                # REGRA 9: Normal
                return VentilatoryPattern.NORMAL

    @staticmethod
    def get_interpretation(
        pattern: VentilatoryPattern,
        severity: Severity | None = None,
        fvc_pct: float | None = None,
        fef25_75_observed: float | None = None,
        fvc_observed: float | None = None,
    ) -> str:
        """
        Get clinical interpretation text for a ventilatory pattern.

        Args:
            pattern: VentilatoryPattern enum value
            severity: Severity grade (for obstructive patterns)
            fvc_pct: FVC % predicted (for restrictive checks)
            fef25_75_observed: FEF25-75% observed value
            fvc_observed: FVC observed value

        Returns:
            Portuguese text describing the pattern (as specified by Dra. Milena)
        """
        severity_text = {
            Severity.MILD: "leve",
            Severity.MODERATE: "moderado",
            Severity.SEVERE: "acentuado",
        }
        sev_str = severity_text.get(severity, "leve") if severity else "leve"

        interpretations = {
            VentilatoryPattern.INADEQUATE_QUALITY: (
                "Descrição do exame: paciente apresentou dificuldade para realização "
                "do pico de esforço e na manobra expiratória forçada, conforme "
                "representação gráfica em anexo.\n\n"
                "Resultado: Não é possível interpretar este exame devido a dificuldades "
                "na realização das manobras de capacidade vital forçada, que não "
                "preencheram os critérios de reprodutibilidade ou aceitabilidade."
            ),

            VentilatoryPattern.NORMAL: (
                "Valores espirométricos dentro da faixa de referência."
            ),

            VentilatoryPattern.OBSTRUCTIVE_MILD_REDUCED_FLOWS: (
                "Distúrbio ventilatório obstrutivo leve com redução dos fluxos médios/terminais."
            ),

            VentilatoryPattern.OBSTRUCTIVE: (
                f"Distúrbio ventilatório obstrutivo de grau {sev_str}."
            ),

            VentilatoryPattern.OBSTRUCTIVE_WITH_REDUCED_FVC: (
                f"Distúrbio ventilatório obstrutivo de grau {sev_str}. "
                "Redução associada da capacidade vital forçada (CVF). "
                "Sugerimos pletismografia com medidas de volumes e resistência "
                "específica de vias aéreas para melhor definição funcional."
            ),

            VentilatoryPattern.OBSTRUCTIVE_WITH_AIR_TRAPPING: (
                f"Distúrbio ventilatório obstrutivo de grau {sev_str}. "
                "Redução associada da capacidade vital forçada (CVF) por "
                "provável aprisionamento aéreo."
            ),

            VentilatoryPattern.NONSPECIFIC: (
                "Distúrbio ventilatório inespecífico, definido pela redução "
                "proporcional da CVF e do VEF1."
            ),

            VentilatoryPattern.PROBABLE_RESTRICTIVE: (
                "Provável distúrbio ventilatório restritivo, sugerido pela "
                "história clínica, redução da capacidade vital forçada (CVF)."
            ),

            # Legacy patterns (should not be used)
            VentilatoryPattern.RESTRICTIVE: (
                "Distúrbio ventilatório inespecífico, definido pela redução "
                "proporcional da CVF e do VEF1."
            ),
            VentilatoryPattern.MIXED: (
                f"Distúrbio ventilatório obstrutivo de grau {sev_str}. "
                "Redução associada da capacidade vital forçada (CVF). "
                "Sugerimos pletismografia com medidas de volumes e resistência "
                "específica de vias aéreas para melhor definição funcional."
            ),
        }

        base_text = interpretations.get(pattern, "Padrão não classificável.")

        # Special handling for PROBABLE_RESTRICTIVE with additional context
        if pattern == VentilatoryPattern.PROBABLE_RESTRICTIVE:
            # Check if high flows suggest elastic recoil
            if fef25_75_observed and fvc_observed and fvc_observed > 0:
                fef_fvc_ratio = fef25_75_observed / fvc_observed
                if fef_fvc_ratio > 1:
                    base_text = (
                        "Provável distúrbio ventilatório restritivo, sugerido pela "
                        "história clínica, redução da capacidade vital forçada (CVF) "
                        "associada ao aumento dos fluxos intermediários "
                        "(aumento de recolhimento elástico)."
                    )
            # Check if CVF < 50%
            if fvc_pct and fvc_pct < 50:
                base_text = (
                    "Provável distúrbio ventilatório restritivo, sugerido pela "
                    "história clínica, redução da capacidade vital forçada (CVF) "
                    "abaixo de 50%, sem evidências de limitação ao fluxo aéreo."
                )

        return base_text

    @staticmethod
    def is_obstructive_pattern(pattern: VentilatoryPattern) -> bool:
        """Check if pattern is an obstructive variant."""
        return pattern in (
            VentilatoryPattern.OBSTRUCTIVE,
            VentilatoryPattern.OBSTRUCTIVE_MILD_REDUCED_FLOWS,
            VentilatoryPattern.OBSTRUCTIVE_WITH_REDUCED_FVC,
            VentilatoryPattern.OBSTRUCTIVE_WITH_AIR_TRAPPING,
        )


class SeverityClassifier:
    """
    Classifies severity of ventilatory disorders based on SBPT 2024 guidelines.

    For Obstructive (DVO) - based on FEV1 % predicted PRE-BD:
    - MILD (Leve): FEV1 ≥ 60% predicted
    - MODERATE (Moderado): FEV1 41-59% predicted
    - SEVERE (Acentuado): FEV1 ≤ 40% predicted

    For Restrictive (DVR) - based on CVF % predicted:
    - MILD (Leve): CVF > 65% predicted
    - MODERATE (Moderado): CVF 51-65% predicted
    - SEVERE (Acentuado): CVF ≤ 50% predicted

    Reference:
    Albuquerque ALP et al. Novas recomendações de espirometria da SBPT 2024.
    J Bras Pneumol. 2024;50(6):e20240169 - Quadro 7
    """

    @staticmethod
    def classify_obstructive(fev1_percent_predicted: float) -> Severity:
        """
        Classify DVO severity based on FEV1 % predicted (SBPT 2024).

        Args:
            fev1_percent_predicted: FEV1 as percentage of predicted value

        Returns:
            Severity enum (MILD, MODERATE, SEVERE)

        Examples:
            >>> SeverityClassifier.classify_obstructive(75.0)
            Severity.MILD

            >>> SeverityClassifier.classify_obstructive(50.0)
            Severity.MODERATE

            >>> SeverityClassifier.classify_obstructive(35.0)
            Severity.SEVERE
        """
        if fev1_percent_predicted >= 60:
            return Severity.MILD
        elif fev1_percent_predicted >= 41:
            return Severity.MODERATE
        else:  # ≤ 40%
            return Severity.SEVERE

    @staticmethod
    def classify_restrictive(cvf_percent_predicted: float) -> Severity:
        """
        Classify DVR severity based on CVF % predicted (SBPT 2024).

        Args:
            cvf_percent_predicted: CVF as percentage of predicted value

        Returns:
            Severity enum (MILD, MODERATE, SEVERE)

        Examples:
            >>> SeverityClassifier.classify_restrictive(70.0)
            Severity.MILD

            >>> SeverityClassifier.classify_restrictive(55.0)
            Severity.MODERATE

            >>> SeverityClassifier.classify_restrictive(45.0)
            Severity.SEVERE
        """
        if cvf_percent_predicted > 65:
            return Severity.MILD
        elif cvf_percent_predicted >= 51:
            return Severity.MODERATE
        else:  # ≤ 50%
            return Severity.SEVERE

    @staticmethod
    def classify(fev1_percent_predicted: float) -> Severity:
        """
        Classify severity based on FEV1 % predicted (for backward compatibility).
        Uses DVO classification criteria from SBPT 2024.

        Args:
            fev1_percent_predicted: FEV1 as percentage of predicted value

        Returns:
            Severity enum (MILD, MODERATE, SEVERE)
        """
        return SeverityClassifier.classify_obstructive(fev1_percent_predicted)

    @staticmethod
    def get_interpretation(severity: Severity, pattern: VentilatoryPattern = None) -> str:
        """
        Get clinical interpretation text for severity grade.

        Args:
            severity: Severity enum value
            pattern: VentilatoryPattern to customize interpretation

        Returns:
            Portuguese text describing the severity
        """
        severity_text = {
            Severity.MILD: "leve",
            Severity.MODERATE: "moderado",
            Severity.SEVERE: "acentuado",
        }
        sev_str = severity_text.get(severity, "leve")

        # For obstructive patterns
        if PatternClassifier.is_obstructive_pattern(pattern) or pattern in (VentilatoryPattern.MIXED, None):
            return f"Distúrbio ventilatório obstrutivo de grau {sev_str}."
        else:
            # For other patterns, severity is not typically graded
            return ""

    @staticmethod
    def should_grade_severity(pattern: VentilatoryPattern) -> bool:
        """
        Determine if severity grading should be applied for the given pattern.

        Severity grading is applicable for obstructive patterns only.
        Non-obstructive patterns (NORMAL, NONSPECIFIC, PROBABLE_RESTRICTIVE, INADEQUATE_QUALITY)
        do not use severity grading.

        Args:
            pattern: VentilatoryPattern enum value

        Returns:
            True if severity grading should be applied, False otherwise
        """
        return PatternClassifier.is_obstructive_pattern(pattern) or pattern == VentilatoryPattern.MIXED

    @staticmethod
    def has_air_trapping(cvf_percent: float, vef1_percent: float) -> bool:
        """
        Check for air trapping based on SBPT 2024 criteria.

        CVF% − VEF1% ≥ 25 suggests DVO with air trapping (increased RV).

        Args:
            cvf_percent: CVF as percentage of predicted
            vef1_percent: VEF1 as percentage of predicted

        Returns:
            True if air trapping is suggested, False otherwise
        """
        return (cvf_percent - vef1_percent) >= 25


class BronchodilatorEvaluator:
    """
    Evaluates bronchodilator (BD) response according to SBPT 2024 criteria.

    A positive response is based on variation as % of predicted value:
    - For abnormal exams: increase ≥ 7% of predicted
    - For normal exams: increase ≥ 10% of predicted

    Formula: variation_percent_predicted = (post - pre) × 100 / predicted

    Reference:
    Albuquerque ALP et al. Novas recomendações de espirometria da SBPT 2024.
    J Bras Pneumol. 2024;50(6):e20240169
    """

    # SBPT 2024 criteria for positive bronchodilator response (% of predicted)
    THRESHOLD_ABNORMAL_EXAM = 7.0  # ≥ 7% for abnormal exams
    THRESHOLD_NORMAL_EXAM = 10.0   # ≥ 10% for normal exams

    @staticmethod
    def evaluate(
        fev1_pre_bd: float,
        fev1_post_bd: float | None = None,
        fev1_predicted: float | None = None,
        exam_is_normal: bool = False,
    ) -> tuple[BronchodilatorResponse, float | None, float | None]:
        """
        Evaluate bronchodilator response using SBPT 2024 criteria.

        Args:
            fev1_pre_bd: FEV1 before bronchodilator (liters)
            fev1_post_bd: FEV1 after bronchodilator (liters), None if not performed
            fev1_predicted: FEV1 predicted value (liters), required for SBPT 2024 criteria
            exam_is_normal: Whether the baseline exam is classified as normal

        Returns:
            Tuple of:
            - BronchodilatorResponse enum (POSITIVE, NEGATIVE, NOT_PERFORMED)
            - Absolute change in mL (None if not performed)
            - Variation as % of predicted (None if not performed or no predicted)

        Examples:
            >>> # Positive response in abnormal exam: ≥7% of predicted
            >>> BronchodilatorEvaluator.evaluate(fev1_pre_bd=2.0, fev1_post_bd=2.3,
            ...                                   fev1_predicted=3.0, exam_is_normal=False)
            (BronchodilatorResponse.POSITIVE, 300.0, 10.0)

            >>> # Negative response in normal exam: <10% of predicted
            >>> BronchodilatorEvaluator.evaluate(fev1_pre_bd=3.5, fev1_post_bd=3.7,
            ...                                   fev1_predicted=4.0, exam_is_normal=True)
            (BronchodilatorResponse.NEGATIVE, 200.0, 5.0)

            >>> # Not performed
            >>> BronchodilatorEvaluator.evaluate(fev1_pre_bd=2.0, fev1_post_bd=None)
            (BronchodilatorResponse.NOT_PERFORMED, None, None)
        """
        # Check if post-BD measurement is available
        if fev1_post_bd is None:
            return (BronchodilatorResponse.NOT_PERFORMED, None, None)

        # Calculate absolute change in mL
        absolute_change_ml = (fev1_post_bd - fev1_pre_bd) * 1000.0

        # Calculate variation as % of predicted (SBPT 2024 criteria)
        if fev1_predicted is not None and fev1_predicted > 0:
            variation_percent_predicted = ((fev1_post_bd - fev1_pre_bd) / fev1_predicted) * 100.0

            # Apply SBPT 2024 criteria based on exam classification
            threshold = (
                BronchodilatorEvaluator.THRESHOLD_NORMAL_EXAM
                if exam_is_normal
                else BronchodilatorEvaluator.THRESHOLD_ABNORMAL_EXAM
            )

            is_positive = variation_percent_predicted >= threshold
        else:
            # Fallback: use relative change from baseline if no predicted available
            variation_percent_predicted = ((fev1_post_bd - fev1_pre_bd) / fev1_pre_bd) * 100.0
            # Use old 12% criteria as fallback
            is_positive = variation_percent_predicted >= 12.0

        classification = (
            BronchodilatorResponse.POSITIVE if is_positive else BronchodilatorResponse.NEGATIVE
        )

        return (classification, absolute_change_ml, variation_percent_predicted)

    @staticmethod
    def get_interpretation(
        classification: BronchodilatorResponse,
        absolute_change_ml: float | None,
        variation_percent_predicted: float | None,
        exam_is_normal: bool = False,
    ) -> str:
        """
        Get clinical interpretation text for bronchodilator response.

        Args:
            classification: BronchodilatorResponse enum value
            absolute_change_ml: Absolute change in FEV1 (mL)
            variation_percent_predicted: Variation as % of predicted value
            exam_is_normal: Whether baseline exam was normal

        Returns:
            Portuguese text describing the response
        """
        if classification == BronchodilatorResponse.NOT_PERFORMED:
            return "Prova broncodilatadora não realizada."

        threshold = (
            BronchodilatorEvaluator.THRESHOLD_NORMAL_EXAM
            if exam_is_normal
            else BronchodilatorEvaluator.THRESHOLD_ABNORMAL_EXAM
        )

        if classification == BronchodilatorResponse.POSITIVE:
            return (
                f"Resposta ao broncodilatador POSITIVA. "
                f"Aumento de {absolute_change_ml:.0f} mL ({variation_percent_predicted:.1f}% do predito) "
                f"no VEF1 após broncodilatador, indicando reversibilidade significativa "
                f"(critério SBPT 2024: ≥{threshold:.0f}% do predito)."
            )

        else:  # NEGATIVE
            change_text = ""
            if absolute_change_ml is not None and variation_percent_predicted is not None:
                if absolute_change_ml > 0:
                    change_text = (
                        f" Aumento de {absolute_change_ml:.0f} mL "
                        f"({variation_percent_predicted:.1f}% do predito) no VEF1."
                    )
                else:
                    change_text = (
                        f" Redução de {abs(absolute_change_ml):.0f} mL "
                        f"({abs(variation_percent_predicted):.1f}% do predito) no VEF1."
                    )

            return (
                f"Resposta ao broncodilatador NEGATIVA.{change_text} "
                f"Não foram observadas alterações significativas "
                f"(critério SBPT 2024: ≥{threshold:.0f}% do predito)."
            )
