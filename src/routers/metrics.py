"""
Metrics and dashboard endpoints for spirometry system monitoring.

Provides endpoints for:
- System usage statistics
- Pattern distribution analysis
- Severity distribution
- Agreement metrics between AI and physician reviews
"""

from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Query

from src.schemas.enums import QualityGrade, Severity, VentilatoryPattern

router = APIRouter(
    prefix="/metrics",
    tags=["metrics"],
)

# In-memory storage for demo purposes (in production, use database)
_usage_stats: dict[str, Any] = {
    "total_analyses": 0,
    "total_reports": 0,
    "analyses_by_pattern": {p.value: 0 for p in VentilatoryPattern},
    "analyses_by_severity": {s.value: 0 for s in Severity},
    "analyses_by_quality": {q.value: 0 for q in QualityGrade},
    "daily_counts": {},
    "reviewed_reports": 0,
    "modified_after_review": 0,
}


def record_analysis(
    pattern: VentilatoryPattern,
    severity: Severity | None = None,
    quality: QualityGrade = QualityGrade.A,
) -> None:
    """Record an analysis for metrics tracking."""
    _usage_stats["total_analyses"] += 1
    _usage_stats["analyses_by_pattern"][pattern.value] += 1

    if severity:
        _usage_stats["analyses_by_severity"][severity.value] += 1

    _usage_stats["analyses_by_quality"][quality.value] += 1

    # Track daily counts
    today = datetime.now().strftime("%Y-%m-%d")
    if today not in _usage_stats["daily_counts"]:
        _usage_stats["daily_counts"][today] = 0
    _usage_stats["daily_counts"][today] += 1


def record_report_generated() -> None:
    """Record a report generation."""
    _usage_stats["total_reports"] += 1


def record_review(modified: bool = False) -> None:
    """Record a physician review."""
    _usage_stats["reviewed_reports"] += 1
    if modified:
        _usage_stats["modified_after_review"] += 1


@router.get(
    "/summary",
    summary="Get metrics summary",
    description="Returns overall system usage statistics and pattern distributions.",
)
async def get_metrics_summary() -> dict[str, Any]:
    """
    Get a summary of system metrics.

    Returns:
        Dictionary with usage statistics, pattern distributions, and agreement rates.
    """
    total = _usage_stats["total_analyses"]
    reviewed = _usage_stats["reviewed_reports"]
    modified = _usage_stats["modified_after_review"]

    # Calculate agreement rate
    agreement_rate = None
    if reviewed > 0:
        agreement_rate = round(((reviewed - modified) / reviewed) * 100, 1)

    return {
        "total_analyses": total,
        "total_reports": _usage_stats["total_reports"],
        "reviewed_reports": reviewed,
        "modified_after_review": modified,
        "agreement_rate_percent": agreement_rate,
        "pattern_distribution": _usage_stats["analyses_by_pattern"],
        "severity_distribution": _usage_stats["analyses_by_severity"],
        "quality_distribution": _usage_stats["analyses_by_quality"],
    }


@router.get(
    "/pattern-distribution",
    summary="Get pattern distribution",
    description="Returns the distribution of ventilatory patterns across all analyses.",
)
async def get_pattern_distribution() -> dict[str, Any]:
    """
    Get the distribution of ventilatory patterns.

    Returns:
        Pattern counts and percentages.
    """
    total = _usage_stats["total_analyses"]
    patterns = _usage_stats["analyses_by_pattern"]

    distribution = {}
    for pattern, count in patterns.items():
        percentage = round((count / total) * 100, 1) if total > 0 else 0
        distribution[pattern] = {
            "count": count,
            "percentage": percentage,
        }

    return {
        "total_analyses": total,
        "patterns": distribution,
    }


@router.get(
    "/severity-distribution",
    summary="Get severity distribution",
    description="Returns the distribution of severity grades for obstructive/mixed patterns.",
)
async def get_severity_distribution() -> dict[str, Any]:
    """
    Get the distribution of severity grades.

    Returns:
        Severity counts and percentages (for applicable patterns only).
    """
    # Count only obstructive and mixed patterns
    applicable = (
        _usage_stats["analyses_by_pattern"].get("OBSTRUCTIVE", 0) +
        _usage_stats["analyses_by_pattern"].get("MIXED", 0)
    )

    severities = _usage_stats["analyses_by_severity"]

    distribution = {}
    for severity, count in severities.items():
        percentage = round((count / applicable) * 100, 1) if applicable > 0 else 0
        distribution[severity] = {
            "count": count,
            "percentage": percentage,
        }

    return {
        "applicable_analyses": applicable,
        "severities": distribution,
    }


