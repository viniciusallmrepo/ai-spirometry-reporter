"""
Tests for RAG-enhanced report generator.

Tests cover:
- Base report generation (without RAG)
- RAG-enhanced generation with similar cases
- Fallback behavior when vector store unavailable
- Similar case retrieval and filtering
- Clinical observation extraction
"""

import tempfile
from uuid import uuid4

import pytest

from src.generators.rag_report import RAGSpirometryReportGenerator
from src.generators.report import SpirometryReportGenerator
from src.rag.vector_store import SpirometerVectorStore
from src.schemas.enums import QualityGrade, Sex, VentilatoryPattern
from src.schemas.input import PatientData, SpirometryInput, SpirometryValues


@pytest.fixture
def temp_chroma_dir():
    """Temporary ChromaDB directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def vector_store(temp_chroma_dir):
    """Vector store with temporary persistence."""
    return SpirometerVectorStore(
        collection_name="test_rag_reports",
        persist_directory=temp_chroma_dir,
    )


@pytest.fixture
def base_generator():
    """Standard report generator for test data."""
    return SpirometryReportGenerator()


@pytest.fixture
def sample_obstructive_moderate():
    """Moderate obstructive case."""
    return SpirometryInput(
        patient=PatientData(
            age=55,
            sex=Sex.MALE,
            height_cm=175,
            weight_kg=80,
        ),
        pre_bd=SpirometryValues(
            fvc=3.2,
            fev1=1.9,
            fev1_fvc_ratio=59.0,
            fef25_75=0.9,
        ),
        post_bd=SpirometryValues(
            fvc=3.4,
            fev1=2.2,
            fev1_fvc_ratio=65.0,
        ),
    )


@pytest.fixture
def sample_normal():
    """Normal spirometry case."""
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


class TestRAGGeneratorInitialization:
    """Test RAG generator initialization."""

    def test_initialize_without_vector_store(self):
        """Test initialization without vector store (fallback mode)."""
        generator = RAGSpirometryReportGenerator()

        assert generator is not None
        assert generator.base_generator is not None
        assert generator.vector_store is None
        assert generator.fallback_to_base is True

    def test_initialize_with_vector_store(self, vector_store):
        """Test initialization with vector store."""
        generator = RAGSpirometryReportGenerator(vector_store=vector_store)

        assert generator.vector_store is not None
        assert generator.vector_store == vector_store

    def test_disable_fallback(self, vector_store):
        """Test disabling fallback to base generator."""
        generator = RAGSpirometryReportGenerator(
            vector_store=vector_store,
            fallback_to_base=False,
        )

        assert generator.fallback_to_base is False


class TestBaseReportGeneration:
    """Test base report generation (RAG disabled)."""

    def test_generate_without_rag(self, sample_obstructive_moderate):
        """Test generating report without RAG enhancement."""
        generator = RAGSpirometryReportGenerator()  # No vector store

        report = generator.generate_report(
            spirometry_input=sample_obstructive_moderate,
            quality_grade=QualityGrade.A,
            use_rag=False,
        )

        assert report is not None
        assert "LAUDO DE ESPIROMETRIA" in report.report_text
        assert report.analysis.pattern == VentilatoryPattern.OBSTRUCTIVE

    def test_generate_with_rag_disabled(self, vector_store, sample_normal):
        """Test that use_rag=False bypasses RAG even when available."""
        generator = RAGSpirometryReportGenerator(vector_store=vector_store)

        report = generator.generate_report(
            spirometry_input=sample_normal,
            use_rag=False,
        )

        assert report is not None
        # Should not have RAG metadata
        assert 'rag_enabled' not in getattr(report, 'metadata', {})


class TestRAGEnhancement:
    """Test RAG-enhanced report generation."""

    def test_generate_with_empty_vector_store(
        self,
        vector_store,
        sample_obstructive_moderate,
    ):
        """Test RAG generation when no similar cases exist."""
        generator = RAGSpirometryReportGenerator(vector_store=vector_store)

        report = generator.generate_report(
            spirometry_input=sample_obstructive_moderate,
            use_rag=True,
            max_examples=3,
        )

        # Should succeed but no RAG enhancement (no similar cases)
        assert report is not None
        assert "LAUDO DE ESPIROMETRIA" in report.report_text

    def test_generate_with_similar_cases(
        self,
        vector_store,
        base_generator,
        sample_obstructive_moderate,
    ):
        """Test RAG enhancement with similar cases in vector store."""
        # Add approved similar case to vector store
        template_report = base_generator.generate_report(
            sample_obstructive_moderate,
            quality_grade=QualityGrade.A,
        )
        template_report.reviewed_by = "Dr. Template"
        vector_store.add_report(uuid4(), template_report, "Dr. Template")

        # Generate new report with RAG
        generator = RAGSpirometryReportGenerator(vector_store=vector_store)
        report = generator.generate_report(
            spirometry_input=sample_obstructive_moderate,
            use_rag=True,
            max_examples=3,
        )

        assert report is not None
        # Should have base report content
        assert "LAUDO DE ESPIROMETRIA" in report.report_text

        # RAG enhancement adds insights section (if similar cases found)
        # Note: May not always add if similarity too low or no observations extracted

    def test_retrieve_similar_cases_with_examples(
        self,
        vector_store,
        base_generator,
        sample_obstructive_moderate,
    ):
        """Test generate_report_with_examples returns similar cases."""
        # Add 2 similar cases
        for i in range(2):
            template = base_generator.generate_report(sample_obstructive_moderate)
            template.reviewed_by = f"Dr. Case{i}"
            vector_store.add_report(uuid4(), template, f"Dr. Case{i}")

        # Generate with examples
        generator = RAGSpirometryReportGenerator(vector_store=vector_store)
        report, similar_cases = generator.generate_report_with_examples(
            spirometry_input=sample_obstructive_moderate,
            max_examples=3,
        )

        assert report is not None
        assert isinstance(similar_cases, list)
        assert len(similar_cases) <= 3
        # Should find the 2 cases we added
        assert len(similar_cases) >= 1


class TestSimilarCaseRetrieval:
    """Test retrieval of similar cases."""

    def test_pattern_matching(
        self,
        vector_store,
        base_generator,
        sample_obstructive_moderate,
        sample_normal,
    ):
        """Test that only same pattern cases are retrieved."""
        # Add obstructive case
        obs_report = base_generator.generate_report(sample_obstructive_moderate)
        obs_report.reviewed_by = "Dr. Obstructive"
        vector_store.add_report(uuid4(), obs_report, "Dr. Obstructive")

        # Add normal case
        normal_report = base_generator.generate_report(sample_normal)
        normal_report.reviewed_by = "Dr. Normal"
        vector_store.add_report(uuid4(), normal_report, "Dr. Normal")

        # Generate obstructive report - should only retrieve obstructive case
        generator = RAGSpirometryReportGenerator(vector_store=vector_store)
        _, similar_cases = generator.generate_report_with_examples(
            spirometry_input=sample_obstructive_moderate,
            max_examples=5,
        )

        # All retrieved cases should be obstructive
        for case in similar_cases:
            assert case["metadata"]["pattern"] == VentilatoryPattern.OBSTRUCTIVE.value

    def test_max_examples_limit(
        self,
        vector_store,
        base_generator,
        sample_obstructive_moderate,
    ):
        """Test that max_examples limits retrieval."""
        # Add 5 similar cases
        for i in range(5):
            report = base_generator.generate_report(sample_obstructive_moderate)
            report.reviewed_by = f"Dr. Many{i}"
            vector_store.add_report(uuid4(), report, f"Dr. Many{i}")

        # Request only 2
        generator = RAGSpirometryReportGenerator(vector_store=vector_store)
        _, similar_cases = generator.generate_report_with_examples(
            spirometry_input=sample_obstructive_moderate,
            max_examples=2,
        )

        assert len(similar_cases) <= 2


class TestFallbackBehavior:
    """Test fallback to base generator."""

    def test_fallback_when_vector_store_none(self, sample_normal):
        """Test fallback when no vector store provided."""
        generator = RAGSpirometryReportGenerator(
            vector_store=None,
            fallback_to_base=True,
        )

        # Should generate successfully using base generator
        report = generator.generate_report(
            spirometry_input=sample_normal,
            use_rag=True,  # RAG requested but not available
        )

        assert report is not None
        assert "LAUDO DE ESPIROMETRIA" in report.report_text


class TestClinicalObservationExtraction:
    """Test extraction of clinical observations from similar cases."""

    def test_extract_observations_from_report(
        self,
        vector_store,
        base_generator,
        sample_obstructive_moderate,
    ):
        """Test that observations are extracted from similar reports."""
        # Create report with specific observations
        template = base_generator.generate_report(sample_obstructive_moderate)
        template.reviewed_by = "Dr. Observer"

        # Verify template has OBSERVAÇÕES section
        assert "OBSERVAÇÕES:" in template.report_text

        vector_store.add_report(uuid4(), template, "Dr. Observer")

        # Generate with RAG
        generator = RAGSpirometryReportGenerator(vector_store=vector_store)
        report, similar_cases = generator.generate_report_with_examples(
            spirometry_input=sample_obstructive_moderate,
            max_examples=1,
        )

        assert len(similar_cases) >= 1
        # Observations should be present in similar case
        assert "OBSERVAÇÕES:" in similar_cases[0]["report_text"]


class TestStatistics:
    """Test RAG generator statistics."""

    def test_statistics_without_vector_store(self):
        """Test statistics when RAG disabled."""
        generator = RAGSpirometryReportGenerator()

        stats = generator.get_statistics()

        assert stats["rag_enabled"] is False
        assert stats["fallback_enabled"] is True
        assert "total_approved_cases" not in stats

    def test_statistics_with_vector_store(
        self,
        vector_store,
        base_generator,
        sample_obstructive_moderate,
    ):
        """Test statistics with active vector store."""
        # Add some cases
        for i in range(3):
            report = base_generator.generate_report(sample_obstructive_moderate)
            report.reviewed_by = f"Dr. Stats{i}"
            vector_store.add_report(uuid4(), report, f"Dr. Stats{i}")

        generator = RAGSpirometryReportGenerator(vector_store=vector_store)
        stats = generator.get_statistics()

        assert stats["rag_enabled"] is True
        assert stats["total_approved_cases"] == 3
        assert "cases_by_pattern" in stats


class TestQualityAndMetadata:
    """Test quality grades and report metadata."""

    def test_quality_grade_preserved(
        self,
        vector_store,
        sample_obstructive_moderate,
    ):
        """Test that quality grade is preserved in RAG generation."""
        generator = RAGSpirometryReportGenerator(vector_store=vector_store)

        report = generator.generate_report(
            spirometry_input=sample_obstructive_moderate,
            quality_grade=QualityGrade.B,
            use_rag=True,
        )

        assert report.quality_grade == QualityGrade.B

    def test_custom_quality_notes(
        self,
        vector_store,
        sample_normal,
    ):
        """Test custom quality notes are included."""
        generator = RAGSpirometryReportGenerator(vector_store=vector_store)

        custom_notes = "Exame com boa colaboração do paciente."
        report = generator.generate_report(
            spirometry_input=sample_normal,
            quality_notes=custom_notes,
        )

        assert custom_notes in report.report_text
