"""
Unit tests for spirometry report generator.

Tests verify:
1. Complete report generation with all components
2. Integration of GLI-2012 calculator, classifiers, and template
3. Proper Portuguese text formatting
4. Edge cases and optional fields
"""

from datetime import date

import pytest

from src.generators.report import SpirometryReportGenerator
from src.schemas.enums import QualityGrade, Sex
from src.schemas.input import PatientData, SpirometryInput, SpirometryValues


class TestSpirometryReportGenerator:
    """Test spirometry report generation."""

    @pytest.fixture
    def generator(self) -> SpirometryReportGenerator:
        """Create a report generator instance."""
        return SpirometryReportGenerator()

    def test_generate_normal_pattern_report(self, generator: SpirometryReportGenerator) -> None:
        """Test report generation for normal spirometry."""
        input_data = SpirometryInput(
            patient=PatientData(
                name="João Silva",
                age=45,
                sex=Sex.MALE,
                height_cm=175.0,
                weight_kg=78.5,
            ),
            values=SpirometryValues(
                fvc=4.5,
                fev1=3.6,
                fev1_fvc_ratio=80.0,
                fef25_75=3.2,
            ),
            exam_date=date(2026, 1, 15),
            equipment="MicroLab MK8",
        )

        report = generator.generate_report(input_data)

        # Verify report structure
        assert report.report_text is not None
        assert len(report.report_text) > 0

        # Verify sections present
        assert "LAUDO DE ESPIROMETRIA" in report.report_text
        assert "IDENTIFICAÇÃO DO PACIENTE" in report.report_text
        assert "PARÂMETROS ESPIROMÉTRICOS" in report.report_text
        assert "QUALIDADE TÉCNICA" in report.report_text
        assert "INTERPRETAÇÃO" in report.report_text
        assert "CONCLUSÃO" in report.report_text
        assert "OBSERVAÇÕES" in report.report_text
        assert "DISCLAIMER" in report.report_text

        # Verify patient info
        assert "João Silva" in report.report_text
        assert "45 anos" in report.report_text
        assert "175" in report.report_text

        # Verify disclaimer
        assert "inteligência artificial" in report.report_text.lower()
        assert "GLI-2012" in report.report_text
        assert "ATS/ERS 2022" in report.report_text

        # Verify analysis data
        assert report.analysis.pattern.value == "NORMAL"
        assert report.analysis.severity is None  # No severity for normal pattern

    def test_generate_obstructive_pattern_report(
        self, generator: SpirometryReportGenerator
    ) -> None:
        """Test report generation for obstructive pattern."""
        input_data = SpirometryInput(
            patient=PatientData(
                name="Maria Santos",
                age=52,
                sex=Sex.FEMALE,
                height_cm=162.0,
                weight_kg=68.0,
            ),
            values=SpirometryValues(
                fvc=3.0,
                fev1=1.9,
                fev1_fvc_ratio=63.3,  # Below LLN
            ),
        )

        report = generator.generate_report(input_data)

        # Verify obstructive pattern identified
        assert "obstrutivo" in report.report_text.lower() or "OBSTRUCTIVE" in report.report_text

        # Verify severity grading present
        assert report.analysis.severity is not None

        # Verify analysis structure
        assert report.analysis.pattern.value == "OBSTRUCTIVE"
        assert report.analysis.reference_values.fvc_pred is not None
        assert report.analysis.percentages.fev1_pct is not None
        assert report.analysis.z_scores.fev1_z is not None

    def test_generate_report_with_bronchodilator(
        self, generator: SpirometryReportGenerator
    ) -> None:
        """Test report generation with bronchodilator response."""
        input_data = SpirometryInput(
            patient=PatientData(
                name="Pedro Costa",
                age=38,
                sex=Sex.MALE,
                height_cm=170.0,
                weight_kg=75.0,
            ),
            values=SpirometryValues(
                fvc=3.5,
                fev1=2.0,
                fev1_fvc_ratio=57.1,  # Obstructive
                fev1_post_bd=2.3,  # +300mL, +15%
            ),
        )

        report = generator.generate_report(input_data)

        # Verify BD section present
        assert "Broncodilatador" in report.report_text or "broncodilatador" in report.report_text
        assert "Pós-Broncodilatador" in report.report_text

        # Verify BD analysis
        assert report.analysis.bd_response is not None
        assert report.analysis.bd_response.classification.value == "POSITIVE"
        assert report.analysis.bd_response.fev1_change_ml is not None
        assert report.analysis.bd_response.fev1_change_pct is not None

    def test_generate_report_severity_grades(
        self, generator: SpirometryReportGenerator
    ) -> None:
        """Test that severity is correctly classified in report."""
        # Test moderate severity
        input_data = SpirometryInput(
            patient=PatientData(
                name="Test Patient",
                age=60,
                sex=Sex.MALE,
                height_cm=175.0,
                weight_kg=80.0,
            ),
            values=SpirometryValues(
                fvc=3.0,
                fev1=1.8,  # This should result in moderate severity
                fev1_fvc_ratio=60.0,
            ),
        )

        report = generator.generate_report(input_data)

        # Should have severity classification
        assert report.analysis.severity is not None
        assert "Gravidade" in report.report_text or "Grau" in report.report_text

    def test_report_includes_all_parameters(
        self, generator: SpirometryReportGenerator
    ) -> None:
        """Test that report includes all spirometry parameters."""
        input_data = SpirometryInput(
            patient=PatientData(
                name="Ana Lima",
                age=35,
                sex=Sex.FEMALE,
                height_cm=165.0,
                weight_kg=62.0,
            ),
            values=SpirometryValues(
                fvc=3.2,
                fev1=2.6,
                fev1_fvc_ratio=81.3,
                fef25_75=2.8,
                pef=6.5,
            ),
        )

        report = generator.generate_report(input_data)

        # Verify all parameters mentioned
        assert "CVF" in report.report_text
        assert "VEF1" in report.report_text
        assert "VEF1/CVF" in report.report_text
        assert "FEF25-75" in report.report_text

        # Verify all reference values calculated
        assert report.analysis.reference_values.fvc_pred is not None
        assert report.analysis.reference_values.fev1_pred is not None
        assert report.analysis.reference_values.fev1_fvc_pred is not None
        assert report.analysis.reference_values.fef25_75_pred is not None

    def test_report_without_optional_fields(
        self, generator: SpirometryReportGenerator
    ) -> None:
        """Test report generation with minimal required fields."""
        input_data = SpirometryInput(
            patient=PatientData(
                name="Test",
                age=40,
                sex=Sex.MALE,
                height_cm=175.0,
                weight_kg=75.0,
            ),
            values=SpirometryValues(
                fvc=3.5,
                fev1=2.8,
                # fev1_fvc_ratio will be calculated if not provided
            ),
        )

        # Should not raise error
        report = generator.generate_report(input_data)
        assert report.report_text is not None

    def test_report_quality_grades(self, generator: SpirometryReportGenerator) -> None:
        """Test different quality grades in report."""
        input_data = SpirometryInput(
            patient=PatientData(
                name="Test",
                age=50,
                sex=Sex.FEMALE,
                height_cm=160.0,
                weight_kg=65.0,
            ),
            values=SpirometryValues(
                fvc=2.8,
                fev1=2.2,
                fev1_fvc_ratio=78.6,
            ),
        )

        # Test with Grade B
        report = generator.generate_report(
            input_data,
            quality_grade=QualityGrade.B,
            quality_notes="Exame com variabilidade aceitável entre manobras.",
        )

        assert "Grau B" in report.report_text
        assert "variabilidade" in report.report_text.lower()

    def test_report_metadata(self, generator: SpirometryReportGenerator) -> None:
        """Test report metadata fields."""
        input_data = SpirometryInput(
            patient=PatientData(
                name="Test",
                age=45,
                sex=Sex.MALE,
                height_cm=175.0,
                weight_kg=75.0,
            ),
            values=SpirometryValues(
                fvc=3.5,
                fev1=2.8,
                fev1_fvc_ratio=80.0,
            ),
        )

        report = generator.generate_report(input_data)

        # Verify metadata
        assert report.version == "0.1.0"
        assert "ATS/ERS 2022" in report.guidelines_used
        assert "GLI-2012" in report.guidelines_used
        assert "SBPT" in report.guidelines_used
        assert report.generated_at is not None

    def test_conclusion_generation_normal(
        self, generator: SpirometryReportGenerator
    ) -> None:
        """Test conclusion text for normal spirometry."""
        input_data = SpirometryInput(
            patient=PatientData(
                name="Test",
                age=30,
                sex=Sex.MALE,
                height_cm=180.0,
                weight_kg=75.0,
            ),
            values=SpirometryValues(
                fvc=5.0,
                fev1=4.0,
                fev1_fvc_ratio=80.0,
            ),
        )

        report = generator.generate_report(input_data)

        # Normal conclusion should indicate no abnormality
        assert "normalidade" in report.report_text.lower()

    def test_observations_generation(self, generator: SpirometryReportGenerator) -> None:
        """Test that clinical observations are generated."""
        # Use values that result in OBSTRUCTIVE pattern (FVC above LLN, ratio below LLN)
        input_data = SpirometryInput(
            patient=PatientData(
                name="Test",
                age=55,
                sex=Sex.MALE,
                height_cm=175.0,
                weight_kg=80.0,
            ),
            values=SpirometryValues(
                fvc=4.5,  # Above LLN (~3.68)
                fev1=2.5,
                fev1_fvc_ratio=55.6,  # Below LLN (~63.7)
            ),
        )

        report = generator.generate_report(input_data)

        # Should have clinical observations
        assert "OBSERVAÇÕES" in report.report_text
        # For obstructive pattern, should suggest correlation
        assert "correlação" in report.report_text.lower() or "clínica" in report.report_text.lower()
