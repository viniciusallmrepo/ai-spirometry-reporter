"""
PDF Report Generator for Spirometry Reports.

Generates professional PDF reports following SBPT 2024 guidelines.
"""

from datetime import datetime
from pathlib import Path
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.schemas.report import SpirometryReport


class SpirometryPDFGenerator:
    """Generates professional PDF spirometry reports."""

    def __init__(self):
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()

    def _setup_custom_styles(self):
        """Setup custom paragraph styles."""
        self.styles.add(ParagraphStyle(
            name='Title_Custom',
            parent=self.styles['Title'],
            fontSize=16,
            spaceAfter=12,
            textColor=colors.HexColor('#1a365d'),
        ))
        self.styles.add(ParagraphStyle(
            name='Section',
            parent=self.styles['Heading2'],
            fontSize=11,
            spaceAfter=6,
            spaceBefore=12,
            textColor=colors.HexColor('#2c5282'),
            borderWidth=1,
            borderColor=colors.HexColor('#2c5282'),
            borderPadding=4,
        ))
        self.styles.add(ParagraphStyle(
            name='Normal_Custom',
            parent=self.styles['Normal'],
            fontSize=9,
            spaceAfter=4,
        ))
        self.styles.add(ParagraphStyle(
            name='Disclaimer',
            parent=self.styles['Normal'],
            fontSize=8,
            textColor=colors.gray,
            spaceAfter=2,
        ))

    def generate_pdf(
        self,
        report: SpirometryReport,
        output_path: str | Path,
        clinic_name: str = "Clínica de Pneumologia",
        clinic_address: str = "",
    ) -> Path:
        """
        Generate a PDF report.

        Args:
            report: SpirometryReport with analysis results
            output_path: Path to save the PDF
            clinic_name: Name of the clinic
            clinic_address: Address of the clinic

        Returns:
            Path to the generated PDF
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        doc = SimpleDocTemplate(
            str(output_path),
            pagesize=A4,
            rightMargin=1.5*cm,
            leftMargin=1.5*cm,
            topMargin=1.5*cm,
            bottomMargin=1.5*cm,
        )

        elements = []

        # Header
        elements.extend(self._create_header(clinic_name, clinic_address))

        # Patient info
        elements.extend(self._create_patient_section(report))

        # Spirometry values table
        elements.extend(self._create_values_table(report))

        # Interpretation
        elements.extend(self._create_interpretation_section(report))

        # Conclusion
        elements.extend(self._create_conclusion_section(report))

        # Disclaimer
        elements.extend(self._create_disclaimer(report))

        doc.build(elements)
        return output_path

    def _create_header(self, clinic_name: str, clinic_address: str) -> list:
        """Create report header."""
        elements = []

        elements.append(Paragraph(
            f"<b>{clinic_name}</b>",
            self.styles['Title_Custom']
        ))

        if clinic_address:
            elements.append(Paragraph(clinic_address, self.styles['Normal_Custom']))

        elements.append(Spacer(1, 6*mm))
        elements.append(Paragraph(
            "<b>LAUDO DE ESPIROMETRIA</b>",
            self.styles['Title_Custom']
        ))
        elements.append(Spacer(1, 4*mm))

        return elements

    def _create_patient_section(self, report: SpirometryReport) -> list:
        """Create patient identification section."""
        elements = []
        patient = report.input_data.patient

        elements.append(Paragraph("IDENTIFICAÇÃO DO PACIENTE", self.styles['Section']))

        sex_text = "Masculino" if patient.sex.value == "M" else "Feminino"

        data = [
            ["Nome:", patient.name, "Data do Exame:",
             report.input_data.exam_date.strftime("%d/%m/%Y") if report.input_data.exam_date else "Não informada"],
            ["Idade:", f"{patient.age} anos", "Sexo:", sex_text],
            ["Altura:", f"{patient.height_cm:.0f} cm", "Peso:", f"{patient.weight_kg:.1f} kg" if patient.weight_kg else "N/I"],
        ]

        table = Table(data, colWidths=[3*cm, 5*cm, 3*cm, 5*cm])
        table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
        ]))

        elements.append(table)
        elements.append(Spacer(1, 4*mm))

        return elements

    def _create_values_table(self, report: SpirometryReport) -> list:
        """Create spirometry values table."""
        elements = []
        values = report.input_data.values
        ref = report.analysis.reference_values
        pct = report.analysis.percentages
        z = report.analysis.z_scores

        elements.append(Paragraph("PARÂMETROS ESPIROMÉTRICOS", self.styles['Section']))

        # Header row
        header = ["Parâmetro", "Obtido", "Previsto", "LIN", "% Prev", "Z-score"]

        # Calculate FEV1/FVC if needed
        fev1_fvc = values.fev1_fvc_ratio
        if fev1_fvc is None and values.fvc and values.fev1:
            fev1_fvc = (values.fev1 / values.fvc) * 100

        # Data rows
        data = [header]

        # FVC row
        data.append([
            "CVF (L)",
            f"{values.fvc:.2f}",
            f"{ref.fvc_pred:.2f}",
            f"{ref.fvc_lln:.2f}",
            f"{pct.fvc_pct:.1f}%",
            f"{z.fvc_z:.2f}",
        ])

        # FEV1 row
        data.append([
            "VEF1 (L)",
            f"{values.fev1:.2f}",
            f"{ref.fev1_pred:.2f}",
            f"{ref.fev1_lln:.2f}",
            f"{pct.fev1_pct:.1f}%",
            f"{z.fev1_z:.2f}",
        ])

        # FEV1/FVC row
        data.append([
            "VEF1/CVF (%)",
            f"{fev1_fvc:.1f}" if fev1_fvc else "N/A",
            f"{ref.fev1_fvc_pred:.1f}",
            f"{ref.fev1_fvc_lln:.1f}",
            f"{pct.fev1_fvc_pct:.1f}%" if pct.fev1_fvc_pct else "N/A",
            f"{z.fev1_fvc_z:.2f}" if z.fev1_fvc_z else "N/A",
        ])

        # FEF25-75 row (if available)
        if values.fef25_75 and ref.fef25_75_pred:
            data.append([
                "FEF25-75% (L/s)",
                f"{values.fef25_75:.2f}",
                f"{ref.fef25_75_pred:.2f}",
                f"{ref.fef25_75_lln:.2f}" if ref.fef25_75_lln else "N/A",
                f"{pct.fef25_75_pct:.1f}%" if pct.fef25_75_pct else "N/A",
                f"{z.fef25_75_z:.2f}" if z.fef25_75_z else "N/A",
            ])

        table = Table(data, colWidths=[3.5*cm, 2.5*cm, 2.5*cm, 2.5*cm, 2.5*cm, 2.5*cm])
        table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e2e8f0')),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.gray),
            ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
        ]))

        elements.append(table)

        # Post-BD values if available
        if values.fev1_post_bd:
            elements.append(Spacer(1, 3*mm))
            elements.append(Paragraph(
                f"<b>Pós-Broncodilatador:</b> VEF1 = {values.fev1_post_bd:.2f} L",
                self.styles['Normal_Custom']
            ))

        elements.append(Spacer(1, 4*mm))

        return elements

    def _create_interpretation_section(self, report: SpirometryReport) -> list:
        """Create interpretation section (per Dra. Milena's criteria)."""
        elements = []

        elements.append(Paragraph("INTERPRETAÇÃO", self.styles['Section']))

        # Pattern texts per Dra. Milena's feedback
        pattern = report.analysis.pattern.value
        severity = report.analysis.severity
        severity_text = "leve"
        if severity:
            severity_map = {"MILD": "leve", "MODERATE": "moderado", "SEVERE": "acentuado"}
            severity_text = severity_map.get(severity.value, "leve")

        pattern_texts = {
            "NORMAL": "Valores espirométricos dentro da faixa de referência.",
            "INADEQUATE_QUALITY": (
                "Descrição do exame: paciente apresentou dificuldade para realização "
                "do pico de esforço e na manobra expiratória forçada, conforme "
                "representação gráfica em anexo.<br/><br/>"
                "Resultado: Não é possível interpretar este exame devido a dificuldades "
                "na realização das manobras de capacidade vital forçada, que não "
                "preencheram os critérios de reprodutibilidade ou aceitabilidade."
            ),
            "OBSTRUCTIVE_MILD_REDUCED_FLOWS": (
                "Distúrbio ventilatório <b>obstrutivo leve</b> com redução dos fluxos médios/terminais."
            ),
            "OBSTRUCTIVE": (
                f"Distúrbio ventilatório <b>obstrutivo</b> de grau <b>{severity_text}</b>."
            ),
            "OBSTRUCTIVE_WITH_REDUCED_FVC": (
                f"Distúrbio ventilatório <b>obstrutivo</b> de grau <b>{severity_text}</b>. "
                "Redução associada da capacidade vital forçada (CVF). "
                "Sugerimos pletismografia com medidas de volumes e resistência "
                "específica de vias aéreas para melhor definição funcional."
            ),
            "OBSTRUCTIVE_WITH_AIR_TRAPPING": (
                f"Distúrbio ventilatório <b>obstrutivo</b> de grau <b>{severity_text}</b>. "
                "Redução associada da capacidade vital forçada (CVF) por "
                "provável aprisionamento aéreo."
            ),
            "NONSPECIFIC": (
                "Distúrbio ventilatório <b>inespecífico</b>, definido pela redução "
                "proporcional da CVF e do VEF1."
            ),
            "PROBABLE_RESTRICTIVE": (
                "Provável distúrbio ventilatório <b>restritivo</b>, sugerido pela "
                "história clínica, redução da capacidade vital forçada (CVF)."
            ),
            # Legacy patterns (should not be used)
            "RESTRICTIVE": (
                "Distúrbio ventilatório <b>inespecífico</b>, definido pela redução "
                "proporcional da CVF e do VEF1."
            ),
            "MIXED": (
                f"Distúrbio ventilatório <b>obstrutivo</b> de grau <b>{severity_text}</b>. "
                "Redução associada da capacidade vital forçada (CVF). "
                "Sugerimos pletismografia com medidas de volumes e resistência "
                "específica de vias aéreas para melhor definição funcional."
            ),
        }

        elements.append(Paragraph(
            f"<b>Padrão Ventilatório:</b> {pattern_texts.get(pattern, pattern)}",
            self.styles['Normal_Custom']
        ))

        # Severity (only for obstructive patterns)
        obstructive_patterns = [
            "OBSTRUCTIVE", "OBSTRUCTIVE_MILD_REDUCED_FLOWS",
            "OBSTRUCTIVE_WITH_REDUCED_FVC", "OBSTRUCTIVE_WITH_AIR_TRAPPING"
        ]
        if severity and pattern in obstructive_patterns:
            criteria = f"(VEF1 {report.analysis.percentages.fev1_pct:.1f}% do previsto)"

            elements.append(Paragraph(
                f"<b>Gravidade (SBPT 2024):</b> Grau {severity_text} {criteria}",
                self.styles['Normal_Custom']
            ))

        # BD Response (not shown for inadequate quality)
        if report.analysis.bd_response and pattern != "INADEQUATE_QUALITY":
            bd = report.analysis.bd_response
            if bd.classification.value == "POSITIVE":
                bd_text = f"<b>POSITIVA</b>. Aumento de {bd.fev1_change_ml:.0f} mL ({bd.fev1_change_pct:.1f}% do previsto) no VEF1."
            elif bd.classification.value == "NEGATIVE":
                if bd.fev1_change_ml >= 0:
                    bd_text = f"<b>NEGATIVA</b>. Aumento de {bd.fev1_change_ml:.0f} mL ({bd.fev1_change_pct:.1f}% do previsto) no VEF1, abaixo do critério de significância."
                else:
                    bd_text = f"<b>NEGATIVA</b>. Redução de {abs(bd.fev1_change_ml):.0f} mL ({abs(bd.fev1_change_pct):.1f}% do previsto) no VEF1."
            else:
                bd_text = "Não realizada."

            elements.append(Spacer(1, 2*mm))
            elements.append(Paragraph(
                f"<b>Resposta ao Broncodilatador (SBPT 2024):</b> {bd_text}",
                self.styles['Normal_Custom']
            ))

        elements.append(Spacer(1, 4*mm))

        return elements

    def _create_conclusion_section(self, report: SpirometryReport) -> list:
        """Create conclusion section (per Dra. Milena's criteria)."""
        elements = []

        elements.append(Paragraph("CONCLUSÃO", self.styles['Section']))

        # Build conclusion based on new patterns
        pattern = report.analysis.pattern.value
        severity = report.analysis.severity
        severity_pt = {"MILD": "leve", "MODERATE": "moderado", "SEVERE": "acentuado"}
        severity_str = severity_pt.get(severity.value, "leve") if severity else "leve"

        # Pattern-specific conclusions per Dra. Milena
        if pattern == "NORMAL":
            conclusion = "Espirometria dentro dos limites da normalidade."
        elif pattern == "INADEQUATE_QUALITY":
            conclusion = "Não é possível interpretar este exame devido a dificuldades técnicas."
        elif pattern == "OBSTRUCTIVE_MILD_REDUCED_FLOWS":
            conclusion = "Distúrbio ventilatório obstrutivo leve com redução dos fluxos médios/terminais."
        elif pattern == "OBSTRUCTIVE":
            conclusion = f"Distúrbio ventilatório obstrutivo de grau {severity_str}."
        elif pattern == "OBSTRUCTIVE_WITH_REDUCED_FVC":
            conclusion = f"Distúrbio ventilatório obstrutivo de grau {severity_str} com redução da CVF."
        elif pattern == "OBSTRUCTIVE_WITH_AIR_TRAPPING":
            conclusion = f"Distúrbio ventilatório obstrutivo de grau {severity_str} com aprisionamento aéreo."
        elif pattern == "NONSPECIFIC":
            conclusion = "Distúrbio ventilatório inespecífico."
        elif pattern == "PROBABLE_RESTRICTIVE":
            conclusion = "Provável distúrbio ventilatório restritivo."
        else:
            # Legacy patterns
            conclusion = f"Distúrbio ventilatório {pattern.lower()}."

        # BD conclusion (not for inadequate quality)
        if report.analysis.bd_response and pattern != "INADEQUATE_QUALITY":
            bd = report.analysis.bd_response
            if bd.classification.value == "POSITIVE":
                conclusion += " Resposta significativa ao broncodilatador."
            elif bd.classification.value == "NEGATIVE":
                conclusion += " Sem resposta significativa ao broncodilatador."

        elements.append(Paragraph(conclusion, self.styles['Normal_Custom']))

        # Observations based on new patterns
        obstructive_patterns = [
            "OBSTRUCTIVE", "OBSTRUCTIVE_MILD_REDUCED_FLOWS",
            "OBSTRUCTIVE_WITH_REDUCED_FVC", "OBSTRUCTIVE_WITH_AIR_TRAPPING"
        ]

        if pattern in obstructive_patterns:
            elements.append(Spacer(1, 2*mm))
            elements.append(Paragraph(
                "<i>Sugere-se correlação clínica para diagnóstico diferencial entre asma, DPOC, bronquiectasias ou outras causas de obstrução.</i>",
                self.styles['Normal_Custom']
            ))
        elif pattern == "NONSPECIFIC":
            elements.append(Spacer(1, 2*mm))
            elements.append(Paragraph(
                "<i>Recomenda-se pletismografia para definição de volumes pulmonares.</i>",
                self.styles['Normal_Custom']
            ))
        elif pattern == "PROBABLE_RESTRICTIVE":
            elements.append(Spacer(1, 2*mm))
            elements.append(Paragraph(
                "<i>Recomenda-se complementação com pletismografia (medida de CPT) e DLCO para confirmação.</i>",
                self.styles['Normal_Custom']
            ))

        elements.append(Spacer(1, 8*mm))

        # Signature area
        elements.append(Paragraph("_" * 50, self.styles['Normal_Custom']))
        elements.append(Paragraph("Médico Responsável", self.styles['Normal_Custom']))

        elements.append(Spacer(1, 6*mm))

        return elements

    def _create_disclaimer(self, report: SpirometryReport) -> list:
        """Create disclaimer section."""
        elements = []

        elements.append(Paragraph(
            "─" * 80,
            self.styles['Disclaimer']
        ))

        elements.append(Paragraph(
            "Este laudo foi gerado com auxílio de sistema de inteligência artificial e requer validação por médico pneumologista.",
            self.styles['Disclaimer']
        ))

        elements.append(Paragraph(
            f"Diretrizes: ATS/ERS 2022, SBPT 2024 | Valores de Referência: GLI-2012 | Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M')}",
            self.styles['Disclaimer']
        ))

        return elements
