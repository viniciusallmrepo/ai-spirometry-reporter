"""
Spirometry analysis and report generation endpoints.

Provides REST API endpoints for:
- Complete spirometry analysis (GLI-2012 + pattern/severity classification)
- Formatted Portuguese medical report generation
"""

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import PlainTextResponse

from src.generators.report import SpirometryReportGenerator
from src.schemas.analysis import SpirometryAnalysis
from src.schemas.enums import QualityGrade
from src.schemas.input import SpirometryInput
from src.schemas.report import SpirometryReport

router = APIRouter(
    prefix="/spirometry",
    tags=["spirometry"],
)

# Initialize report generator (singleton pattern)
_report_generator = SpirometryReportGenerator()


@router.post(
    "/analyze",
    response_model=SpirometryAnalysis,
    status_code=status.HTTP_200_OK,
    summary="Analyze spirometry data",
    description="""
    Performs complete spirometry analysis including:
    - GLI-2012 reference value calculations (predicted, LLN, z-scores, percentages)
    - Ventilatory pattern classification (NORMAL, OBSTRUCTIVE, RESTRICTIVE, MIXED)
    - Severity grading per ATS/ERS 2022 (MILD to VERY_SEVERE)
    - Bronchodilator response evaluation (if post-BD data provided)
    - Technical quality assessment

    Returns structured analysis data without formatted text report.
    Use POST /spirometry/report for complete Portuguese medical report.
    """,
)
async def analyze_spirometry(
    spirometry_input: SpirometryInput,
    quality_grade: QualityGrade = QualityGrade.A,
    quality_notes: str = "Exame realizado conforme critérios de aceitabilidade e reprodutibilidade da ATS/ERS.",
) -> SpirometryAnalysis:
    """
    Analyze spirometry data and return structured analysis.

    Args:
        spirometry_input: Patient demographics and spirometry measurements
        quality_grade: Technical quality grade (A-F), defaults to A
        quality_notes: Notes about test quality, defaults to standard ATS/ERS text

    Returns:
        SpirometryAnalysis with pattern, severity, reference values, and interpretations

    Raises:
        HTTPException: 400 if input validation fails
        HTTPException: 500 if analysis processing fails

    Example:
        ```json
        {
          "patient": {
            "name": "João Silva",
            "age": 45,
            "sex": "MALE",
            "height_cm": 175.0,
            "weight_kg": 78.5
          },
          "values": {
            "fvc": 3.85,
            "fev1": 2.95,
            "fev1_fvc_ratio": 76.6
          }
        }
        ```
    """
    try:
        # Generate complete report (includes analysis)
        report = _report_generator.generate_report(
            spirometry_input=spirometry_input,
            quality_grade=quality_grade,
            quality_notes=quality_notes,
        )

        # Return only the analysis portion
        return report.analysis

    except ValueError as e:
        # Input validation errors (should be caught by Pydantic, but defensive)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid input data: {str(e)}",
        )
    except Exception as e:
        # Unexpected errors during analysis
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Analysis processing failed: {str(e)}",
        )


@router.post(
    "/report",
    response_model=SpirometryReport,
    status_code=status.HTTP_200_OK,
    summary="Generate spirometry report",
    description="""
    Generates complete spirometry medical report in Brazilian Portuguese.

    The report includes:
    1. Patient identification (name, age, sex, anthropometrics)
    2. Spirometric parameters table (observed, predicted, %pred, z-score)
    3. Technical quality assessment (ATS/ERS grades A-F)
    4. Clinical interpretation (pattern classification with LLN-based criteria)
    5. Conclusion (summary of findings with severity if applicable)
    6. Clinical observations (pattern-specific recommendations)
    7. Disclaimer (AI-generated content, guidelines used, review required)

    Uses GLI-2012 reference equations and follows ATS/ERS 2022 + SBPT guidelines.
    All text output is in Brazilian Portuguese medical terminology.
    """,
)
async def generate_report(
    spirometry_input: SpirometryInput,
    quality_grade: QualityGrade = QualityGrade.A,
    quality_notes: str = "Exame realizado conforme critérios de aceitabilidade e reprodutibilidade da ATS/ERS.",
) -> SpirometryReport:
    """
    Generate complete spirometry report with formatted Portuguese text.

    Args:
        spirometry_input: Patient demographics and spirometry measurements
        quality_grade: Technical quality grade (A-F), defaults to A
        quality_notes: Notes about test quality, defaults to standard ATS/ERS text

    Returns:
        SpirometryReport containing:
        - report_text: Formatted Portuguese medical report (7 sections)
        - analysis: Structured analysis data (pattern, severity, reference values)
        - input_data: Original input for traceability
        - version: Software version used
        - guidelines_used: List of medical guidelines applied
        - generated_at: UTC timestamp of report generation

    Raises:
        HTTPException: 400 if input validation fails
        HTTPException: 500 if report generation fails

    Example:
        ```json
        {
          "patient": {
            "name": "Maria Santos",
            "age": 52,
            "sex": "FEMALE",
            "height_cm": 162.0,
            "weight_kg": 68.0
          },
          "values": {
            "fvc": 3.0,
            "fev1": 1.9,
            "fev1_fvc_ratio": 63.3
          },
          "exam_date": "2026-01-15",
          "equipment": "MicroLab MK8"
        }
        ```
    """
    try:
        # Generate complete report with all sections
        report = _report_generator.generate_report(
            spirometry_input=spirometry_input,
            quality_grade=quality_grade,
            quality_notes=quality_notes,
        )

        return report

    except ValueError as e:
        # Input validation errors
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid input data: {str(e)}",
        )
    except Exception as e:
        # Unexpected errors during report generation
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Report generation failed: {str(e)}",
        )


@router.post(
    "/report/text",
    response_class=PlainTextResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate spirometry report (text only)",
    description="""
    Generates spirometry report and returns ONLY the formatted Portuguese text.

    This endpoint is useful for:
    - Direct text display in UI
    - Printing or PDF conversion
    - Integration with external systems expecting plain text

    For structured data with both text and analysis, use POST /spirometry/report instead.
    """,
)
async def generate_report_text(
    spirometry_input: SpirometryInput,
    quality_grade: QualityGrade = QualityGrade.A,
    quality_notes: str = "Exame realizado conforme critérios de aceitabilidade e reprodutibilidade da ATS/ERS.",
) -> str:
    """
    Generate spirometry report and return only the formatted text.

    Args:
        spirometry_input: Patient demographics and spirometry measurements
        quality_grade: Technical quality grade (A-F), defaults to A
        quality_notes: Notes about test quality

    Returns:
        Plain text Portuguese medical report (Content-Type: text/plain)

    Raises:
        HTTPException: 400 if input validation fails
        HTTPException: 500 if report generation fails
    """
    try:
        # Generate complete report
        report = _report_generator.generate_report(
            spirometry_input=spirometry_input,
            quality_grade=quality_grade,
            quality_notes=quality_notes,
        )

        # Return only the text portion
        return report.report_text

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid input data: {str(e)}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Report generation failed: {str(e)}",
        )
