"""
Integration tests for spirometry API endpoints.

Tests verify:
1. POST /spirometry/analyze returns structured analysis
2. POST /spirometry/report returns complete report with text
3. POST /spirometry/report/text returns plain text only
4. Error handling for invalid inputs
5. Quality grade parameter handling
"""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from src.main import app
from src.schemas.enums import QualityGrade, Sex

client = TestClient(app)


class TestSpirometryAnalyzeEndpoint:
    """Test POST /spirometry/analyze endpoint."""

    def test_analyze_normal_spirometry(self) -> None:
        """Test analysis endpoint with normal spirometry data."""
        payload = {
            "patient": {
                "name": "João Silva",
                "age": 45,
                "sex": "MALE",
                "height_cm": 175.0,
                "weight_kg": 78.5,
            },
            "values": {
                "fvc": 4.5,
                "fev1": 3.6,
                "fev1_fvc_ratio": 80.0,
            },
        }

        response = client.post("/spirometry/analyze", json=payload)

        assert response.status_code == 200
        data = response.json()

        # Verify analysis structure
        assert "pattern" in data
        assert "reference_values" in data
        assert "percentages" in data
        assert "z_scores" in data
        assert "quality_grade" in data

        # Verify pattern classification
        assert data["pattern"] == "NORMAL"
        assert data["severity"] is None  # No severity for normal pattern

        # Verify reference values calculated
        assert data["reference_values"]["fvc_pred"] is not None
        assert data["reference_values"]["fev1_pred"] is not None
        assert data["reference_values"]["fvc_lln"] is not None
        assert data["reference_values"]["fev1_lln"] is not None

        # Verify percentages calculated
        assert data["percentages"]["fvc_pct"] is not None
        assert data["percentages"]["fev1_pct"] is not None

    def test_analyze_obstructive_spirometry(self) -> None:
        """Test analysis endpoint with obstructive pattern."""
        payload = {
            "patient": {
                "name": "Maria Santos",
                "age": 52,
                "sex": "FEMALE",
                "height_cm": 162.0,
                "weight_kg": 68.0,
            },
            "values": {
                "fvc": 3.0,
                "fev1": 1.9,
                "fev1_fvc_ratio": 63.3,
            },
        }

        response = client.post("/spirometry/analyze", json=payload)

        assert response.status_code == 200
        data = response.json()

        # Verify obstructive pattern
        assert data["pattern"] == "OBSTRUCTIVE"

        # Should have severity grading
        assert data["severity"] is not None
        assert data["severity"] in ["MILD", "MODERATE", "MODERATELY_SEVERE", "SEVERE", "VERY_SEVERE"]

    def test_analyze_with_bronchodilator(self) -> None:
        """Test analysis endpoint with bronchodilator data."""
        payload = {
            "patient": {
                "name": "Pedro Costa",
                "age": 38,
                "sex": "MALE",
                "height_cm": 170.0,
                "weight_kg": 75.0,
            },
            "values": {
                "fvc": 3.5,
                "fev1": 2.0,
                "fev1_fvc_ratio": 57.1,
                "fev1_post_bd": 2.3,
            },
        }

        response = client.post("/spirometry/analyze", json=payload)

        assert response.status_code == 200
        data = response.json()

        # Verify BD response analysis
        assert data["bd_response"] is not None
        assert data["bd_response"]["classification"] in ["POSITIVE", "NEGATIVE", "NOT_PERFORMED"]
        assert data["bd_response"]["fev1_change_ml"] is not None
        assert data["bd_response"]["fev1_change_pct"] is not None

    def test_analyze_with_quality_grade(self) -> None:
        """Test analysis endpoint with custom quality grade."""
        payload = {
            "patient": {
                "name": "Test Patient",
                "age": 40,
                "sex": "MALE",
                "height_cm": 175.0,
                "weight_kg": 75.0,
            },
            "values": {
                "fvc": 3.5,
                "fev1": 2.8,
                "fev1_fvc_ratio": 80.0,
            },
        }

        response = client.post(
            "/spirometry/analyze?quality_grade=B&quality_notes=Variabilidade+aceitável",
            json=payload,
        )

        assert response.status_code == 200
        data = response.json()

        assert data["quality_grade"] == "B"
        assert "Variabilidade aceitável" in data["quality_notes"]

    def test_analyze_invalid_input(self) -> None:
        """Test analysis endpoint with invalid input data."""
        payload = {
            "patient": {
                "name": "Test",
                "age": -5,  # Invalid age
                "sex": "MALE",
                "height_cm": 175.0,
                "weight_kg": 75.0,
            },
            "values": {
                "fvc": 3.5,
                "fev1": 2.8,
            },
        }

        response = client.post("/spirometry/analyze", json=payload)

        # Should return validation error
        assert response.status_code == 422


