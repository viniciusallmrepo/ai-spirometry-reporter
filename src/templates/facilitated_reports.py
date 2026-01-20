"""
Facilitated Report Templates based on Dra. Milena's 627 lauded spirometries.

Structure of facilitated reports:
1. Descrição do exame (Technical description)
2. Resultado (Classification result)
3. Comentário (Clinical context and diagnostic suggestions)

This module generates Portuguese interpretation texts following the patterns
extracted from real clinical practice.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class QualityDescription(Enum):
    """Technical quality of the exam."""
    SATISFACTORY = "exame realizado com condições técnicas satisfatórias, preenchendo os critérios de aceitabilidade e reprodutibilidade"
    PEAK_EFFORT_DIFFICULTY_PRE = "paciente apresentou dificuldade para realização do pico de esforço na manobra pré broncodilatador"
    PEAK_EFFORT_DIFFICULTY_PRE_POST = "paciente apresentou dificuldade para realização do pico de esforço na manobra pré e pós broncodilatador"
    EXPIRATORY_DIFFICULTY = "paciente apresentou dificuldade para realização do pico de esforço e na manobra expiratória forçada"
    EXPIRATORY_DIFFICULTY_PRE_POST = "paciente apresentou dificuldade para realização da manobra expiratória forçada pré e pós broncodilatador"


@dataclass
class FacilitatedReportContext:
    """Context for generating facilitated reports."""
    # Classification
    pattern: str
    severity: Optional[str] = None  # MILD, MODERATE, SEVERE
    bd_response: Optional[str] = None  # POSITIVE, NEGATIVE, NOT_PERFORMED

    # Technical quality
    quality_satisfactory: bool = True
    peak_effort_difficulty: bool = False
    expiratory_difficulty: bool = False

    # Clinical features
    has_fvc_reduction: bool = False
    has_air_trapping: bool = False
    has_normalization_post_bd: bool = False
    has_fixed_obstruction: bool = False

    # Values for clinical reasoning
    fev1_post_pct: Optional[float] = None
    fvc_post_pct: Optional[float] = None
    fev1_change_pct_predicted: Optional[float] = None

    # Clinical hypothesis
    hypothesis: Optional[str] = None  # Asma, DPOC, Rotina, Fibrose, etc.


class FacilitatedReportGenerator:
    """
    Generates facilitated spirometry reports based on Dra. Milena's templates.

    Structure learned from 627 lauded spirometries:
    - Descrição do exame: Technical description of exam quality
    - Resultado: Classification result with severity and BD response
    - Comentário: Clinical interpretation and diagnostic suggestions
    """

    SEVERITY_TEXT = {
        'MILD': 'leve',
        'MODERATE': 'moderado',
        'SEVERE': 'acentuado',
    }

    def generate(self, ctx: FacilitatedReportContext) -> str:
        """Generate complete facilitated report."""
        parts = []

        # 1. Descrição do exame
        parts.append(self._generate_description(ctx))

        # 2. Resultado
        parts.append(self._generate_result(ctx))

        # 3. Comentário (if applicable)
        comment = self._generate_comment(ctx)
        if comment:
            parts.append(comment)

        return ' '.join(parts)

    def _generate_description(self, ctx: FacilitatedReportContext) -> str:
        """Generate exam description section."""
        # Determine technical quality description
        if ctx.expiratory_difficulty:
            if ctx.bd_response == 'NOT_PERFORMED':
                quality = "paciente apresentou dificuldade para realização do pico de esforço e na manobra expiratória forçada"
            else:
                quality = "paciente apresentou dificuldade para realização da manobra expiratória forçada pré e pós broncodilatador"
        elif ctx.peak_effort_difficulty:
            if ctx.bd_response == 'NOT_PERFORMED':
                quality = "paciente apresentou dificuldade para realização do pico de esforço na manobra pré broncodilatador"
            else:
                quality = "paciente apresentou dificuldade para realização do pico de esforço na manobra pré e pós broncodilatador"
        else:
            quality = "exame realizado com condições técnicas satisfatórias, preenchendo os critérios de aceitabilidade e reprodutibilidade"

        desc = f"Descrição do exame: {quality}, conforme representação gráfica em anexo."

        # Add BD administration info
        if ctx.bd_response == 'NOT_PERFORMED':
            desc += " Não foi realizada a manobra pós broncodilatador devido a dificuldade técnica."
        else:
            desc += " Foram realizadas manobras antes e após a administração de broncodilatador (Salbutamol 400 mcg spray)."

        return desc

    def _generate_result(self, ctx: FacilitatedReportContext) -> str:
        """Generate result section based on pattern."""
        result = "Resultado: "

        if ctx.pattern == 'NORMAL':
            result += self._result_normal(ctx)
        elif ctx.pattern == 'INADEQUATE_QUALITY':
            result += self._result_inadequate(ctx)
        elif 'OBSTRUCTIVE' in ctx.pattern:
            result += self._result_obstructive(ctx)
        elif ctx.pattern == 'NONSPECIFIC':
            result += self._result_nonspecific(ctx)
        elif ctx.pattern == 'PROBABLE_RESTRICTIVE':
            result += self._result_probable_restrictive(ctx)
        else:
            result += "Padrão não classificado."

        return result

    def _result_normal(self, ctx: FacilitatedReportContext) -> str:
        """Generate result for NORMAL pattern."""
        text = "Valores espirométricos dentro da faixa de referência."

        # BD response
        if ctx.bd_response == 'POSITIVE':
            text += f" Elevação de VEF1 maior ou igual a 10% do valor predito, o que indica variação significativa, em decorrência de aumento do tônus brônquico."
        elif ctx.bd_response == 'NEGATIVE':
            text += " Ausência de variação significativa da CVF e do VEF1 após o uso de broncodilatador."

        return text

    def _result_obstructive(self, ctx: FacilitatedReportContext) -> str:
        """Generate result for OBSTRUCTIVE patterns."""
        severity = self.SEVERITY_TEXT.get(ctx.severity, 'leve')

        # Special case: mild with reduced flows
        if ctx.pattern == 'OBSTRUCTIVE_MILD_REDUCED_FLOWS':
            text = "Distúrbio ventilatório obstrutivo leve com redução dos fluxos médios."
        else:
            text = f"Distúrbio ventilatório obstrutivo {severity}."

        # CVF reduction (air trapping or reduced FVC)
        if ctx.has_air_trapping or ctx.pattern == 'OBSTRUCTIVE_WITH_AIR_TRAPPING':
            text += " Redução associada da capacidade vital forçada (CVF) por provável aprisionamento aéreo."
        elif ctx.has_fvc_reduction or ctx.pattern == 'OBSTRUCTIVE_WITH_REDUCED_FVC':
            text += " Redução associada da capacidade vital forçada (CVF) por provável aprisionamento aéreo ou distúrbio ventilatório restritivo associado."

        # BD response
        if ctx.bd_response == 'POSITIVE':
            if ctx.has_normalization_post_bd:
                text += " Após broncodilatador houve elevação significativa do VEF1 e da CVF com normalização funcional."
            else:
                text += " Após broncodilatador houve elevação significativa do VEF1 e da CVF sem normalização funcional."
        elif ctx.bd_response == 'NEGATIVE':
            text += " Ausência de variação significativa após o uso de broncodilatador."

        return text

    def _result_nonspecific(self, ctx: FacilitatedReportContext) -> str:
        """Generate result for NONSPECIFIC pattern."""
        text = "Distúrbio ventilatório inespecífico, definido pela redução proporcional da CVF e do VEF1."

        # BD response
        if ctx.bd_response == 'POSITIVE':
            if ctx.has_normalization_post_bd:
                text += " Após broncodilatador houve elevação significativa do VEF1 e da CVF com normalização funcional."
            else:
                text += " Após broncodilatador houve elevação significativa do VEF1 e da CVF sem normalização funcional."
        elif ctx.bd_response == 'NEGATIVE':
            text += " Ausência de variação significativa da CVF e do VEF1 após o uso de broncodilatador."

        return text

    def _result_probable_restrictive(self, ctx: FacilitatedReportContext) -> str:
        """Generate result for PROBABLE_RESTRICTIVE pattern."""
        text = "Provável distúrbio ventilatório restritivo, sugerido pela história clínica, redução da capacidade vital forçada (CVF)"

        # Add elastic recoil mention if applicable
        text += " associada ao aumento dos fluxos intermediários (aumento de recolhimento elástico)."

        # BD response
        if ctx.bd_response == 'NEGATIVE':
            text += " Ausência de variação significativa da CVF e do VEF1 após o uso de broncodilatador."
        elif ctx.bd_response == 'POSITIVE':
            text += " Após broncodilatador houve elevação significativa do VEF1 e da CVF."

        return text

    def _result_inadequate(self, ctx: FacilitatedReportContext) -> str:
        """Generate result for INADEQUATE_QUALITY pattern."""
        return ("Não é possível interpretar este exame devido a dificuldades na realização "
                "das manobras de capacidade vital forçada, que não preencheram os critérios "
                "de reprodutibilidade ou aceitabilidade, conforme representado graficamente no anexo.")

    def _generate_comment(self, ctx: FacilitatedReportContext) -> Optional[str]:
        """Generate clinical comment section."""
        comments = []

        # OBSTRUCTIVE patterns
        if 'OBSTRUCTIVE' in ctx.pattern:
            if ctx.bd_response == 'POSITIVE' and ctx.has_normalization_post_bd:
                # Reversible obstruction - suggests asthma
                comments.append(
                    "O achado de distúrbio ventilatório obstrutivo com resposta positiva ao "
                    "broncodilatador e normalização funcional sugere componente de hiperreatividade "
                    "brônquica, sendo compatível com o diagnóstico de asma."
                )
            elif ctx.bd_response == 'NEGATIVE' and ctx.has_fixed_obstruction:
                # Fixed obstruction - suggests COPD
                comments.append(
                    "O achado de distúrbio ventilatório obstrutivo com limitação fixa ao fluxo "
                    "aéreo, associado ao histórico clínico, é compatível com DPOC."
                )

        # NONSPECIFIC pattern
        elif ctx.pattern == 'NONSPECIFIC':
            comments.append(
                "O achado de distúrbio ventilatório inespecífico pode estar relacionado a "
                "diversas condições, incluindo: obesidade, fraqueza muscular, má colaboração "
                "técnica ou distúrbio restritivo. Sugerimos correlação clínica e, se necessário, "
                "pletismografia para melhor definição funcional."
            )

        # NORMAL with asthma hypothesis
        elif ctx.pattern == 'NORMAL' and ctx.hypothesis and 'asma' in ctx.hypothesis.lower():
            if ctx.bd_response == 'NEGATIVE':
                comments.append(
                    "O paciente com sintomas respiratórios persistentes e suspeita de asma pode "
                    "se beneficiar de teste de broncoprovocação para avaliação de hiperreatividade "
                    "brônquica, caso o quadro clínico permaneça sugestivo."
                )

        # INADEQUATE_QUALITY
        elif ctx.pattern == 'INADEQUATE_QUALITY':
            comments.append(
                "Recomenda-se que o paciente seja incentivado a realizar exercícios de sopro, "
                "como encher balões, e que o exame seja repetido em data posterior para "
                "obtenção de resultados adequados para interpretação."
            )

        if comments:
            return "Comentário: " + ' '.join(comments)
        return None


def generate_facilitated_report(
    pattern: str,
    severity: Optional[str] = None,
    bd_response: Optional[str] = None,
    fev1_post_pct: Optional[float] = None,
    fvc_post_pct: Optional[float] = None,
    fev1_change_pct_predicted: Optional[float] = None,
    fvc_pre_pct: Optional[float] = None,
    hypothesis: Optional[str] = None,
    quality_satisfactory: bool = True,
) -> str:
    """
    Convenience function to generate facilitated report.

    Args:
        pattern: Classification pattern (NORMAL, OBSTRUCTIVE, etc.)
        severity: Severity level (MILD, MODERATE, SEVERE)
        bd_response: Bronchodilator response (POSITIVE, NEGATIVE, NOT_PERFORMED)
        fev1_post_pct: FEV1 post-BD as % of predicted
        fvc_post_pct: FVC post-BD as % of predicted
        fev1_change_pct_predicted: Change in FEV1 as % of predicted
        fvc_pre_pct: FVC pre-BD as % of predicted
        hypothesis: Clinical hypothesis (Asma, DPOC, etc.)
        quality_satisfactory: Whether exam quality was satisfactory

    Returns:
        Complete facilitated report text in Portuguese
    """
    # Determine clinical features
    has_normalization = (
        fev1_post_pct is not None and fev1_post_pct >= 80 and
        fvc_post_pct is not None and fvc_post_pct >= 80
    )

    has_fvc_reduction = (
        'WITH_REDUCED_FVC' in pattern or
        (fvc_pre_pct is not None and fvc_pre_pct < 80)
    )

    has_air_trapping = 'AIR_TRAPPING' in pattern

    has_fixed_obstruction = (
        'OBSTRUCTIVE' in pattern and
        bd_response == 'NEGATIVE' and
        not has_normalization
    )

    ctx = FacilitatedReportContext(
        pattern=pattern,
        severity=severity,
        bd_response=bd_response,
        quality_satisfactory=quality_satisfactory,
        peak_effort_difficulty=not quality_satisfactory,
        has_fvc_reduction=has_fvc_reduction,
        has_air_trapping=has_air_trapping,
        has_normalization_post_bd=has_normalization,
        has_fixed_obstruction=has_fixed_obstruction,
        fev1_post_pct=fev1_post_pct,
        fvc_post_pct=fvc_post_pct,
        fev1_change_pct_predicted=fev1_change_pct_predicted,
        hypothesis=hypothesis,
    )

    generator = FacilitatedReportGenerator()
    return generator.generate(ctx)
