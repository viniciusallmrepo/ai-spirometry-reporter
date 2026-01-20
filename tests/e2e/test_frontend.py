"""
End-to-end tests for the AI Spirometry Reporter web interface.

Tests the frontend from a pneumologist's perspective, including:
- Loading the main interface
- Entering patient data manually
- Generating reports
- Testing different clinical scenarios
"""

import pytest
from playwright.sync_api import Page, expect


BASE_URL = "http://localhost:8000"


class TestFrontendBasics:
    """Test basic frontend functionality."""

    def test_homepage_loads(self, page: Page):
        """Test that the homepage loads correctly."""
        page.goto(BASE_URL)

        # Check title
        expect(page).to_have_title("AI Spirometry Reporter - Laudos de Espirometria")

        # Check main header
        expect(page.locator("h1")).to_contain_text("AI Spirometry Reporter")

        # Check tabs are present
        expect(page.locator(".tab")).to_have_count(2)
        expect(page.get_by_text("Entrada Manual")).to_be_visible()
        expect(page.get_by_text("Upload PDF")).to_be_visible()

    def test_manual_entry_tab_active_by_default(self, page: Page):
        """Test that manual entry tab is active by default."""
        page.goto(BASE_URL)

        manual_tab = page.locator(".tab").first
        expect(manual_tab).to_have_class("tab active")

    def test_form_fields_present(self, page: Page):
        """Test that all required form fields are present."""
        page.goto(BASE_URL)

        # Patient fields
        expect(page.locator("#name")).to_be_visible()
        expect(page.locator("#age")).to_be_visible()
        expect(page.locator("#sex")).to_be_visible()
        expect(page.locator("#height")).to_be_visible()
        expect(page.locator("#weight")).to_be_visible()

        # Spirometry fields
        expect(page.locator("#fvc")).to_be_visible()
        expect(page.locator("#fev1")).to_be_visible()
        expect(page.locator("#fev1_fvc")).to_be_visible()
        expect(page.locator("#fef25_75")).to_be_visible()

        # Post-BD fields
        expect(page.locator("#fvc_post")).to_be_visible()
        expect(page.locator("#fev1_post")).to_be_visible()


class TestAutoCalculation:
    """Test auto-calculation features."""

    def test_fev1_fvc_ratio_auto_calculates(self, page: Page):
        """Test that FEV1/FVC ratio is auto-calculated."""
        page.goto(BASE_URL)

        # Enter FVC and FEV1
        page.fill("#fvc", "4.0")
        page.fill("#fev1", "3.2")

        # Check ratio is auto-calculated
        ratio = page.locator("#fev1_fvc").input_value()
        assert ratio == "80.0"


class TestNormalCase:
    """Test normal spirometry case."""

    def test_generate_normal_report(self, page: Page):
        """Test generating a report for a normal patient."""
        page.goto(BASE_URL)

        # Fill patient data
        page.fill("#name", "Maria Santos")
        page.fill("#age", "35")
        page.select_option("#sex", "F")
        page.fill("#height", "165")
        page.fill("#weight", "60")

        # Fill spirometry values (normal values)
        page.fill("#fvc", "3.8")
        page.fill("#fev1", "3.2")
        page.fill("#fef25_75", "3.5")

        # Submit form
        page.click("button[type='submit']")

        # Wait for result
        page.wait_for_selector("#result.show", timeout=30000)

        # Check result is displayed
        expect(page.locator("#result")).to_be_visible()

        # Check pattern is Normal
        expect(page.locator(".summary-item").first).to_contain_text("Normal")

        # Check report text contains expected content
        report = page.locator("#reportText").text_content()
        assert "LAUDO DE ESPIROMETRIA" in report
        assert "Maria Santos" in report
        assert "normal" in report.lower()


