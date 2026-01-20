"""
Unit tests for PDF extraction module.

Tests the SpirometryPDFExtractor class with simulated PDF text content.
"""

import pytest

from src.extractors.pdf import SpirometryPDFExtractor
from src.schemas.enums import Sex


class TestPDFExtractor:
    """Test PDF extraction functionality."""

    @pytest.fixture
    def extractor(self) -> SpirometryPDFExtractor:
        """Create PDF extractor instance."""
        return SpirometryPDFExtractor()

    def test_extract_patient_name(self, extractor: SpirometryPDFExtractor) -> None:
        """Test patient name extraction."""
        text = "Nome: João Silva\nIdade: 45 anos"
        patient = extractor._extract_patient_data(text)
        assert patient.name == "João Silva"

    def test_extract_age(self, extractor: SpirometryPDFExtractor) -> None:
        """Test age extraction."""
        text = "Nome: Test\nIdade: 52 anos\nSexo: M\nAltura: 175 cm"
        patient = extractor._extract_patient_data(text)
        assert patient.age == 52

    def test_extract_sex_male(self, extractor: SpirometryPDFExtractor) -> None:
        """Test sex extraction for male."""
        text = "Idade: 40\nSexo: M\nAltura: 175"
        patient = extractor._extract_patient_data(text)
        assert patient.sex == Sex.MALE

    def test_extract_sex_female(self, extractor: SpirometryPDFExtractor) -> None:
        """Test sex extraction for female."""
        text = "Idade: 35\nSexo: F\nAltura: 165"
        patient = extractor._extract_patient_data(text)
        assert patient.sex == Sex.FEMALE

    def test_extract_height(self, extractor: SpirometryPDFExtractor) -> None:
        """Test height extraction."""
        text = "Idade: 45\nSexo: M\nAltura: 175 cm\nPeso: 80 kg"
        patient = extractor._extract_patient_data(text)
        assert patient.height_cm == 175.0

    def test_extract_height_decimal(self, extractor: SpirometryPDFExtractor) -> None:
        """Test height extraction with decimal."""
        text = "Idade: 45\nSexo: M\nAltura: 175,5 cm"
        patient = extractor._extract_patient_data(text)
        assert patient.height_cm == 175.5

    def test_extract_weight(self, extractor: SpirometryPDFExtractor) -> None:
        """Test weight extraction."""
        text = "Idade: 45\nSexo: M\nAltura: 175\nPeso: 78,5 kg"
        patient = extractor._extract_patient_data(text)
        assert patient.weight_kg == 78.5

    def test_extract_fvc(self, extractor: SpirometryPDFExtractor) -> None:
        """Test FVC extraction."""
        text = "FVC: 3.45 L\nFEV1: 2.80 L"
        values = extractor._extract_spirometry_values(text)
        assert values.fvc == 3.45

    def test_extract_fvc_brazilian_format(self, extractor: SpirometryPDFExtractor) -> None:
        """Test FVC extraction with Brazilian decimal separator."""
        text = "CVF: 3,85 L"
        values = extractor._extract_spirometry_values(text)
        assert values.fvc == 3.85

    def test_extract_fev1(self, extractor: SpirometryPDFExtractor) -> None:
        """Test FEV1 extraction."""
        text = "FEV1: 2.95 L"
        values = extractor._extract_spirometry_values(text)
        assert values.fev1 == 2.95

    def test_extract_fev1_portuguese(self, extractor: SpirometryPDFExtractor) -> None:
        """Test FEV1 extraction with Portuguese abbreviation."""
        text = "VEF1: 2,50 L"
        values = extractor._extract_spirometry_values(text)
        assert values.fev1 == 2.50

    def test_extract_ratio(self, extractor: SpirometryPDFExtractor) -> None:
        """Test FEV1/FVC ratio extraction."""
        text = "FEV1/FVC: 76.6%"
        values = extractor._extract_spirometry_values(text)
        assert values.fev1_fvc_ratio == 76.6

    def test_extract_fef25_75(self, extractor: SpirometryPDFExtractor) -> None:
        """Test FEF25-75 extraction."""
        text = "FEF25-75: 3.2 L/s"
        values = extractor._extract_spirometry_values(text)
        assert values.fef25_75 == 3.2

    def test_extract_pef(self, extractor: SpirometryPDFExtractor) -> None:
        """Test PEF extraction."""
        text = "PEF: 6.5 L/s"
        values = extractor._extract_spirometry_values(text)
        assert values.pef == 6.5

    def test_extract_post_bd_values(self, extractor: SpirometryPDFExtractor) -> None:
        """Test post-bronchodilator values extraction."""
        text = """
        FEV1: 2.0 L
        FEV1 pós-BD: 2.3 L
        FVC: 3.5 L
        FVC pós-BD: 3.6 L
        """
        values = extractor._extract_spirometry_values(text)
        assert values.fev1 == 2.0
        assert values.fev1_post_bd == 2.3
        assert values.fvc == 3.5
        assert values.fvc_post_bd == 3.6

    def test_extract_complete_report(self, extractor: SpirometryPDFExtractor) -> None:
        """Test extraction of complete spirometry report."""
        text = """
        LAUDO DE ESPIROMETRIA

        Nome: Maria Santos
        Idade: 52 anos
        Sexo: F
        Altura: 162 cm
        Peso: 68 kg
        Data: 15/01/2026
        Equipamento: MicroLab MK8

        PARÂMETROS ESPIROMÉTRICOS
        CVF: 3,00 L
        VEF1: 1,90 L
        VEF1/CVF: 63,3%
        FEF25-75: 1,5 L/s
        PEF: 4,2 L/s
        """

        patient = extractor._extract_patient_data(text)
        values = extractor._extract_spirometry_values(text)

        # Verify patient data
        assert patient.name == "Maria Santos"
        assert patient.age == 52
        assert patient.sex == Sex.FEMALE
        assert patient.height_cm == 162.0
        assert patient.weight_kg == 68.0
        assert patient.equipment == "MicroLab MK8"

        # Verify spirometry values
        assert values.fvc == 3.0
        assert values.fev1 == 1.9
        assert values.fev1_fvc_ratio == 63.3
        assert values.fef25_75 == 1.5
        assert values.pef == 4.2

    def test_missing_required_field_raises_error(self, extractor: SpirometryPDFExtractor) -> None:
        """Test that missing required fields raise ValueError."""
        text = "Nome: Test Patient"  # Missing age, sex, height
        with pytest.raises(ValueError, match="Required field not found"):
            extractor._extract_patient_data(text)

    def test_optional_fields_default_values(self, extractor: SpirometryPDFExtractor) -> None:
        """Test that optional fields get default values."""
        text = "Idade: 45\nSexo: M\nAltura: 175"  # No name, weight, or equipment
        patient = extractor._extract_patient_data(text)

        assert patient.name == "Paciente sem nome"  # Default name
        assert patient.weight_kg == 70.0  # Default weight
        assert patient.equipment is None

    def test_parse_date_brazilian_format(self, extractor: SpirometryPDFExtractor) -> None:
        """Test date parsing in Brazilian format."""
        from datetime import date

        date_obj = extractor._parse_date("15/01/2026")
        assert date_obj == date(2026, 1, 15)

    def test_parse_date_iso_format(self, extractor: SpirometryPDFExtractor) -> None:
        """Test date parsing in ISO format."""
        from datetime import date

        date_obj = extractor._parse_date("2026-01-15")
        assert date_obj == date(2026, 1, 15)

    def test_parse_invalid_date_raises_error(self, extractor: SpirometryPDFExtractor) -> None:
        """Test that invalid date raises ValueError."""
        with pytest.raises(ValueError, match="Could not parse date"):
            extractor._parse_date("invalid-date")
