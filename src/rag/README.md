# RAG (Retrieval-Augmented Generation) for Spirometry Reports

## Overview

This module implements a **Retrieval-Augmented Generation** system for improving spirometry report quality through few-shot learning from approved cases.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Approved Reports → Vector Store → Similar Cases → LLM     │
└─────────────────────────────────────────────────────────────┘
```

### Components

1. **SpirometerVectorStore**: ChromaDB-based vector storage
   - Stores physician-approved spirometry reports
   - Embeds clinical narratives using multilingual sentence transformers
   - Enables semantic similarity search
   - Supports metadata filtering (pattern, severity, age group)

2. **Embedding Model**: `paraphrase-multilingual-mpnet-base-v2`
   - Multilingual support (Portuguese and English)
   - Optimized for semantic similarity tasks
   - 768-dimensional embeddings

3. **Metadata Schema**:
   ```python
   {
       "pattern": str,              # NORMAL, OBSTRUCTIVE, RESTRICTIVE, MIXED
       "severity": str | None,       # MILD, MODERATE, etc. (if applicable)
       "fev1_percent": float,        # FEV1 % predicted for numerical filtering
       "bd_response": str | None,    # POSITIVE, NEGATIVE, NOT_PERFORMED
       "age_group": str,             # pediatric, adult, elderly
       "quality_grade": str,         # A-F quality grade
       "approved_by": str,           # Physician who approved
       "approved_at": str,           # ISO timestamp
   }
   ```

## Usage

### 1. Initialize Vector Store

```python
from src.rag.vector_store import SpirometerVectorStore

# Initialize with default persistence
store = SpirometerVectorStore()

# Or specify custom location
store = SpirometerVectorStore(
    collection_name="spirometry_reports",
    persist_directory="./data/chroma"
)
```

### 2. Add Approved Reports

```python
from uuid import uuid4

# Only approved reports should be added
report.reviewed_by = "Dr. Silva"
report.review_status = "approved"

# Add to vector store
report_id = uuid4()
store.add_report(
    report_id=report_id,
    report=report,
    approved_by="Dr. Silva"
)
```

### 3. Find Similar Cases for RAG

```python
from src.schemas.enums import VentilatoryPattern, Severity

# Find similar obstructive cases for few-shot learning
similar_cases = store.find_similar_cases(
    pattern=VentilatoryPattern.OBSTRUCTIVE,
    severity=Severity.MODERATE,
    fev1_percent=65.0,
    age_group="adult",
    limit=3
)

# Use retrieved cases as examples for LLM
for case in similar_cases:
    print(case["report_text"])
    print(case["metadata"])
    print(f"Similarity distance: {case['distance']}")
```

### 4. Retrieve Specific Reports

```python
# Get by ID
report_data = store.get_report(report_id)
if report_data:
    print(report_data["report_text"])
    print(report_data["metadata"])

# Delete if needed (e.g., report retracted)
store.delete_report(report_id)
```

### 5. Get Statistics

```python
# Overall statistics
stats = store.get_statistics()
print(f"Total reports: {stats['total_reports']}")
print(f"By pattern: {stats['by_pattern']}")

# Count by pattern
obstructive_count = store.count_reports(VentilatoryPattern.OBSTRUCTIVE)
```

## Integration with Report Generation

The RAG system integrates with report generation in **US-018**:

```python
# Example integration (US-018)
class EnhancedReportGenerator:
    def __init__(self, vector_store: SpirometerVectorStore):
        self.vector_store = vector_store
        self.base_generator = SpirometryReportGenerator()

    def generate_with_rag(
        self,
        spirometry_input: SpirometryInput,
        quality_grade: QualityGrade = QualityGrade.A,
    ) -> SpirometryReport:
        # 1. Generate base analysis
        base_report = self.base_generator.generate_report(
            spirometry_input, quality_grade
        )

        # 2. Find similar approved cases
        similar = self.vector_store.find_similar_cases(
            pattern=base_report.analysis.pattern,
            severity=base_report.analysis.severity,
            limit=3
        )

        # 3. Use similar cases as few-shot examples for LLM
        # (Prompt engineering with retrieved examples)
        few_shot_examples = [case["report_text"] for case in similar]

        # 4. Generate enhanced report with LLM
        enhanced_report = self._llm_generate(
            base_analysis=base_report.analysis,
            few_shot_examples=few_shot_examples
        )

        return enhanced_report