class TestObstructiveCase:
    """Test obstructive pattern case (e.g., COPD)."""

    def test_generate_obstructive_report(self, page: Page):
        """Test generating a report for obstructive pattern."""
        page.goto(BASE_URL)

        # Fill patient data (COPD patient)
        page.fill("#name", "José Oliveira")
        page.fill("#age", "65")
        page.select_option("#sex", "M")
        page.fill("#height", "170")
        page.fill("#weight", "75")

        # Fill spirometry values (obstructive pattern)
        # Low FEV1/FVC ratio, normal-ish FVC
        page.fill("#fvc", "3.8")
        page.fill("#fev1", "2.0")
        page.fill("#fef25_75", "0.8")

        # Submit form
        page.click("button[type='submit']")

        # Wait for result
        page.wait_for_selector("#result.show", timeout=30000)

        # Check result is displayed
        expect(page.locator("#result")).to_be_visible()

        # Check report contains obstructive pattern
        report = page.locator("#reportText").text_content()
        assert "LAUDO DE ESPIROMETRIA" in report
        assert "José Oliveira" in report
        # Should be obstructive or mixed pattern
        assert "obstrutivo" in report.lower() or "misto" in report.lower()


class TestAsthmaCase:
    """Test asthma case with bronchodilator response."""

    def test_generate_asthma_report_with_bd_response(self, page: Page):
        """Test generating a report with positive BD response (asthma)."""
        page.goto(BASE_URL)

        # Fill patient data (asthma patient)
        page.fill("#name", "Diego Souza")
        page.fill("#age", "35")
        page.select_option("#sex", "M")
        page.fill("#height", "160")
        page.fill("#weight", "93")

        # Fill pre-BD values (obstructive)
        page.fill("#fvc", "2.76")
        page.fill("#fev1", "1.54")
        page.fill("#fef25_75", "0.8")

        # Fill post-BD values (significant improvement)
        page.fill("#fvc_post", "3.29")
        page.fill("#fev1_post", "1.83")

        # Submit form
        page.click("button[type='submit']")

        # Wait for result
        page.wait_for_selector("#result.show", timeout=30000)

        # Check result is displayed
        expect(page.locator("#result")).to_be_visible()

        # Check BD response is positive (use filter to get specific element)
        expect(page.get_by_text("Positiva Resp. BD")).to_be_visible()

        # Check report text
        report = page.locator("#reportText").text_content()
        assert "broncodilatador" in report.lower()
        assert "positiva" in report.lower()


class TestSeverityClassification:
    """Test severity classification."""

    def test_severe_obstruction(self, page: Page):
        """Test that severe obstruction is properly classified."""
        page.goto(BASE_URL)

        # Fill patient data
        page.fill("#name", "Paciente Teste Grave")
        page.fill("#age", "60")
        page.select_option("#sex", "M")
        page.fill("#height", "175")
        page.fill("#weight", "80")

        # Fill values for severe obstruction (FEV1 ~40% predicted)
        page.fill("#fvc", "3.0")
        page.fill("#fev1", "1.4")
        page.fill("#fef25_75", "0.5")

        # Submit form
        page.click("button[type='submit']")

        # Wait for result
        page.wait_for_selector("#result.show", timeout=30000)

        # Check severity is grave or muito grave
        report = page.locator("#reportText").text_content()
        assert "grave" in report.lower()


class TestUIInteractions:
    """Test UI interactions."""

    def test_tab_switching(self, page: Page):
        """Test switching between tabs."""
        page.goto(BASE_URL)

        # Click Upload PDF tab
        page.get_by_text("Upload PDF").click()

        # Check upload area is visible
        expect(page.locator("#uploadArea")).to_be_visible()

        # Switch back to manual
        page.get_by_text("Entrada Manual").click()

        # Check form is visible
        expect(page.locator("#spirometryForm")).to_be_visible()

    def test_copy_report_button(self, page: Page):
        """Test that copy report button exists after generating report."""
        page.goto(BASE_URL)

        # Fill minimal data
        page.fill("#name", "Teste")
        page.fill("#age", "40")
        page.select_option("#sex", "M")
        page.fill("#height", "170")
        page.fill("#fvc", "4.0")
        page.fill("#fev1", "3.2")

        # Submit
        page.click("button[type='submit']")

        # Wait for result
        page.wait_for_selector("#result.show", timeout=30000)

        # Check copy button exists
        expect(page.get_by_text("Copiar Laudo")).to_be_visible()

    def test_new_analysis_button(self, page: Page):
        """Test that new analysis button resets the form."""
        page.goto(BASE_URL)

        # Fill minimal data
        page.fill("#name", "Teste Reset")
        page.fill("#age", "40")
        page.select_option("#sex", "M")
        page.fill("#height", "170")
        page.fill("#fvc", "4.0")
        page.fill("#fev1", "3.2")

        # Submit
        page.click("button[type='submit']")

        # Wait for result
        page.wait_for_selector("#result.show", timeout=30000)

        # Click new analysis
        page.get_by_text("Nova Análise").click()

        # Result should be hidden
        expect(page.locator("#result")).not_to_have_class("show")


