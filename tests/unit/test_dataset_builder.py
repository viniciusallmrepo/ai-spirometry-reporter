"""
Tests for fine-tuning dataset builder.

Tests cover:
- Dataset export to JSONL
- Multiple output formats (OpenAI, Anthropic, generic)
- Filtering by pattern, quality grade
- Train/validation splits
- Statistics generation
"""

import json
import tempfile
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import ExamModel as Exam, PatientModel as Patient, ReportModel as Report
from src.schemas.enums import Sex, VentilatoryPattern
from src.training.dataset_builder import FineTuningDatasetBuilder


@pytest.fixture
async def db_with_approved_reports(async_db_session: AsyncSession):
    """Create database with approved reports for testing."""
    # Create patient
    patient = Patient(
        id=uuid4(),
        name="Test Patient",
        age=55,
        sex=Sex.MALE.value,
        height_cm=175,
        weight_kg=80,
    )
    async_db_session.add(patient)

    # Create exam
    exam = Exam(
        id=uuid4(),
        patient_id=patient.id,
        exam_date="2026-01-15",
        fvc_pre=3.2,
        fev1_pre=1.9,
        fev1_fvc_ratio_pre=59.0,
        fef25_75_pre=0.9,
        fvc_post=3.4,
        fev1_post=2.2,
        fev1_fvc_ratio_post=65.0,
    )
    async_db_session.add(exam)

    # Create approved report
    report = Report(
        id=uuid4(),
        exam_id=exam.id,
        report_text="LAUDO DE ESPIROMETRIA\n\nPadrão obstrutivo moderado...",
        pattern=VentilatoryPattern.OBSTRUCTIVE.value,
        severity="MODERATE",
        quality_grade="A",
        reviewed_by="Dr. Silva",
        reviewed_at="2026-01-16T10:00:00",
    )
    async_db_session.add(report)

    await async_db_session.commit()

    return async_db_session


class TestDatasetBuilder:
    """Test dataset builder initialization."""

    @pytest.mark.asyncio
    async def test_initialize_builder(self, async_db_session):
        """Test builder initialization."""
        builder = FineTuningDatasetBuilder(async_db_session)

        assert builder is not None
        assert builder.db == async_db_session


class TestReportFetching:
    """Test fetching approved reports."""

    @pytest.mark.asyncio
    async def test_fetch_approved_reports(self, db_with_approved_reports):
        """Test fetching approved reports."""
        builder = FineTuningDatasetBuilder(db_with_approved_reports)

        reports = await builder._fetch_approved_reports()

        assert len(reports) > 0
        assert all(r.reviewed_by is not None for r in reports)

    @pytest.mark.asyncio
    async def test_filter_by_pattern(self, db_with_approved_reports):
        """Test filtering by ventilatory pattern."""
        builder = FineTuningDatasetBuilder(db_with_approved_reports)

        # Filter for obstructive
        reports = await builder._fetch_approved_reports(
            pattern=VentilatoryPattern.OBSTRUCTIVE
        )

        assert len(reports) > 0
        assert all(r.pattern == VentilatoryPattern.OBSTRUCTIVE.value for r in reports)

    @pytest.mark.asyncio
    async def test_filter_by_quality_grade(self, db_with_approved_reports):
        """Test filtering by quality grade."""
        builder = FineTuningDatasetBuilder(db_with_approved_reports)

        # Get reports with quality >= B
        reports = await builder._fetch_approved_reports(min_quality_grade="B")

        assert len(reports) > 0
        # All should be A or B (better than C)
        assert all(r.quality_grade in ["A", "B"] for r in reports)