```

## Configuration

Add to `.env`:

```bash
# RAG Configuration
CHROMA_PERSIST_DIR=./data/chroma
RAG_SIMILARITY_THRESHOLD=0.7
RAG_MAX_EXAMPLES=3
RAG_ENABLED=true
```

Add to `src/config.py`:

```python
# RAG (Retrieval-Augmented Generation)
chroma_persist_dir: str = "./data/chroma"
rag_similarity_threshold: float = 0.7
rag_max_examples: int = 3
rag_enabled: bool = True
```

## Data Flow

```
1. Physician Approves Report
         ↓
2. Report → Vector Store
   - Generate embedding from clinical narrative
   - Store with metadata (pattern, severity, etc.)
   - Persist to disk (ChromaDB)
         ↓
3. New Case Arrives
         ↓
4. Retrieve Similar Cases
   - Embed query (pattern + severity + FEV1%)
   - Similarity search in vector space
   - Filter by metadata (pattern, severity, age group)
   - Rank by cosine similarity
         ↓
5. Generate Enhanced Report
   - Use retrieved cases as few-shot examples
   - Provide to LLM with new case
   - Generate contextually-aware report
```

## Embedding Strategy

The system embeds **clinical narratives**, not raw values:

```
Input Values:
  FVC: 3.2L, FEV1: 1.8L, Ratio: 56%

↓ Generate Base Report

Clinical Narrative:
  "Padrão: OBSTRUTIVO | Gravidade: MODERADA |
   Interpretação: Distúrbio ventilatório obstrutivo... |
   Conclusão: Espirometria demonstra distúrbio obstrutivo..."

↓ Embed Clinical Narrative

Vector: [0.12, -0.45, 0.67, ..., 0.34]  (768 dimensions)
```

This allows semantic similarity between **clinical descriptions** rather than numerical similarity of raw values.

## Metadata Filtering

Filters ensure retrieved cases are **clinically relevant**:

- **Pattern matching**: Only retrieve same ventilatory pattern
- **Severity matching**: For obstructive/mixed, match severity grade
- **Age group**: Pediatric vs adult vs elderly cases
- **Quality grade**: Optionally filter by technical quality

Example:
```python
# Retrieve only moderate obstructive adult cases
similar = store.find_similar_cases(
    pattern=VentilatoryPattern.OBSTRUCTIVE,
    severity=Severity.MODERATE,
    age_group="adult",
    limit=3
)
```

## Performance Considerations

- **Initial load**: First query slower due to model loading (~2-3 seconds)
- **Subsequent queries**: Fast (<100ms for similarity search)
- **Storage**: ~2KB per report (embedding + metadata)
- **Memory**: ~500MB for embedding model (loaded once)

## Quality Assurance

Only approved reports are added:

```python
# ✅ Approved - can add
report.reviewed_by = "Dr. Silva"
store.add_report(report_id, report, "Dr. Silva")

# ❌ Not approved - rejected
report.reviewed_by = None
store.add_report(report_id, report, "Dr. Silva")  # raises ValueError
```

This ensures the RAG system only learns from physician-validated reports.

## Testing

Comprehensive test suite in `tests/unit/test_vector_store.py`:

- Vector store initialization
- Report addition with metadata
- Similarity search with filters
- Pattern/severity/age group filtering
- Statistics and counting
- Report retrieval and deletion

Run tests:
```bash
pytest tests/unit/test_vector_store.py -v
```

## Future Enhancements (US-018, US-019)

1. **US-018**: RAG Integration
   - Integrate with LLM-based report generation
   - Few-shot prompting with retrieved examples
   - Confidence scoring based on similarity

2. **US-019**: Fine-tuning Pipeline
   - Export approved reports to JSONL
   - Prepare for model fine-tuning
   - Continuous learning loop

## Medical Compliance

- **Privacy**: No PHI in embeddings (only clinical descriptions)
- **Audit Trail**: Tracks who approved each report and when
- **Quality Control**: Only physician-approved reports used
- **Versioning**: Metadata includes approval timestamp for lineage
- **Retraction Support**: Reports can be deleted if found incorrect

## References

- ChromaDB: https://www.trychroma.com/
- Sentence Transformers: https://www.sbert.net/
- Multilingual MPNet: https://huggingface.co/sentence-transformers/paraphrase-multilingual-mpnet-base-v2