class TestValidation:
    """Test form validation."""

    def test_required_fields_validation(self, page: Page):
        """Test that required fields are validated."""
        page.goto(BASE_URL)

        # Try to submit empty form
        page.click("button[type='submit']")

        # Form should not submit (HTML5 validation)
        # The result section should not appear
        expect(page.locator("#result")).not_to_have_class("show")


class TestDashboard:
    """Test dashboard page."""

    def test_dashboard_loads(self, page: Page):
        """Test that dashboard page loads correctly."""
        page.goto(f"{BASE_URL}/static/dashboard.html")

        # Check title is present
        expect(page.locator("h1")).to_contain_text("Dashboard")

        # Check stat cards are present
        expect(page.locator(".stat-card")).to_have_count(4)

    def test_dashboard_has_charts(self, page: Page):
        """Test that dashboard has chart sections."""
        page.goto(f"{BASE_URL}/static/dashboard.html")

        # Check chart cards exist (at least 4)
        chart_count = page.locator(".chart-card").count()
        assert chart_count >= 4


class TestReviewPage:
    """Test medical review page."""

    def test_review_page_loads(self, page: Page):
        """Test that review page loads correctly."""
        page.goto(f"{BASE_URL}/static/review.html")

        # Check title is present
        expect(page.locator("h1")).to_contain_text("Revisão")

        # Check main elements
        expect(page.locator(".data-panel")).to_be_visible()
        expect(page.locator("#reportText")).to_be_visible()

    def test_review_page_has_actions(self, page: Page):
        """Test that review page has action buttons."""
        page.goto(f"{BASE_URL}/static/review.html")

        # Check toolbar buttons exist (using more specific selectors)
        expect(page.get_by_role("button", name="Aprovar")).to_be_visible()
        expect(page.get_by_role("button", name="Salvar Alterações")).to_be_visible()
        expect(page.get_by_role("button", name="Restaurar Original")).to_be_visible()


class TestMetricsAPI:
    """Test metrics API endpoints."""

    def test_metrics_summary_endpoint(self, page: Page):
        """Test metrics summary API endpoint."""
        response = page.request.get(f"{BASE_URL}/metrics/summary")
        assert response.ok

        data = response.json()
        assert "total_analyses" in data
        assert "pattern_distribution" in data
        assert "severity_distribution" in data

    def test_pattern_distribution_endpoint(self, page: Page):
        """Test pattern distribution API endpoint."""
        response = page.request.get(f"{BASE_URL}/metrics/pattern-distribution")
        assert response.ok

        data = response.json()
        assert "patterns" in data
        assert "total_analyses" in data


class TestAPIEndpoints:
    """Test API endpoints directly via browser fetch."""

    def test_health_endpoint(self, page: Page):
        """Test health endpoint."""
        page.goto(BASE_URL)

        # Use page.evaluate to make fetch request
        result = page.evaluate("""
            async () => {
                const response = await fetch('/health');
                return await response.json();
            }
        """)

        assert result["status"] == "ok"

    def test_api_info_endpoint(self, page: Page):
        """Test API info endpoint."""
        page.goto(BASE_URL)

        result = page.evaluate("""
            async () => {
                const response = await fetch('/api');
                return await response.json();
            }
        """)

        assert "AI Spirometry Reporter" in result["name"]
        assert "GLI-2012" in result["reference_equations"]


# Pytest fixture for browser configuration
@pytest.fixture(scope="session")
def browser_type_launch_args():
    return {"headless": True}


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
