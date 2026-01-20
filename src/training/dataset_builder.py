"""
Fine-tuning dataset builder for continuous learning.

Exports approved spirometry reports to JSONL format for LLM fine-tuning.
Supports OpenAI, Anthropic, and custom training formats.

This enables the system to continuously improve by learning from
physician-approved reports.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.database.models import ExamModel as Exam, PatientModel as Patient, ReportModel as Report
from src.schemas.enums import VentilatoryPattern


class FineTuningDatasetBuilder:
    """
    Builder for fine-tuning datasets from approved reports.

    Exports physician-approved spirometry reports to JSONL format
    for training language models to generate better medical reports.

    Supports multiple output formats:
    - OpenAI: Chat completion format for GPT fine-tuning
    - Anthropic: Claude fine-tuning format
    - Generic: Simple input-output pairs

    Usage:
        builder = FineTuningDatasetBuilder(db_session)

        # Export all approved reports
        await builder.export_approved_reports(
            output_path="training_data.jsonl",
            format="openai",
            min_quality_grade="B"
        )

        # Export specific patterns
        await builder.export_by_pattern(
            pattern=VentilatoryPattern.OBSTRUCTIVE,
            output_path="obstructive_cases.jsonl"
        )
    """

    def __init__(self, db: AsyncSession):
        """
        Initialize dataset builder.

        Args:
            db: Async SQLAlchemy database session
        """
        self.db = db

    async def _fetch_approved_reports(
        self,
        pattern: VentilatoryPattern | None = None,
        min_quality_grade: str | None = None,
        limit: int | None = None,
    ) -> list[Report]:
        """
        Fetch approved reports from database.

        Args:
            pattern: Filter by ventilatory pattern (optional)
            min_quality_grade: Minimum quality grade (A, B, C, etc.)
            limit: Maximum number of reports to fetch

        Returns:
            List of approved Report models with relationships loaded
        """
        # Build query
        query = (
            select(Report)
            .options(
                selectinload(Report.exam).selectinload(Exam.patient)
            )
            .where(Report.reviewed_by.isnot(None))  # Only approved
            .order_by(Report.reviewed_at.desc())
        )

        # Filter by pattern if specified
        if pattern:
            query = query.where(Report.pattern == pattern.value)

        # Filter by quality grade if specified
        if min_quality_grade:
            # Quality grades: A > B > C > D > E > F
            acceptable_grades = self._get_acceptable_grades(min_quality_grade)
            query = query.where(Report.quality_grade.in_(acceptable_grades))

        # Apply limit
        if limit:
            query = query.limit(limit)

        # Execute query
        result = await self.db.execute(query)
        reports = result.scalars().all()

        return list(reports)

    def _get_acceptable_grades(self, min_grade: str) -> list[str]:
        """
        Get list of acceptable quality grades.

        Args:
            min_grade: Minimum acceptable grade

        Returns:
            List of grades >= min_grade
        """
        grade_order = ["A", "B", "C", "D", "E", "F"]
        if min_grade not in grade_order:
            return grade_order

        min_index = grade_order.index(min_grade)
        return grade_order[:min_index + 1]

    def _format_input_data(self, report: Report) -> dict[str, Any]:
        """
        Format spirometry data as model input.

        Creates structured input dict with patient demographics
        and spirometry measurements.

        Args:
            report: Report model with loaded exam/patient relationships

        Returns:
            Formatted input dictionary
        """
        exam = report.exam
        patient = exam.patient if exam else None

        input_data = {
            "patient": {
                "age": patient.age if patient else None,
                "sex": patient.sex if patient else None,
                "height_cm": patient.height_cm if patient else None,
                "weight_kg": patient.weight_kg if patient else None,
            },
            "spirometry": {
                "fvc": exam.fvc_pre if exam else None,
                "fev1": exam.fev1_pre if exam else None,
                "fev1_fvc_ratio": exam.fev1_fvc_ratio_pre if exam else None,
                "fef25_75": exam.fef25_75_pre if exam else None,
            },
            "post_bd": None,
        }

        # Add post-BD values if available
        if exam and exam.fvc_post:
            input_data["post_bd"] = {
                "fvc": exam.fvc_post,
                "fev1": exam.fev1_post,
                "fev1_fvc_ratio": exam.fev1_fvc_ratio_post,
            }

        return input_data

    def _create_openai_format(
        self,
        report: Report,
        system_prompt: str | None = None,
    ) -> dict[str, Any]:
        """
        Create OpenAI chat completion format.

        Format:
        {
            "messages": [
                {"role": "system", "content": "..."},
                {"role": "user", "content": "..."},
                {"role": "assistant", "content": "..."}
            ]
        }

        Args:
            report: Report model
            system_prompt: Custom system prompt (optional)

        Returns:
            OpenAI-formatted training example
        """
        if not system_prompt:
            system_prompt = (
                "Você é um pneumologista experiente gerando laudos de espirometria "
                "seguindo as diretrizes ATS/ERS 2022 e equações GLI-2012. "
                "Gere laudos claros, precisos e clinicamente úteis em português brasileiro."
            )

        # Format input as user message
        input_data = self._format_input_data(report)
        user_message = (
            f"Gere um laudo de espirometria para:\n"
            f"Paciente: {input_data['patient']['age']} anos, "
            f"sexo {input_data['patient']['sex']}, "
            f"altura {input_data['patient']['height_cm']}cm\n"
            f"Espirometria: CVF={input_data['spirometry']['fvc']:.2f}L, "
            f"VEF1={input_data['spirometry']['fev1']:.2f}L, "
            f"Relação={input_data['spirometry']['fev1_fvc_ratio']:.1f}%"
        )

        if input_data["post_bd"]:
            user_message += (
                f"\nPós-BD: CVF={input_data['post_bd']['fvc']:.2f}L, "
                f"VEF1={input_data['post_bd']['fev1']:.2f}L"
            )

        # Assistant response is the approved report
        assistant_message = report.report_text

        return {
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
                {"role": "assistant", "content": assistant_message},
            ]
        }

    def _create_anthropic_format(
        self,
        report: Report,
    ) -> dict[str, Any]:
        """
        Create Anthropic Claude fine-tuning format.

        Format:
        {
            "prompt": "Human: ...\n\nAssistant:",
            "completion": " ..."
        }

        Args:
            report: Report model

        Returns:
            Anthropic-formatted training example
        """
        input_data = self._format_input_data(report)

        prompt = (
            "Human: Você é um pneumologista experiente. "
            "Gere um laudo de espirometria seguindo ATS/ERS 2022.\n\n"
            f"Dados do paciente:\n"
            f"- Idade: {input_data['patient']['age']} anos\n"
            f"- Sexo: {input_data['patient']['sex']}\n"
            f"- Altura: {input_data['patient']['height_cm']} cm\n\n"
            f"Espirometria pré-BD:\n"
            f"- CVF: {input_data['spirometry']['fvc']:.2f} L\n"
            f"- VEF1: {input_data['spirometry']['fev1']:.2f} L\n"
            f"- VEF1/CVF: {input_data['spirometry']['fev1_fvc_ratio']:.1f}%\n"
        )

        if input_data["post_bd"]:
            prompt += (
                f"\nEspirometria pós-BD:\n"
                f"- CVF: {input_data['post_bd']['fvc']:.2f} L\n"
                f"- VEF1: {input_data['post_bd']['fev1']:.2f} L\n"
            )

        prompt += "\n\nAssistant:"

        return {
            "prompt": prompt,
            "completion": f" {report.report_text}",
        }

    def _create_generic_format(
        self,
        report: Report,
    ) -> dict[str, Any]:
        """
        Create generic input-output format.

        Simple format for custom training pipelines.

        Args:
            report: Report model

        Returns:
            Generic training example
        """
        input_data = self._format_input_data(report)

        return {
            "input": input_data,
            "output": report.report_text,
            "metadata": {
                "report_id": str(report.id),
                "pattern": report.pattern,
                "severity": report.severity,
                "quality_grade": report.quality_grade,
                "reviewed_by": report.reviewed_by,
                "reviewed_at": report.reviewed_at.isoformat() if report.reviewed_at else None,
            },
        }

    async def export_approved_reports(
        self,
        output_path: str | Path,
        format: Literal["openai", "anthropic", "generic"] = "openai",
        pattern: VentilatoryPattern | None = None,
        min_quality_grade: str = "C",
        limit: int | None = None,
        system_prompt: str | None = None,
    ) -> int:
        """
        Export approved reports to JSONL file for fine-tuning.

        Args:
            output_path: Path to output JSONL file
            format: Output format (openai, anthropic, generic)
            pattern: Filter by ventilatory pattern (optional)
            min_quality_grade: Minimum quality grade (default: C)
            limit: Maximum number of reports to export
            system_prompt: Custom system prompt for OpenAI format

        Returns:
            Number of reports exported

        Example JSONL output (OpenAI format):
            {"messages": [{"role": "system", ...}, {"role": "user", ...}, {"role": "assistant", ...}]}
            {"messages": [{"role": "system", ...}, {"role": "user", ...}, {"role": "assistant", ...}]}
        """
        # Fetch approved reports
        reports = await self._fetch_approved_reports(
            pattern=pattern,
            min_quality_grade=min_quality_grade,
            limit=limit,
        )

        # Convert to specified format and write to file
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        count = 0
        with output_path.open("w", encoding="utf-8") as f:
            for report in reports:
                # Format based on target
                if format == "openai":
                    example = self._create_openai_format(report, system_prompt)
                elif format == "anthropic":
                    example = self._create_anthropic_format(report)
                else:  # generic
                    example = self._create_generic_format(report)

                # Write as JSONL (one JSON object per line)
                f.write(json.dumps(example, ensure_ascii=False) + "\n")
                count += 1

        return count

    async def export_by_pattern(
        self,
        pattern: VentilatoryPattern,
        output_path: str | Path,
        format: Literal["openai", "anthropic", "generic"] = "openai",
        min_quality_grade: str = "C",
    ) -> int:
        """
        Export reports for a specific ventilatory pattern.

        Useful for creating pattern-specific fine-tuning datasets.

        Args:
            pattern: Ventilatory pattern to export
            output_path: Path to output JSONL file
            format: Output format
            min_quality_grade: Minimum quality grade

        Returns:
            Number of reports exported
        """
        return await self.export_approved_reports(
            output_path=output_path,
            format=format,
            pattern=pattern,
            min_quality_grade=min_quality_grade,
        )

    async def get_export_statistics(
        self,
        min_quality_grade: str = "C",
    ) -> dict[str, Any]:
        """
        Get statistics about available training data.

        Args:
            min_quality_grade: Minimum quality grade to include

        Returns:
            Statistics dictionary with counts by pattern, quality, etc.
        """
        # Fetch all approved reports
        reports = await self._fetch_approved_reports(
            min_quality_grade=min_quality_grade
        )

        # Count by pattern
        pattern_counts: dict[str, int] = {}
        for report in reports:
            pattern = report.pattern or "UNKNOWN"
            pattern_counts[pattern] = pattern_counts.get(pattern, 0) + 1

        # Count by quality grade
        quality_counts: dict[str, int] = {}
        for report in reports:
            grade = report.quality_grade or "UNKNOWN"
            quality_counts[grade] = quality_counts.get(grade, 0) + 1

        # Count by severity (for obstructive/mixed)
        severity_counts: dict[str, int] = {}
        for report in reports:
            if report.severity:
                severity_counts[report.severity] = severity_counts.get(report.severity, 0) + 1

        return {
            "total_approved_reports": len(reports),
            "by_pattern": pattern_counts,
            "by_quality_grade": quality_counts,
            "by_severity": severity_counts,
            "min_quality_grade": min_quality_grade,
            "timestamp": datetime.utcnow().isoformat(),
        }

    async def create_train_val_split(
        self,
        train_path: str | Path,
        val_path: str | Path,
        val_ratio: float = 0.2,
        format: Literal["openai", "anthropic", "generic"] = "openai",
        min_quality_grade: str = "C",
        random_seed: int = 42,
    ) -> tuple[int, int]:
        """
        Create train/validation split for fine-tuning.

        Args:
            train_path: Path to training JSONL file
            val_path: Path to validation JSONL file
            val_ratio: Fraction of data to use for validation (default: 0.2)
            format: Output format
            min_quality_grade: Minimum quality grade
            random_seed: Random seed for reproducible splits

        Returns:
            Tuple of (train_count, val_count)
        """
        import random

        # Fetch all approved reports
        reports = await self._fetch_approved_reports(
            min_quality_grade=min_quality_grade
        )

        # Shuffle with seed for reproducibility
        random.seed(random_seed)
        shuffled_reports = list(reports)
        random.shuffle(shuffled_reports)

        # Split
        val_size = int(len(shuffled_reports) * val_ratio)
        val_reports = shuffled_reports[:val_size]
        train_reports = shuffled_reports[val_size:]

        # Write training set
        train_path = Path(train_path)
        train_path.parent.mkdir(parents=True, exist_ok=True)

        train_count = 0
        with train_path.open("w", encoding="utf-8") as f:
            for report in train_reports:
                if format == "openai":
                    example = self._create_openai_format(report)
                elif format == "anthropic":
                    example = self._create_anthropic_format(report)
                else:
                    example = self._create_generic_format(report)

                f.write(json.dumps(example, ensure_ascii=False) + "\n")
                train_count += 1

        # Write validation set
        val_path = Path(val_path)
        val_path.parent.mkdir(parents=True, exist_ok=True)

        val_count = 0
        with val_path.open("w", encoding="utf-8") as f:
            for report in val_reports:
                if format == "openai":
                    example = self._create_openai_format(report)
                elif format == "anthropic":
                    example = self._create_anthropic_format(report)
                else:
                    example = self._create_generic_format(report)

                f.write(json.dumps(example, ensure_ascii=False) + "\n")
                val_count += 1

        return train_count, val_count
