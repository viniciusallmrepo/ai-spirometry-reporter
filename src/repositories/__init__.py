"""Repository pattern implementations for data access layer."""

from src.repositories.exam import ExamRepository
from src.repositories.patient import PatientRepository
from src.repositories.report import ReportRepository

__all__ = [
    "PatientRepository",
    "ExamRepository",
    "ReportRepository",
]
