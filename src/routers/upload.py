"""
PDF upload endpoint for spirometry data extraction and report generation.

Provides multipart file upload capability with automatic PDF extraction.
"""

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from src.extractors.pdf import SpirometryPDFExtractor
from src.generators.report import SpirometryReportGenerator
from src.schemas.enums import QualityGrade
from src.schemas.report import SpirometryReport

router = APIRouter(
    prefix="/spirometry",
    tags=["spirometry", "upload"],
)

# Initialize PDF extractor and report generator
_pdf_extractor = SpirometryPDFExtractor()
_report_generator = SpirometryReportGenerator()


@router.post(
    "/upload-pdf",
    response_model=SpirometryReport,
    status_code=status.HTTP_200_OK,
    summary="Upload PDF and generate report",
    description="""
    Upload a spirometry PDF file for automatic data extraction and report generation.

    **Workflow:**
    1. Accept PDF file upload (multipart/form-data)
    2. Extract patient demographics and spirometry values using regex patterns
    3. Validate extracted data (age, sex, height are required)
    4. Validate spirometry values (at least FVC or FEV1 required)
    5. Calculate GLI-2012 reference values
    6. Classify pattern and severity
    7. Generate complete medical report in Brazilian Portuguese

    **Supported PDF Formats:**
    - MicroLab (MK8, etc.)
    - Vitalograph
    - Jaeger/CareFusion
    - nSpire
    - EasyOne
    - Spirobank
    - Any equipment using standard parameter names (FVC, FEV1, CVF, VEF1, etc.)

    **Extracted Data:**
    - Patient: name, age, sex, height, weight, exam date, equipment
    - Pre-BD values: FVC, FEV1, FEV1/FVC, FEF25-75%, PEF
    - Post-BD values: FVC, FEV1 (when available)

    **Returns:**
    Complete SpirometryReport with:
    - Formatted Portuguese medical report text
    - Structured analysis (pattern, severity, reference values)
    - Input data for traceability
    - Metadata (version, guidelines, timestamp)

    **Error Codes:**
    - 400: Invalid file type (not PDF) or empty file
    - 400: PDF extraction failed (missing required patient data)
    - 422: Extracted data validation failed (no FVC/FEV1 values)
    - 500: Unexpected processing error
    """,
)
async def upload_pdf_and_generate_report(
    file: UploadFile = File(
        ...,
        description="PDF file containing spirometry exam data",
        media_type="application/pdf",
    ),
    quality_grade: QualityGrade = QualityGrade.A,
    quality_notes: str = "Exame realizado conforme critérios de aceitabilidade e reprodutibilidade da ATS/ERS.",
) -> SpirometryReport:
    """
    Upload PDF file, extract spirometry data, and generate medical report.

    Args:
        file: Uploaded PDF file with spirometry data
        quality_grade: Technical quality grade (A-F), defaults to A
        quality_notes: Notes about test quality, defaults to ATS/ERS standard text

    Returns:
        SpirometryReport with extracted data, analysis, and formatted Portuguese report

    Raises:
        HTTPException: 400 if file validation or PDF extraction fails
        HTTPException: 422 if extracted data is invalid for analysis
        HTTPException: 500 if report generation fails

    Example Usage:
        ```bash
        # Using curl
        curl -X POST http://localhost:8000/spirometry/upload-pdf \\
          -F "file=@spirometry_exam.pdf" \\
          -F "quality_grade=A"

        # Using Python requests
        import requests
        with open("exam.pdf", "rb") as f:
            response = requests.post(
                "http://localhost:8000/spirometry/upload-pdf",
                files={"file": f},
                data={"quality_grade": "A"}
            )
        report = response.json()
        ```
    """
    # Validate file extension
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No filename provided",
        )

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Expected PDF, got: {file.filename}",
        )

    try:
        # Read PDF file content
        pdf_bytes = await file.read()

        # Validate file is not empty
        if len(pdf_bytes) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded PDF file is empty",
            )

        # Extract spirometry data from PDF
        try:
            spirometry_input = _pdf_extractor.extract_from_bytes(pdf_bytes)
        except ValueError as e:
            # Extraction failed - missing required patient data
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"PDF extraction failed: {str(e)}. "
                    "Please ensure the PDF contains required fields: "
                    "age, sex (M/F), height (cm), and spirometry values (FVC, FEV1)."
                ),
            )

        # Validate minimum spirometry data for analysis
        has_fvc = spirometry_input.values.fvc is not None
        has_fev1 = spirometry_input.values.fev1 is not None

        if not has_fvc and not has_fev1:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "PDF does not contain required spirometry values (FVC or FEV1). "
                    "Please check if the PDF format is supported or if values are clearly labeled."
                ),
            )

        # Generate complete medical report
        report = _report_generator.generate_report(
            spirometry_input=spirometry_input,
            quality_grade=quality_grade,
            quality_notes=quality_notes,
        )

        return report

    except HTTPException:
        # Re-raise HTTP exceptions (already properly formatted)
        raise

    except Exception as e:
        # Catch-all for unexpected errors
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error while processing PDF: {str(e)}",
        )