class TestSpirometryReportEndpoint:
    """Test POST /spirometry/report endpoint."""

    def test_generate_complete_report(self) -> None:
        """Test report generation with complete data."""
        payload = {
            "patient": {
                "name": "Ana Lima",
                "age": 35,
                "sex": "FEMALE",
                "height_cm": 165.0,
                "weight_kg": 62.0,
            },
            "values": {
                "fvc": 3.2,
                "fev1": 2.6,
                "fev1_fvc_ratio": 81.3,
                "fef25_75": 2.8,
                "pef": 6.5,
            },
            "exam_date": "2026-01-15",
            "equipment": "MicroLab MK8",
        }

        response = client.post("/spirometry/report", json=payload)

        assert response.status_code == 200
        data = response.json()

        # Verify report structure
        assert "report_text" in data
        assert "analysis" in data
        assert "input_data" in data
        assert "version" in data
        assert "guidelines_used" in data
        assert "generated_at" in data

        # Verify report text contains expected sections
        report_text = data["report_text"]
        assert "LAUDO DE ESPIROMETRIA" in report_text
        assert "IDENTIFICAÇÃO DO PACIENTE" in report_text
        assert "PARÂMETROS ESPIROMÉTRICOS" in report_text
        assert "INTERPRETAÇÃO" in report_text
        assert "CONCLUSÃO" in report_text
        assert "DISCLAIMER" in report_text

        # Verify patient data in report
        assert "Ana Lima" in report_text
        assert "35 anos" in report_text

        # Verify guidelines mentioned
        assert "GLI-2012" in report_text or "GLI-2012" in str(data["guidelines_used"])
        assert "ATS/ERS" in report_text or "ATS/ERS" in str(data["guidelines_used"])

    def test_generate_report_minimal_data(self) -> None:
        """Test report generation with minimal required data."""
        payload = {
            "patient": {
                "name": "Test Patient",
                "age": 40,
                "sex": "MALE",
                "height_cm": 175.0,
                "weight_kg": 75.0,
            },
            "values": {
                "fvc": 3.5,
                "fev1": 2.8,
            },
        }

        response = client.post("/spirometry/report", json=payload)

        assert response.status_code == 200
        data = response.json()

        assert data["report_text"] is not None
        assert len(data["report_text"]) > 0

    def test_generate_report_obstructive_with_bd(self) -> None:
        """Test report for obstructive pattern with bronchodilator."""
        payload = {
            "patient": {
                "name": "Carlos Souza",
                "age": 60,
                "sex": "MALE",
                "height_cm": 172.0,
                "weight_kg": 80.0,
            },
            "values": {
                "fvc": 3.2,
                "fev1": 1.8,
                "fev1_fvc_ratio": 56.3,
                "fev1_post_bd": 2.1,
            },
        }

        response = client.post("/spirometry/report", json=payload)

        assert response.status_code == 200
        data = response.json()

        report_text = data["report_text"]

        # Should mention obstructive pattern
        assert "obstrutivo" in report_text.lower() or "OBSTRUCTIVE" in report_text

        # Should mention bronchodilator
        assert "broncodilatador" in report_text.lower() or "Broncodilatador" in report_text


class TestSpirometryReportTextEndpoint:
    """Test POST /spirometry/report/text endpoint."""

    def test_generate_report_text_only(self) -> None:
        """Test text-only report endpoint."""
        payload = {
            "patient": {
                "name": "Test Patient",
                "age": 45,
                "sex": "MALE",
                "height_cm": 175.0,
                "weight_kg": 75.0,
            },
            "values": {
                "fvc": 4.0,
                "fev1": 3.2,
                "fev1_fvc_ratio": 80.0,
            },
        }

        response = client.post("/spirometry/report/text", json=payload)

        assert response.status_code == 200
        assert response.headers["content-type"] == "text/plain; charset=utf-8"

        # Response should be plain text, not JSON
        report_text = response.text

        # Verify it's the report text
        assert "LAUDO DE ESPIROMETRIA" in report_text
        assert "IDENTIFICAÇÃO DO PACIENTE" in report_text
        assert "Test Patient" in report_text

    def test_report_text_invalid_input(self) -> None:
        """Test text endpoint with invalid data."""
        payload = {
            "patient": {
                "name": "Test",
                "age": 200,  # Invalid age
                "sex": "MALE",
                "height_cm": 175.0,
                "weight_kg": 75.0,
            },
            "values": {
                "fvc": 3.5,
                "fev1": 2.8,
            },
        }

        response = client.post("/spirometry/report/text", json=payload)

        assert response.status_code == 422


class TestEndpointErrorHandling:
    """Test error handling across endpoints."""

    def test_missing_required_fields(self) -> None:
        """Test endpoints with missing required fields."""
        payload = {
            "patient": {
                "name": "Test",
                "age": 40,
                # Missing sex, height_cm, weight_kg
            },
            "values": {
                "fvc": 3.5,
                "fev1": 2.8,
            },
        }

        response = client.post("/spirometry/analyze", json=payload)
        assert response.status_code == 422

    def test_invalid_enum_values(self) -> None:
        """Test endpoints with invalid enum values."""
        payload = {
            "patient": {
                "name": "Test",
                "age": 40,
                "sex": "INVALID_SEX",  # Invalid enum
                "height_cm": 175.0,
                "weight_kg": 75.0,
            },
            "values": {
                "fvc": 3.5,
                "fev1": 2.8,
            },
        }

        response = client.post("/spirometry/analyze", json=payload)
        assert response.status_code == 422

    def test_invalid_quality_grade_parameter(self) -> None:
        """Test endpoint with invalid quality grade query parameter."""
        payload = {
            "patient": {
                "name": "Test",
                "age": 40,
                "sex": "MALE",
                "height_cm": 175.0,
                "weight_kg": 75.0,
            },
            "values": {
                "fvc": 3.5,
                "fev1": 2.8,
            },
        }

        response = client.post("/spirometry/analyze?quality_grade=Z", json=payload)
        assert response.status_code == 422