class TestFormatGeneration:
    """Test different export formats."""

    @pytest.mark.asyncio
    async def test_openai_format(self, db_with_approved_reports):
        """Test OpenAI chat completion format."""
        builder = FineTuningDatasetBuilder(db_with_approved_reports)
        reports = await builder._fetch_approved_reports(limit=1)
        report = reports[0]

        example = builder._create_openai_format(report)

        assert "messages" in example
        assert len(example["messages"]) == 3
        assert example["messages"][0]["role"] == "system"
        assert example["messages"][1]["role"] == "user"
        assert example["messages"][2]["role"] == "assistant"
        assert "pneumologista" in example["messages"][0]["content"].lower()

    @pytest.mark.asyncio
    async def test_anthropic_format(self, db_with_approved_reports):
        """Test Anthropic format."""
        builder = FineTuningDatasetBuilder(db_with_approved_reports)
        reports = await builder._fetch_approved_reports(limit=1)
        report = reports[0]

        example = builder._create_anthropic_format(report)

        assert "prompt" in example
        assert "completion" in example
        assert "Human:" in example["prompt"]
        assert "Assistant:" in example["prompt"]

    @pytest.mark.asyncio
    async def test_generic_format(self, db_with_approved_reports):
        """Test generic input-output format."""
        builder = FineTuningDatasetBuilder(db_with_approved_reports)
        reports = await builder._fetch_approved_reports(limit=1)
        report = reports[0]

        example = builder._create_generic_format(report)

        assert "input" in example
        assert "output" in example
        assert "metadata" in example
        assert example["input"]["patient"]["age"] == 55
        assert example["metadata"]["pattern"] == VentilatoryPattern.OBSTRUCTIVE.value


class TestExport:
    """Test export functionality."""

    @pytest.mark.asyncio
    async def test_export_to_jsonl(self, db_with_approved_reports):
        """Test exporting to JSONL file."""
        builder = FineTuningDatasetBuilder(db_with_approved_reports)

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "training.jsonl"

            count = await builder.export_approved_reports(
                output_path=output_path,
                format="openai",
            )

            assert count > 0
            assert output_path.exists()

            # Verify JSONL format
            with output_path.open("r") as f:
                lines = f.readlines()
                assert len(lines) == count

                # Each line should be valid JSON
                for line in lines:
                    data = json.loads(line)
                    assert "messages" in data

    @pytest.mark.asyncio
    async def test_export_by_pattern(self, db_with_approved_reports):
        """Test exporting specific pattern."""
        builder = FineTuningDatasetBuilder(db_with_approved_reports)

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "obstructive.jsonl"

            count = await builder.export_by_pattern(
                pattern=VentilatoryPattern.OBSTRUCTIVE,
                output_path=output_path,
            )

            assert count > 0
            assert output_path.exists()


class TestTrainValSplit:
    """Test train/validation split."""

    @pytest.mark.asyncio
    async def test_create_split(self, db_with_approved_reports):
        """Test creating train/val split."""
        builder = FineTuningDatasetBuilder(db_with_approved_reports)

        with tempfile.TemporaryDirectory() as tmpdir:
            train_path = Path(tmpdir) / "train.jsonl"
            val_path = Path(tmpdir) / "val.jsonl"

            train_count, val_count = await builder.create_train_val_split(
                train_path=train_path,
                val_path=val_path,
                val_ratio=0.2,
            )

            assert train_path.exists()
            assert val_path.exists()
            assert train_count + val_count > 0

            # Verify files are valid JSONL
            with train_path.open("r") as f:
                train_lines = f.readlines()
                assert len(train_lines) == train_count

            with val_path.open("r") as f:
                val_lines = f.readlines()
                assert len(val_lines) == val_count


class TestStatistics:
    """Test statistics generation."""

    @pytest.mark.asyncio
    async def test_get_statistics(self, db_with_approved_reports):
        """Test getting export statistics."""
        builder = FineTuningDatasetBuilder(db_with_approved_reports)

        stats = await builder.get_export_statistics()

        assert "total_approved_reports" in stats
        assert "by_pattern" in stats
        assert "by_quality_grade" in stats
        assert "by_severity" in stats
        assert stats["total_approved_reports"] > 0