@router.get(
    "/daily-stats",
    summary="Get daily statistics",
    description="Returns analysis counts for the specified number of days.",
)
async def get_daily_stats(
    days: int = Query(default=7, ge=1, le=90, description="Number of days to retrieve"),
) -> dict[str, Any]:
    """
    Get daily analysis statistics.

    Args:
        days: Number of days to retrieve (1-90, default 7).

    Returns:
        Daily analysis counts and totals.
    """
    daily_counts = _usage_stats["daily_counts"]

    # Generate list of dates
    today = datetime.now()
    dates = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days)]
    dates.reverse()

    stats = []
    total = 0
    for date in dates:
        count = daily_counts.get(date, 0)
        total += count
        stats.append({
            "date": date,
            "count": count,
        })

    return {
        "period_days": days,
        "total_in_period": total,
        "daily_stats": stats,
        "average_per_day": round(total / days, 1) if days > 0 else 0,
    }


@router.get(
    "/quality-distribution",
    summary="Get quality grade distribution",
    description="Returns the distribution of technical quality grades.",
)
async def get_quality_distribution() -> dict[str, Any]:
    """
    Get the distribution of quality grades.

    Returns:
        Quality grade counts and percentages.
    """
    total = _usage_stats["total_analyses"]
    qualities = _usage_stats["analyses_by_quality"]

    distribution = {}
    for grade, count in qualities.items():
        percentage = round((count / total) * 100, 1) if total > 0 else 0
        distribution[grade] = {
            "count": count,
            "percentage": percentage,
        }

    # Calculate weighted quality score (A=5, B=4, C=3, D=2, E=1, F=0)
    grade_weights = {"A": 5, "B": 4, "C": 3, "D": 2, "E": 1, "F": 0}
    weighted_sum = sum(qualities.get(g, 0) * w for g, w in grade_weights.items())
    avg_score = round(weighted_sum / total, 2) if total > 0 else 0

    return {
        "total_analyses": total,
        "grades": distribution,
        "average_quality_score": avg_score,
        "score_interpretation": _interpret_quality_score(avg_score),
    }


def _interpret_quality_score(score: float) -> str:
    """Interpret the average quality score."""
    if score >= 4.5:
        return "Excelente"
    elif score >= 3.5:
        return "Bom"
    elif score >= 2.5:
        return "Aceitável"
    elif score >= 1.5:
        return "Marginal"
    else:
        return "Necessita melhoria"


@router.get(
    "/agreement",
    summary="Get AI-physician agreement metrics",
    description="Returns metrics on agreement between AI-generated reports and physician reviews.",
)
async def get_agreement_metrics() -> dict[str, Any]:
    """
    Get AI-physician agreement metrics.

    Returns:
        Agreement statistics including rates and confidence intervals.
    """
    reviewed = _usage_stats["reviewed_reports"]
    modified = _usage_stats["modified_after_review"]
    agreed = reviewed - modified

    agreement_rate = round((agreed / reviewed) * 100, 1) if reviewed > 0 else None

    return {
        "total_reviewed": reviewed,
        "agreed_without_changes": agreed,
        "modified_after_review": modified,
        "agreement_rate_percent": agreement_rate,
        "interpretation": _interpret_agreement(agreement_rate),
        "note": "Taxa de concordância indica laudos aceitos sem modificação pelo médico revisor.",
    }


def _interpret_agreement(rate: float | None) -> str:
    """Interpret the agreement rate."""
    if rate is None:
        return "Dados insuficientes"
    elif rate >= 95:
        return "Excelente concordância"
    elif rate >= 85:
        return "Boa concordância"
    elif rate >= 75:
        return "Concordância moderada"
    elif rate >= 60:
        return "Concordância baixa - revisar modelo"
    else:
        return "Concordância muito baixa - ação urgente necessária"
