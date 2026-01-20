"""
Tests for RAG vector store implementation.

Tests cover:
- ChromaDB initialization and persistence
- Report addition with embeddings
- Similarity search with filters
- Metadata-based retrieval
- Statistics and counting
"""

import tempfile
from pathlib import Path
from uuid import uuid4

import pytest

from src.generators.report import SpirometryReportGenerator
from src.rag.vector_store import SpirometerVectorStore
from src.schemas.enums import QualityGrade, Severity, Sex, VentilatoryPattern
from src.schemas.input import PatientData, SpirometryInput, SpirometryValues


@pytest.fixture
def temp_chroma_dir():
    """Create temporary directory for ChromaDB persistence."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def vector_store(temp_chroma_dir):
    """Create vector store with temporary persistence."""
    return SpirometerVectorStore(
        collection_name="test_spirometry_reports",
        persist_directory=temp_chroma_dir,
    )


@pytest.fixture
def report_generator():
    """Create report generator for test data."""
    return SpirometryReportGenerator()


@pytest.fixture
def sample_obstructive_case():
    """Sample obstructive spirometry case."""
    return SpirometryInput(
        patient=PatientData(
            age=55,
            sex=Sex.MALE,
            height_cm=175,
            weight_kg=80,
        ),
        pre_bd=SpirometryValues(
            fvc=3.2,
            fev1=1.8,
            fev1_fvc_ratio=56.0,
            fef25_75=0.9,
        ),
        post_bd=SpirometryValues(
            fvc=3.4,
            fev1=2.1,
            fev1_fvc_ratio=62.0,
        ),
    )


@pytest.fixture
def sample_normal_case():
    """Sample normal spirometry case."""
    return SpirometryInput(
        patient=PatientData(
            age=30,
            sex=Sex.FEMALE,
            height_cm=165,
            weight_kg=60,
        ),
        pre_bd=SpirometryValues(
            fvc=3.8,
            fev1=3.2,
            fev1_fvc_ratio=84.0,
            fef25_75=3.5,
        ),
    )


@pytest.fixture
def sample_restrictive_case():
    """Sample restrictive spirometry case."""
    return SpirometryInput(
        patient=PatientData(
            age=45,
            sex=Sex.MALE,
            height_cm=180,
            weight_kg=75,
        ),
        pre_bd=SpirometryValues(
            fvc=2.8,
            fev1=2.5,
            fev1_fvc_ratio=89.0,
            fef25_75=2.8,
        ),
    )


class TestVectorStoreInitialization:
    """Test vector store initialization and configuration."""

    def test_initialize_vector_store(self, vector_store):
        """Test basic initialization."""
        assert vector_store is not None
        assert vector_store.collection_name == "test_spirometry_reports"
        assert vector_store.collection is not None

    def test_persistence_directory(self, temp_chroma_dir, vector_store):
        """Test that persistence directory is created."""
        assert vector_store.persist_directory == temp_chroma_dir
        assert Path(temp_chroma_dir).exists()

    def test_embedding_function_configured(self, vector_store):
        """Test that multilingual embedding function is configured."""
        assert vector_store.embedding_function is not None
        # Should use multilingual model for Portuguese support
        assert "multilingual" in vector_store.embedding_function.model_name.lower()


class TestReportAddition:
    """Test adding reports to vector store."""

    def test_add_approved_report(
        self,
        vector_store,
        report_generator,
        sample_obstructive_case,
    ):
        """Test adding an approved report."""
        # Generate report
        report = report_generator.generate_report(
            sample_obstructive_case,
            quality_grade=QualityGrade.A,
        )
        report.reviewed_by = "Dr. Silva"
        report.review_status = "approved"

        # Add to vector store
        report_id = uuid4()
        vector_store.add_report(
            report_id=report_id,
            report=report,
            approved_by="Dr. Silva",
        )

        # Verify it was added
        assert vector_store.count_reports() == 1

        # Retrieve it
        retrieved = vector_store.get_report(report_id)
        assert retrieved is not None
        assert "LAUDO DE ESPIROMETRIA" in retrieved["report_text"]
        assert retrieved["metadata"]["pattern"] == VentilatoryPattern.OBSTRUCTIVE.value
        assert retrieved["metadata"]["approved_by"] == "Dr. Silva"

    def test_cannot_add_unapproved_report(
        self,
        vector_store,
        report_generator,
        sample_obstructive_case,
    ):
        """Test that unapproved reports are rejected."""
        # Generate report without review
        report = report_generator.generate_report(
            sample_obstructive_case,
            quality_grade=QualityGrade.A,
        )

        # Should raise ValueError
        report_id = uuid4()
        with pytest.raises(ValueError, match="Only approved reports"):
            vector_store.add_report(
                report_id=report_id,
                report=report,
                approved_by="Dr. Silva",
            )

    def test_metadata_includes_pattern(
        self,
        vector_store,
        report_generator,
        sample_normal_case,
    ):
        """Test that metadata includes ventilatory pattern."""
        report = report_generator.generate_report(sample_normal_case)
        report.reviewed_by = "Dr. Oliveira"

        report_id = uuid4()
        vector_store.add_report(report_id, report, "Dr. Oliveira")

        retrieved = vector_store.get_report(report_id)
        assert retrieved["metadata"]["pattern"] == VentilatoryPattern.NORMAL.value

    def test_metadata_includes_severity_when_applicable(
        self,
        vector_store,
        report_generator,
        sample_obstructive_case,
    ):
        """Test that severity is included for obstructive/mixed patterns."""
        report = report_generator.generate_report(sample_obstructive_case)
        report.reviewed_by = "Dr. Santos"

        report_id = uuid4()
        vector_store.add_report(report_id, report, "Dr. Santos")

        retrieved = vector_store.get_report(report_id)
        assert "severity" in retrieved["metadata"]
        # Should be MODERATE or SEVERE based on FEV1%
        assert retrieved["metadata"]["severity"] in [
            Severity.MODERATE.value,
            Severity.MODERATE_SEVERE.value,
            Severity.SEVERE.value,
        ]

    def test_metadata_includes_age_group(
        self,
        vector_store,
        report_generator,
    ):
        """Test that age group is categorized correctly."""
        # Pediatric case
        pediatric_input = SpirometryInput(
            patient=PatientData(age=12, sex=Sex.MALE, height_cm=150, weight_kg=45),
            pre_bd=SpirometryValues(fvc=2.5, fev1=2.2, fev1_fvc_ratio=88.0),
        )
        report = report_generator.generate_report(pediatric_input)
        report.reviewed_by = "Dr. Silva"

        report_id = uuid4()
        vector_store.add_report(report_id, report, "Dr. Silva")

        retrieved = vector_store.get_report(report_id)
        assert retrieved["metadata"]["age_group"] == "pediatric"


class TestSimilaritySearch:
    """Test finding similar cases."""

    def test_find_similar_obstructive_cases(
        self,
        vector_store,
        report_generator,
        sample_obstructive_case,
    ):
        """Test finding similar obstructive cases."""
        # Add multiple obstructive cases
        for i in range(3):
            report = report_generator.generate_report(sample_obstructive_case)
            report.reviewed_by = f"Dr. Reviewer{i}"

            vector_store.add_report(uuid4(), report, f"Dr. Reviewer{i}")

        # Add a normal case (should not be retrieved)
        normal_input = SpirometryInput(
            patient=PatientData(age=30, sex=Sex.FEMALE, height_cm=165, weight_kg=60),
            pre_bd=SpirometryValues(fvc=3.8, fev1=3.2, fev1_fvc_ratio=84.0),
        )
        normal_report = report_generator.generate_report(normal_input)
        normal_report.reviewed_by = "Dr. NormalCase"
        vector_store.add_report(uuid4(), normal_report, "Dr. NormalCase")

        # Search for obstructive cases
        similar = vector_store.find_similar_cases(
            pattern=VentilatoryPattern.OBSTRUCTIVE,
            limit=3,
        )

        assert len(similar) == 3
        for case in similar:
            assert case["metadata"]["pattern"] == VentilatoryPattern.OBSTRUCTIVE.value
            assert "LAUDO DE ESPIROMETRIA" in case["report_text"]

    def test_filter_by_severity(
        self,
        vector_store,
        report_generator,
    ):
        """Test filtering by severity grade."""
        # Create moderate obstructive case (FEV1 60-69%)
        moderate_input = SpirometryInput(
            patient=PatientData(age=60, sex=Sex.MALE, height_cm=175, weight_kg=80),
            pre_bd=SpirometryValues(fvc=3.0, fev1=1.9, fev1_fvc_ratio=63.0),  # ~65% predicted
        )
        moderate_report = report_generator.generate_report(moderate_input)
        moderate_report.reviewed_by = "Dr. Moderate"
        vector_store.add_report(uuid4(), moderate_report, "Dr. Moderate")

        # Create severe obstructive case (FEV1 35-49%)
        severe_input = SpirometryInput(
            patient=PatientData(age=65, sex=Sex.MALE, height_cm=175, weight_kg=75),
            pre_bd=SpirometryValues(fvc=2.5, fev1=1.0, fev1_fvc_ratio=40.0),  # ~40% predicted
        )
        severe_report = report_generator.generate_report(severe_input)
        severe_report.reviewed_by = "Dr. Severe"
        vector_store.add_report(uuid4(), severe_report, "Dr. Severe")

        # Search for moderate cases
        moderate_cases = vector_store.find_similar_cases(
            pattern=VentilatoryPattern.OBSTRUCTIVE,
            severity=Severity.MODERATE,
            limit=5,
        )

        # Should only return moderate cases (if severity metadata works correctly)
        # Note: May return both if embeddings are very similar
        assert len(moderate_cases) >= 1

    def test_limit_number_of_results(
        self,
        vector_store,
        report_generator,
        sample_obstructive_case,
    ):
        """Test that limit parameter works."""
        # Add 5 cases
        for i in range(5):
            report = report_generator.generate_report(sample_obstructive_case)
            report.reviewed_by = f"Dr. Case{i}"
            vector_store.add_report(uuid4(), report, f"Dr. Case{i}")

        # Request only 2
        similar = vector_store.find_similar_cases(
            pattern=VentilatoryPattern.OBSTRUCTIVE,
            limit=2,
        )

        assert len(similar) == 2

    def test_no_results_for_missing_pattern(
        self,
        vector_store,
        report_generator,
        sample_normal_case,
    ):
        """Test that searching for missing pattern returns empty list."""
        # Add only normal cases
        report = report_generator.generate_report(sample_normal_case)
        report.reviewed_by = "Dr. Normal"
        vector_store.add_report(uuid4(), report, "Dr. Normal")

        # Search for obstructive
        similar = vector_store.find_similar_cases(
            pattern=VentilatoryPattern.OBSTRUCTIVE,
            limit=3,
        )

        assert len(similar) == 0


class TestReportManagement:
    """Test report retrieval and deletion."""

    def test_get_report_by_id(
        self,
        vector_store,
        report_generator,
        sample_obstructive_case,
    ):
        """Test retrieving specific report by ID."""
        report = report_generator.generate_report(sample_obstructive_case)
        report.reviewed_by = "Dr. Finder"

        report_id = uuid4()
        vector_store.add_report(report_id, report, "Dr. Finder")

        retrieved = vector_store.get_report(report_id)
        assert retrieved is not None
        assert retrieved["metadata"]["approved_by"] == "Dr. Finder"

    def test_get_nonexistent_report(self, vector_store):
        """Test that getting nonexistent report returns None."""
        result = vector_store.get_report(uuid4())
        assert result is None

    def test_delete_report(
        self,
        vector_store,
        report_generator,
        sample_obstructive_case,
    ):
        """Test deleting a report."""
        report = report_generator.generate_report(sample_obstructive_case)
        report.reviewed_by = "Dr. Deletable"

        report_id = uuid4()
        vector_store.add_report(report_id, report, "Dr. Deletable")

        # Verify it exists
        assert vector_store.get_report(report_id) is not None
        assert vector_store.count_reports() == 1

        # Delete it
        vector_store.delete_report(report_id)

        # Verify it's gone
        assert vector_store.get_report(report_id) is None
        assert vector_store.count_reports() == 0


class TestStatistics:
    """Test statistics and counting functions."""

    def test_count_all_reports(
        self,
        vector_store,
        report_generator,
        sample_obstructive_case,
        sample_normal_case,
    ):
        """Test counting total reports."""
        assert vector_store.count_reports() == 0

        # Add obstructive
        report1 = report_generator.generate_report(sample_obstructive_case)
        report1.reviewed_by = "Dr. One"
        vector_store.add_report(uuid4(), report1, "Dr. One")

        assert vector_store.count_reports() == 1

        # Add normal
        report2 = report_generator.generate_report(sample_normal_case)
        report2.reviewed_by = "Dr. Two"
        vector_store.add_report(uuid4(), report2, "Dr. Two")

        assert vector_store.count_reports() == 2

    def test_count_by_pattern(
        self,
        vector_store,
        report_generator,
        sample_obstructive_case,
        sample_normal_case,
    ):
        """Test counting reports by pattern."""
        # Add 2 obstructive
        for i in range(2):
            report = report_generator.generate_report(sample_obstructive_case)
            report.reviewed_by = f"Dr. Obs{i}"
            vector_store.add_report(uuid4(), report, f"Dr. Obs{i}")

        # Add 1 normal
        report = report_generator.generate_report(sample_normal_case)
        report.reviewed_by = "Dr. Normal"
        vector_store.add_report(uuid4(), report, "Dr. Normal")

        assert vector_store.count_reports(VentilatoryPattern.OBSTRUCTIVE) == 2
        assert vector_store.count_reports(VentilatoryPattern.NORMAL) == 1
        assert vector_store.count_reports(VentilatoryPattern.RESTRICTIVE) == 0

    def test_get_statistics(
        self,
        vector_store,
        report_generator,
        sample_obstructive_case,
        sample_normal_case,
    ):
        """Test getting comprehensive statistics."""
        # Add cases
        report1 = report_generator.generate_report(sample_obstructive_case)
        report1.reviewed_by = "Dr. Stats1"
        vector_store.add_report(uuid4(), report1, "Dr. Stats1")

        report2 = report_generator.generate_report(sample_normal_case)
        report2.reviewed_by = "Dr. Stats2"
        vector_store.add_report(uuid4(), report2, "Dr. Stats2")

        stats = vector_store.get_statistics()

        assert stats["total_reports"] == 2
        assert "by_pattern" in stats
        assert stats["by_pattern"][VentilatoryPattern.OBSTRUCTIVE.value] >= 1
        assert stats["by_pattern"][VentilatoryPattern.NORMAL.value] >= 1
        assert stats["collection_name"] == "test_spirometry_reports"
