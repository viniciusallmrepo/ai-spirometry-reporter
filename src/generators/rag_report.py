"""
RAG-enhanced spirometry report generator.

Integrates vector store retrieval with base report generation to produce
higher-quality reports through few-shot learning from approved cases.

This generator:
1. Generates base analysis using GLI-2012 + classifiers
2. Retrieves similar approved cases from vector store
3. Uses similar cases as contextual examples
4. Enhances report text with RAG-informed insights
"""

from typing import Any

from src.generators.report import SpirometryReportGenerator
from src.rag.vector_store import SpirometerVectorStore
from src.schemas.enums import QualityGrade
from src.schemas.input import SpirometryInput
from src.schemas.report import SpirometryReport


class RAGSpirometryReportGenerator:
    """
    RAG-enhanced report generator using retrieval-augmented generation.

    Combines traditional GLI-2012 calculations with retrieval of similar
    approved cases to generate more contextually-aware and clinically
    nuanced reports.

    Architecture:
        1. Base Analysis: GLI-2012 + Pattern/Severity Classification
        2. Retrieval: Find similar approved cases from vector store
        3. Enhancement: Use retrieved cases to inform clinical observations
        4. Generation: Produce enhanced report with contextual insights

    Usage:
        generator = RAGSpirometryReportGenerator(vector_store)

        report = generator.generate_report(
            spirometry_input=input_data,
            quality_grade=QualityGrade.A,
            use_rag=True,
            max_examples=3
        )
    """

    def __init__(
        self,
        vector_store: SpirometerVectorStore | None = None,
        fallback_to_base: bool = True,
    ):
        """
        Initialize RAG-enhanced report generator.

        Args:
            vector_store: ChromaDB vector store with approved reports.
                         If None, falls back to base generator.
            fallback_to_base: If True, use base generator when RAG unavailable
        """
        self.base_generator = SpirometryReportGenerator()
        self.vector_store = vector_store
        self.fallback_to_base = fallback_to_base

    def _retrieve_similar_cases(
        self,
        base_report: SpirometryReport,
        max_examples: int = 3,
    ) -> list[dict[str, Any]]:
        """
        Retrieve similar approved cases from vector store.

        Args:
            base_report: Base report with pattern/severity analysis
            max_examples: Maximum number of similar cases to retrieve

        Returns:
            List of similar cases with report text and metadata
        """
        if not self.vector_store:
            return []

        # Extract search criteria from base analysis
        pattern = base_report.analysis.pattern
        severity = base_report.analysis.severity

        # Get FEV1 % predicted for numerical similarity
        fev1_percent = None
        if base_report.analysis.percentages.fev1:
            fev1_percent = base_report.analysis.percentages.fev1

        # Determine age group
        age_group = None
        if base_report.patient_age:
            if base_report.patient_age < 18:
                age_group = "pediatric"
            elif base_report.patient_age < 65:
                age_group = "adult"
            else:
                age_group = "elderly"

        # Retrieve similar cases
        try:
            similar_cases = self.vector_store.find_similar_cases(
                pattern=pattern,
                severity=severity,
                fev1_percent=fev1_percent,
                age_group=age_group,
                limit=max_examples,
            )
            return similar_cases
        except Exception as e:
            # Log error but don't fail - fall back to base generation
            print(f"RAG retrieval failed: {e}")
            return []

    def _extract_clinical_observations(
        self,
        similar_cases: list[dict[str, Any]],
    ) -> list[str]:
        """
        Extract clinical observations from similar cases.

        Analyzes retrieved reports to identify common observations,
        recommendations, and clinical insights that may apply to
        the current case.

        Args:
            similar_cases: Retrieved similar cases from vector store

        Returns:
            List of relevant clinical observations
        """
        observations = []

        for case in similar_cases:
            report_text = case["report_text"]

            # Extract OBSERVAÇÕES section if present
            if "OBSERVAÇÕES:" in report_text:
                obs_section = report_text.split("OBSERVAÇÕES:")[1]

                # Get text until next section or end
                if "\n\n" in obs_section:
                    obs_section = obs_section.split("\n\n")[0]

                # Clean and add
                obs_text = obs_section.strip()
                if obs_text and obs_text not in observations:
                    observations.append(obs_text)

        return observations[:3]  # Limit to top 3 most similar

    def _enhance_report_with_rag(
        self,
        base_report: SpirometryReport,
        similar_cases: list[dict[str, Any]],
    ) -> SpirometryReport:
        """
        Enhance base report using insights from similar cases.

        Currently adds RAG-informed observations to the report text.
        Future: Could use LLM to generate fully custom text based on examples.

        Args:
            base_report: Base report from standard generator
            similar_cases: Retrieved similar approved cases

        Returns:
            Enhanced report with RAG insights
        """
        if not similar_cases:
            return base_report

        # Extract clinical observations from similar cases
        rag_observations = self._extract_clinical_observations(similar_cases)

        if not rag_observations:
            return base_report

        # Add RAG-informed section to report
        enhanced_text = base_report.report_text

        # Find OBSERVAÇÕES section
        if "OBSERVAÇÕES:" in enhanced_text:
            parts = enhanced_text.split("OBSERVAÇÕES:")
            before_obs = parts[0]
            obs_section = parts[1]

            # Add RAG insights before existing observations
            rag_section = "\n\nInsights baseados em casos similares aprovados:\n"
            for i, obs in enumerate(rag_observations, 1):
                # Extract key points (first few lines)
                obs_lines = obs.split("\n")
                key_points = "\n".join(obs_lines[:2])  # First 2 lines
                rag_section += f"- Caso similar {i}: {key_points}\n"

            # Reconstruct report
            enhanced_text = (
                before_obs +
                "OBSERVAÇÕES:" +
                rag_section +
                obs_section
            )

        # Update report
        enhanced_report = base_report.model_copy(deep=True)
        enhanced_report.report_text = enhanced_text

        # Add metadata about RAG usage
        if hasattr(enhanced_report, 'metadata'):
            enhanced_report.metadata['rag_enabled'] = True
            enhanced_report.metadata['similar_cases_count'] = len(similar_cases)

        return enhanced_report

    def generate_report(
        self,
        spirometry_input: SpirometryInput,
        quality_grade: QualityGrade = QualityGrade.A,
        quality_notes: str = "Exame realizado conforme critérios de aceitabilidade e reprodutibilidade da ATS/ERS.",
        use_rag: bool = True,
        max_examples: int = 3,
    ) -> SpirometryReport:
        """
        Generate spirometry report with optional RAG enhancement.

        Args:
            spirometry_input: Patient data and spirometry measurements
            quality_grade: Technical quality grade (A-F)
            quality_notes: Quality assessment notes
            use_rag: Whether to use RAG enhancement (default: True)
            max_examples: Maximum similar cases to retrieve

        Returns:
            Complete spirometry report (base or RAG-enhanced)

        Process:
            1. Generate base report with GLI-2012 calculations
            2. If use_rag=True and vector_store available:
               a. Retrieve similar approved cases
               b. Extract clinical insights
               c. Enhance report with RAG observations
            3. Return enhanced (or base) report
        """
        # Step 1: Generate base report
        base_report = self.base_generator.generate_report(
            spirometry_input=spirometry_input,
            quality_grade=quality_grade,
            quality_notes=quality_notes,
        )

        # Step 2: RAG enhancement (if enabled and available)
        if use_rag and self.vector_store:
            try:
                # Retrieve similar cases
                similar_cases = self._retrieve_similar_cases(
                    base_report=base_report,
                    max_examples=max_examples,
                )

                # Enhance report with RAG insights
                if similar_cases:
                    enhanced_report = self._enhance_report_with_rag(
                        base_report=base_report,
                        similar_cases=similar_cases,
                    )
                    return enhanced_report
                else:
                    # No similar cases found, return base report
                    return base_report

            except Exception as e:
                # RAG enhancement failed
                print(f"RAG enhancement failed: {e}")

                if self.fallback_to_base:
                    return base_report
                else:
                    raise

        # Step 3: Return base report (RAG disabled or unavailable)
        return base_report

    def generate_report_with_examples(
        self,
        spirometry_input: SpirometryInput,
        quality_grade: QualityGrade = QualityGrade.A,
        quality_notes: str = "Exame realizado conforme critérios de aceitabilidade e reprodutibilidade da ATS/ERS.",
        max_examples: int = 3,
    ) -> tuple[SpirometryReport, list[dict[str, Any]]]:
        """
        Generate report and return similar cases for review/debugging.

        Useful for:
        - Validating RAG retrieval quality
        - Medical review interface (show similar cases)
        - Debugging few-shot examples

        Args:
            spirometry_input: Patient data and spirometry measurements
            quality_grade: Technical quality grade
            quality_notes: Quality assessment notes
            max_examples: Maximum similar cases to retrieve

        Returns:
            Tuple of (enhanced_report, similar_cases)
        """
        # Generate base report
        base_report = self.base_generator.generate_report(
            spirometry_input=spirometry_input,
            quality_grade=quality_grade,
            quality_notes=quality_notes,
        )

        # Retrieve similar cases
        similar_cases = []
        if self.vector_store:
            similar_cases = self._retrieve_similar_cases(
                base_report=base_report,
                max_examples=max_examples,
            )

        # Enhance if cases found
        if similar_cases:
            enhanced_report = self._enhance_report_with_rag(
                base_report=base_report,
                similar_cases=similar_cases,
            )
        else:
            enhanced_report = base_report

        return enhanced_report, similar_cases

    def get_statistics(self) -> dict[str, Any]:
        """
        Get statistics about RAG usage.

        Returns:
            Dictionary with vector store statistics and configuration
        """
        stats = {
            "rag_enabled": self.vector_store is not None,
            "fallback_enabled": self.fallback_to_base,
        }

        if self.vector_store:
            vector_stats = self.vector_store.get_statistics()
            stats.update({
                "total_approved_cases": vector_stats["total_reports"],
                "cases_by_pattern": vector_stats["by_pattern"],
            })

        return stats
