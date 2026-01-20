"""
Spirometry report generator integrating GLI-2012 calculations and classifications.

This module combines all analysis components (reference values, pattern classification,
severity grading, bronchodilator response) to generate complete medical reports in
Brazilian Portuguese.
"""

from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from src.calculators.gli_2012 import GLI2012Calculator
from src.classifiers.spirometry import (
    BronchodilatorEvaluator,
    PatternClassifier,
    SeverityClassifier,
)
from src.schemas.analysis import (
    BDResponseData,
    Percentages,
    ReferenceValues,
    SpirometryAnalysis,
    ZScores,
)
from src.schemas.enums import QualityGrade, Sex, VentilatoryPattern
from src.schemas.input import SpirometryInput
from src.schemas.report import SpirometryReport


class SpirometryReportGenerator:
    """
    Generates complete spirometry reports in Brazilian Portuguese.

    Integrates:
    - GLI-2012 reference value calculations
    - LLN-based pattern classification
    - ATS/ERS severity grading
    - Bronchodilator response evaluation
    - Jinja2 template rendering

    The generator produces formatted text reports following Brazilian medical
    standards and includes appropriate disclaimers for AI-generated content.
    """

    def __init__(self, template_dir: str | None = None) -> None:
        """
        Initialize the report generator.

        Args:
            template_dir: Directory containing Jinja2 templates.
                         If None, uses default templates in src/templates/
        """
        if template_dir is None:
            # Default to src/templates directory
            template_dir = str(Path(__file__).parent.parent / "templates")

        self.env = Environment(loader=FileSystemLoader(template_dir))
        self.template = self.env.get_template("spirometry_report.txt")
        self.calculator = GLI2012Calculator()

    def generate_report(
        self,
        spirometry_input: SpirometryInput,
        quality_grade: QualityGrade = QualityGrade.A,
        quality_notes: str = "Exame realizado conforme critérios de aceitabilidade e reprodutibilidade da ATS/ERS.",
    ) -> SpirometryReport:
        """
        Generate a complete spirometry report.

        Args:
            spirometry_input: Input data with patient demographics and spirometry values
            quality_grade: Technical quality grade (A-F)
            quality_notes: Notes about technical quality

        Returns:
            SpirometryReport with formatted text and structured analysis

        Example:
            >>> from src.schemas.input import SpirometryInput, PatientData, SpirometryValues
            >>> from src.schemas.enums import Sex
            >>>
            >>> input_data = SpirometryInput(
            ...     patient=PatientData(
            ...         name="João Silva",
            ...         age=45,
            ...         sex=Sex.MALE,
            ...         height_cm=175.0,
            ...         weight_kg=78.5
            ...     ),
            ...     values=SpirometryValues(
            ...         fvc=3.85,
            ...         fev1=2.95,
            ...         fev1_fvc_ratio=76.6
            ...     )
            ... )
            >>> generator = SpirometryReportGenerator()
            >>> report = generator.generate_report(input_data)
            >>> print(report.report_text)
        """
        # Step 1: Calculate reference values using GLI-2012
        patient = spirometry_input.patient
        values = spirometry_input.values

        # Calculate FEV1/FVC ratio if not provided
        fev1_fvc_ratio = values.fev1_fvc_ratio
        if fev1_fvc_ratio is None and values.fvc and values.fev1:
            fev1_fvc_ratio = (values.fev1 / values.fvc) * 100.0

        gli_results = self.calculator.calculate_all_parameters(
            height_cm=patient.height_cm,
            age=patient.age,
            sex=patient.sex,
            fvc_observed=values.fvc,
            fev1_observed=values.fev1,
            fev1_fvc_observed=fev1_fvc_ratio,
            fef25_75_observed=values.fef25_75,
        )

        # Step 2: Build reference values schema
        ref_values = ReferenceValues(
            fvc_pred=gli_results["fvc"]["predicted"],
            fev1_pred=gli_results["fev1"]["predicted"],
            fev1_fvc_pred=gli_results["fev1_fvc"]["predicted"],
            fef25_75_pred=gli_results["fef25_75"]["predicted"] if values.fef25_75 else None,
            fvc_lln=gli_results["fvc"]["lln"],
            fev1_lln=gli_results["fev1"]["lln"],
            fev1_fvc_lln=gli_results["fev1_fvc"]["lln"],
            fef25_75_lln=gli_results["fef25_75"]["lln"] if values.fef25_75 else None,
        )

        # Step 3: Build percentages schema
        percentages = Percentages(
            fvc_pct=gli_results["fvc"].get("percent_predicted"),
            fev1_pct=gli_results["fev1"].get("percent_predicted"),
            fev1_fvc_pct=gli_results["fev1_fvc"].get("percent_predicted"),
            fef25_75_pct=gli_results["fef25_75"].get("percent_predicted") if values.fef25_75 else None,
        )

        # Step 4: Build z-scores schema
        z_scores = ZScores(
            fvc_z=gli_results["fvc"].get("z_score"),
            fev1_z=gli_results["fev1"].get("z_score"),
            fev1_fvc_z=gli_results["fev1_fvc"].get("z_score"),
            fef25_75_z=gli_results["fef25_75"].get("z_score") if values.fef25_75 else None,
        )

        # Step 5: Classify ventilatory pattern (using new classification per Dra. Milena)
        # Get fibrosis suspicion from clinical context if available
        fibrosis_suspicion = False
        if spirometry_input.clinical_context:
            fibrosis_suspicion = spirometry_input.clinical_context.fibrosis_suspicion

        pattern = PatternClassifier.classify(
            fvc_observed=values.fvc,
            fvc_lln=ref_values.fvc_lln,
            fev1_fvc_observed=fev1_fvc_ratio,
            fev1_fvc_lln=ref_values.fev1_fvc_lln,
            fev1_observed=values.fev1,
            fev1_lln=ref_values.fev1_lln,
            fev1_pct=percentages.fev1_pct,
            fvc_pct=percentages.fvc_pct,
            fef25_75_observed=values.fef25_75,
            fef25_75_lln=ref_values.fef25_75_lln,
            quality_grade=quality_grade,
            fibrosis_suspicion=fibrosis_suspicion,
        )

        # Step 6: Determine severity (if applicable) - SBPT 2024 criteria
        severity = None
        severity_interpretation = None
        exam_is_normal = (pattern == VentilatoryPattern.NORMAL)

        if SeverityClassifier.should_grade_severity(pattern):
            # For obstructive patterns, use FEV1 % predicted
            severity = SeverityClassifier.classify_obstructive(percentages.fev1_pct)
            severity_interpretation = SeverityClassifier.get_interpretation(severity, pattern)

        # Get pattern interpretation with severity and context (per Dra. Milena's texts)
        pattern_interpretation = PatternClassifier.get_interpretation(
            pattern=pattern,
            severity=severity,
            fvc_pct=percentages.fvc_pct,
            fef25_75_observed=values.fef25_75,
            fvc_observed=values.fvc,
        )

        # Step 7: Evaluate bronchodilator response (SBPT 2024 criteria)
        bd_response = None
        bd_interpretation = None

        if values.fev1_post_bd is not None:
            # Use SBPT 2024 criteria: variation as % of predicted
            bd_class, abs_change, pct_predicted_change = BronchodilatorEvaluator.evaluate(
                fev1_pre_bd=values.fev1,
                fev1_post_bd=values.fev1_post_bd,
                fev1_predicted=ref_values.fev1_pred,
                exam_is_normal=exam_is_normal,
            )

            bd_response = BDResponseData(
                classification=bd_class,
                fev1_change_ml=abs_change,
                fev1_change_pct=pct_predicted_change,  # Now stores % of predicted
                fvc_change_ml=None,  # Can be calculated if fvc_post_bd available
                fvc_change_pct=None,
            )

            bd_interpretation = BronchodilatorEvaluator.get_interpretation(
                bd_class, abs_change, pct_predicted_change, exam_is_normal
            )

        # Step 8: Generate conclusion
        conclusion = self._generate_conclusion(pattern, severity, bd_response)

        # Step 9: Generate observations
        observations = self._generate_observations(pattern, severity, bd_response, z_scores)

        # Step 10: Build analysis schema
        analysis = SpirometryAnalysis(
            pattern=pattern,
            severity=severity,
            reference_values=ref_values,
            percentages=percentages,
            z_scores=z_scores,
            quality_grade=quality_grade,
            quality_notes=quality_notes,
            bd_response=bd_response,
        )

        # Step 11: Render template
        report_text = self.template.render(
            patient=patient,
            values=values,
            fev1_fvc_ratio=fev1_fvc_ratio,
            ref_values=ref_values,
            percentages=percentages,
            z_scores=z_scores,
            pattern_interpretation=pattern_interpretation,
            severity_interpretation=severity_interpretation,
            bd_response=bd_response,
            bd_interpretation=bd_interpretation,
            quality_grade=quality_grade.value,
            quality_notes=quality_notes,
            conclusion=conclusion,
            observations=observations,
            exam_date=spirometry_input.exam_date.strftime("%d/%m/%Y") if spirometry_input.exam_date else "Não informada",
            equipment=spirometry_input.equipment or "Não informado",
            generated_at=datetime.utcnow().strftime("%d/%m/%Y %H:%M UTC"),
            version="0.1.0",
        )

        # Step 12: Create and return SpirometryReport
        return SpirometryReport(
            report_text=report_text,
            input_data=spirometry_input,
            analysis=analysis,
            version="0.1.0",
            guidelines_used=["ATS/ERS 2022", "SBPT", "GLI-2012"],
        )

    def _generate_conclusion(
        self,
        pattern: VentilatoryPattern,
        severity,
        bd_response: BDResponseData | None,
    ) -> str:
        """Generate clinical conclusion based on findings (per Dra. Milena's criteria)."""
        conclusion_parts = []
        severity_text_map = {
            "MILD": "leve",
            "MODERATE": "moderado",
            "SEVERE": "acentuado",
        }
        severity_str = severity_text_map.get(severity.value, "leve") if severity else "leve"

        # Pattern-specific conclusions
        if pattern == VentilatoryPattern.NORMAL:
            conclusion_parts.append("Espirometria dentro dos limites da normalidade.")

        elif pattern == VentilatoryPattern.INADEQUATE_QUALITY:
            conclusion_parts.append("Não é possível interpretar este exame devido a dificuldades técnicas.")

        elif pattern == VentilatoryPattern.OBSTRUCTIVE_MILD_REDUCED_FLOWS:
            conclusion_parts.append("Distúrbio ventilatório obstrutivo leve com redução dos fluxos médios/terminais.")

        elif pattern == VentilatoryPattern.OBSTRUCTIVE:
            conclusion_parts.append(f"Distúrbio ventilatório obstrutivo de grau {severity_str}.")

        elif pattern == VentilatoryPattern.OBSTRUCTIVE_WITH_REDUCED_FVC:
            conclusion_parts.append(f"Distúrbio ventilatório obstrutivo de grau {severity_str} com redução da CVF.")

        elif pattern == VentilatoryPattern.OBSTRUCTIVE_WITH_AIR_TRAPPING:
            conclusion_parts.append(f"Distúrbio ventilatório obstrutivo de grau {severity_str} com aprisionamento aéreo.")

        elif pattern == VentilatoryPattern.NONSPECIFIC:
            conclusion_parts.append("Distúrbio ventilatório inespecífico.")

        elif pattern == VentilatoryPattern.PROBABLE_RESTRICTIVE:
            conclusion_parts.append("Provável distúrbio ventilatório restritivo.")

        else:
            # Legacy patterns (should not occur)
            conclusion_parts.append(f"Distúrbio ventilatório {pattern.value.lower()}.")

        # BD response
        if bd_response and pattern != VentilatoryPattern.INADEQUATE_QUALITY:
            if bd_response.classification.value == "POSITIVE":
                conclusion_parts.append("Resposta significativa ao broncodilatador.")
            elif bd_response.classification.value == "NEGATIVE":
                conclusion_parts.append("Sem resposta significativa ao broncodilatador.")

        return " ".join(conclusion_parts)

    def _generate_observations(
        self,
        pattern: VentilatoryPattern,
        severity,
        bd_response: BDResponseData | None,
        z_scores: ZScores,
    ) -> str:
        """Generate clinical observations and recommendations (per Dra. Milena's criteria)."""
        observations = []

        # Pattern-specific observations
        if pattern == VentilatoryPattern.INADEQUATE_QUALITY:
            # For inadequate quality, no additional observations needed
            return ""

        elif pattern == VentilatoryPattern.NORMAL:
            observations.append(
                "Recomenda-se correlação com quadro clínico conforme indicação médica."
            )

        elif PatternClassifier.is_obstructive_pattern(pattern):
            observations.append(
                "Sugere-se correlação clínica para diagnóstico diferencial entre "
                "asma, DPOC, bronquiectasias ou outras causas de obstrução ao fluxo aéreo."
            )
            if bd_response and bd_response.classification.value == "POSITIVE":
                observations.append(
                    "A reversibilidade significativa ao broncodilatador favorece "
                    "componente asmático, porém não exclui DPOC."
                )

        elif pattern == VentilatoryPattern.NONSPECIFIC:
            observations.append(
                "Recomenda-se pletismografia para definição de volumes pulmonares "
                "e diferenciação entre padrão restritivo e outras condições."
            )

        elif pattern == VentilatoryPattern.PROBABLE_RESTRICTIVE:
            observations.append(
                "Recomenda-se complementação com pletismografia para confirmação "
                "(medida de CPT) e DLCO para avaliação da difusão."
            )

        # Severity observations (SBPT 2024: SEVERE is "acentuado")
        if severity and severity.value == "SEVERE":
            observations.append(
                "Distúrbio de grau acentuado. Recomenda-se acompanhamento pneumológico "
                "especializado e otimização terapêutica."
            )

        # Z-score observations
        if z_scores.fef25_75_z and z_scores.fef25_75_z < -2.0 and pattern == VentilatoryPattern.NORMAL:
            observations.append(
                "Redução desproporcional do FEF25-75% pode indicar acometimento "
                "de pequenas vias aéreas."
            )

        # Default observation if no specific ones
        if not observations:
            observations.append(
                "Recomenda-se correlação com quadro clínico, exames de imagem e "
                "outras provas funcionais conforme indicação médica."
            )

        return " ".join(observations)
