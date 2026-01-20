"""
Vector store implementation for spirometry report RAG.

Uses ChromaDB to store and retrieve similar spirometry cases for few-shot learning.
Cases are embedded based on their clinical characteristics and used to improve
report generation quality through retrieval-augmented generation.
"""

import json
from datetime import datetime
from typing import Any
from uuid import UUID

import chromadb
from chromadb.config import Settings
from chromadb.utils import embedding_functions

from src.config import settings
from src.schemas.enums import Severity, VentilatoryPattern
from src.schemas.report import SpirometryReport


class SpirometerVectorStore:
    """
    Vector store for spirometry case retrieval.

    Stores approved medical reports with their clinical metadata and enables
    semantic search for similar cases to use as few-shot examples during
    report generation.

    Architecture:
    - ChromaDB for vector storage and similarity search
    - Sentence transformers for embedding generation
    - Metadata filtering for pattern/severity matching
    - Approved reports only (physician-validated)

    Usage:
        store = SpirometerVectorStore()

        # Add approved report
        store.add_report(report_id, report, approved_by="Dr. Silva")

        # Find similar cases
        similar = store.find_similar_cases(
            pattern=VentilatoryPattern.OBSTRUCTIVE,
            severity=Severity.MODERATE,
            fev1_percent=65.0,
            limit=3
        )
    """

    def __init__(
        self,
        collection_name: str = "spirometry_reports",
        persist_directory: str | None = None,
    ):
        """
        Initialize vector store with ChromaDB.

        Args:
            collection_name: Name of the ChromaDB collection
            persist_directory: Directory to persist database (defaults to config)
        """
        self.collection_name = collection_name
        self.persist_directory = persist_directory or settings.chroma_persist_dir

        # Initialize ChromaDB client with persistence
        self.client = chromadb.Client(
            Settings(
                persist_directory=self.persist_directory,
                anonymized_telemetry=False,
            )
        )

        # Use sentence transformers for embeddings
        # paraphrase-multilingual for Portuguese support
        self.embedding_function = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name="paraphrase-multilingual-mpnet-base-v2"
        )

        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            embedding_function=self.embedding_function,
            metadata={"description": "Approved spirometry reports for RAG"},
        )

    def _create_embedding_text(self, report: SpirometryReport) -> str:
        """
        Create text representation for embedding generation.

        Combines clinical findings in a format optimized for semantic search.
        Focuses on interpretation and conclusion rather than raw values.

        Args:
            report: Spirometry report to embed

        Returns:
            Text string combining key clinical features
        """
        parts = []

        # Add pattern and severity
        parts.append(f"Padrão: {report.analysis.pattern.value}")
        if report.analysis.severity:
            parts.append(f"Gravidade: {report.analysis.severity.value}")

        # Add interpretation
        parts.append(f"Interpretação: {report.analysis.pattern_interpretation}")
        if report.analysis.severity_interpretation:
            parts.append(report.analysis.severity_interpretation)

        # Add BD response if available
        if report.analysis.bd_response_data:
            parts.append(f"BD: {report.analysis.bd_response_data.interpretation}")

        # Add conclusion and observations from report text
        # These contain the most clinically relevant narrative
        if "CONCLUSÃO:" in report.report_text:
            conclusion_section = report.report_text.split("CONCLUSÃO:")[1].split("\n\n")[0]
            parts.append(f"Conclusão: {conclusion_section.strip()}")

        if "OBSERVAÇÕES:" in report.report_text:
            obs_section = report.report_text.split("OBSERVAÇÕES:")[1].split("\n\n")[0]
            parts.append(f"Observações: {obs_section.strip()}")

        return " | ".join(parts)

    def _create_metadata(
        self,
        report: SpirometryReport,
        approved_by: str,
    ) -> dict[str, Any]:
        """
        Create metadata for filtering and retrieval.

        Args:
            report: Spirometry report
            approved_by: Physician who approved the report

        Returns:
            Metadata dictionary for ChromaDB
        """
        metadata: dict[str, Any] = {
            "pattern": report.analysis.pattern.value,
            "approved_by": approved_by,
            "approved_at": datetime.utcnow().isoformat(),
            "quality_grade": report.quality_grade.value,
        }

        # Add severity if present (obstructive/mixed only)
        if report.analysis.severity:
            metadata["severity"] = report.analysis.severity.value

        # Add FEV1 % predicted for numerical filtering
        if report.analysis.percentages.fev1:
            metadata["fev1_percent"] = report.analysis.percentages.fev1

        # Add BD response if available
        if report.analysis.bd_response_data:
            metadata["bd_response"] = report.analysis.bd_response_data.response.value

        # Add age group for demographic matching
        if report.patient_age:
            if report.patient_age < 18:
                metadata["age_group"] = "pediatric"
            elif report.patient_age < 65:
                metadata["age_group"] = "adult"
            else:
                metadata["age_group"] = "elderly"

        return metadata

    def add_report(
        self,
        report_id: UUID,
        report: SpirometryReport,
        approved_by: str,
    ) -> None:
        """
        Add an approved report to the vector store.

        Only approved reports should be added to maintain quality.
        The report is embedded based on clinical text and stored with
        metadata for filtering during retrieval.

        Args:
            report_id: Unique identifier for the report
            report: Complete spirometry report (approved by physician)
            approved_by: Name/ID of approving physician

        Raises:
            ValueError: If report is not marked as approved
        """
        if not report.reviewed_by:
            raise ValueError("Only approved reports can be added to RAG store")

        # Create embedding text from clinical narrative
        embedding_text = self._create_embedding_text(report)

        # Create metadata for filtering
        metadata = self._create_metadata(report, approved_by)

        # Store report text as document for retrieval
        document = report.report_text

        # Add to collection
        self.collection.add(
            ids=[str(report_id)],
            documents=[document],
            metadatas=[metadata],
            embeddings=None,  # Will be generated from document by embedding_function
        )

    def find_similar_cases(
        self,
        pattern: VentilatoryPattern,
        severity: Severity | None = None,
        fev1_percent: float | None = None,
        age_group: str | None = None,
        limit: int = 3,
    ) -> list[dict[str, Any]]:
        """
        Find similar approved cases for few-shot learning.

        Retrieves cases with matching pattern and optional severity,
        ranked by semantic similarity. Used to provide examples to
        LLM during report generation.

        Args:
            pattern: Ventilatory pattern to match
            severity: Severity grade to match (optional, for obstructive/mixed)
            fev1_percent: FEV1 % predicted to find similar values (optional)
            age_group: Age group filter (pediatric/adult/elderly)
            limit: Maximum number of similar cases to return

        Returns:
            List of similar cases with report text and metadata
        """
        # Build metadata filter
        where_filter: dict[str, Any] = {
            "pattern": pattern.value,
        }

        if severity:
            where_filter["severity"] = severity.value

        if age_group:
            where_filter["age_group"] = age_group

        # Create query text for semantic search
        query_parts = [f"Padrão: {pattern.value}"]
        if severity:
            query_parts.append(f"Gravidade: {severity.value}")
        if fev1_percent:
            query_parts.append(f"VEF1: {fev1_percent:.1f}% do predito")

        query_text = " | ".join(query_parts)

        # Query collection
        results = self.collection.query(
            query_texts=[query_text],
            where=where_filter if where_filter else None,
            n_results=limit,
        )

        # Format results
        similar_cases = []
        if results and results["documents"]:
            for i, doc in enumerate(results["documents"][0]):
                similar_cases.append({
                    "report_text": doc,
                    "metadata": results["metadatas"][0][i],
                    "distance": results["distances"][0][i] if results["distances"] else None,
                })

        return similar_cases

    def get_report(self, report_id: UUID) -> dict[str, Any] | None:
        """
        Retrieve a specific report by ID.

        Args:
            report_id: Report identifier

        Returns:
            Report data with metadata, or None if not found
        """
        results = self.collection.get(
            ids=[str(report_id)],
            include=["documents", "metadatas"],
        )

        if not results or not results["documents"]:
            return None

        return {
            "report_text": results["documents"][0],
            "metadata": results["metadatas"][0],
        }

    def delete_report(self, report_id: UUID) -> None:
        """
        Remove a report from the vector store.

        Use when a report is retracted or found to be incorrect.

        Args:
            report_id: Report identifier to delete
        """
        self.collection.delete(ids=[str(report_id)])

    def count_reports(self, pattern: VentilatoryPattern | None = None) -> int:
        """
        Count total reports in store, optionally filtered by pattern.

        Args:
            pattern: Filter by ventilatory pattern (optional)

        Returns:
            Number of reports matching criteria
        """
        if pattern:
            results = self.collection.get(
                where={"pattern": pattern.value},
                include=[],  # Don't need documents, just count
            )
            return len(results["ids"]) if results else 0
        else:
            return self.collection.count()

    def get_statistics(self) -> dict[str, Any]:
        """
        Get statistics about the vector store contents.

        Returns:
            Dictionary with counts by pattern, severity, quality, etc.
        """
        total = self.collection.count()

        # Count by pattern
        pattern_counts = {}
        for pattern in VentilatoryPattern:
            count = self.count_reports(pattern)
            pattern_counts[pattern.value] = count

        return {
            "total_reports": total,
            "by_pattern": pattern_counts,
            "collection_name": self.collection_name,
            "persist_directory": self.persist_directory,
        }
