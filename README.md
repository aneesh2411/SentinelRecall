# Internal Tool Failure Memory System

A production-grade Level 1 RAG (Retrieval-Augmented Generation) system that ingests CloudWatch/application logs and incident postmortems to provide instant root-cause analysis and fix suggestions.

## 🎯 Features

- **Log Normalization**: Intelligent regex-based normalization that strips unique identifiers (timestamps, UUIDs, IPs, hex codes) to focus embeddings on error patterns
- **Metadata-Aware Ingestion**: Processes Markdown postmortems and text logs with automatic metadata extraction
- **Anti-Hallucination Retrieval**: LangChain-based retrieval with strict prompts that prevent hallucinated fixes
- **Similarity-Based Filtering**: Metadata filtering by service name and confidence scoring
- **Structured Logging**: JSON-formatted logs with similarity scores for identifying failure cases
- **FastAPI REST API**: Production-ready endpoints with request tracking and CORS support

## 🏗️ Architecture

```
┌─────────────────┐
│  Raw Logs &     │
│  Postmortems    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Log Normalizer  │  ← Strips UUIDs, IPs, timestamps
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Document        │  ← Chunks + metadata extraction
│ Processor       │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Pinecone        │  ← Vector embeddings (OpenAI)
│ Vector Store    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Retrieval Chain │  ← LangChain + anti-hallucination
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ FastAPI         │  ← REST API + structured logging
│ Endpoints       │
└─────────────────┘
```

## 📋 Prerequisites

- Python 3.9+
- Pinecone account (free tier works)
- OpenAI API key

## 🚀 Quick Start

### 1. Installation

```bash
# Clone the repository
cd SentinelRecall

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configuration

```bash
# Copy environment template
cp .env.example .env

# Edit .env with your credentials
# Required:
#   OPENAI_API_KEY=your_key_here
#   PINECONE_API_KEY=your_key_here
#   PINECONE_ENVIRONMENT=us-east-1  # or your region
```

### 3. Ingest Sample Data

```bash
# Create Pinecone index and ingest sample postmortems and logs
python scripts/ingest_documents.py \
  --postmortems data/postmortems \
  --logs data/logs \
  --create-index
```

### 4. Start the API Server

```bash
# Start FastAPI server
uvicorn src.api.app:app --reload --host 0.0.0.0 --port 8000
```

### 5. Test the API

```bash
# Health check
curl http://localhost:8000/health

# Analyze an incident
curl -X POST http://localhost:8000/analyze-incident \
  -H "Content-Type: application/json" \
  -d '{
    "raw_log": "ERROR: Database connection timeout after 30s. Pool exhausted.",
    "service_name": "auth-service"
  }'
```

## 📚 API Documentation

Once the server is running, visit:
- **Interactive Docs**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

### Main Endpoints

#### `POST /analyze-incident`

Analyze a single incident log.

**Request:**
```json
{
  "raw_log": "string",
  "service_name": "optional-service-name",
  "namespace": "optional-namespace"
}
```

**Response:**
```json
{
  "request_id": "uuid",
  "analysis": "Root cause and fix suggestion",
  "retrieved_documents": [
    {
      "content": "Historical incident content",
      "metadata": {...},
      "similarity_score": 0.85,
      "rank": 1
    }
  ],
  "similarity_scores": [0.85, 0.72, 0.65],
  "confidence": "high|medium|low|none",
  "normalized_query": "Normalized log text",
  "filter_applied": {...},
  "response_time_ms": 245.5
}
```

#### `POST /analyze-batch`

Analyze multiple incidents in batch.

#### `GET /health`

Health check with index statistics.

## 🔧 Usage Examples

### Example 1: Analyze Database Timeout

```python
import requests

response = requests.post(
    "http://localhost:8000/analyze-incident",
    json={
        "raw_log": """
        2024-01-15T10:30:45Z ERROR: Database connection timeout
        Failed to acquire connection from pool after 30s
        Pool stats: active=20, idle=0, waiting=150
        """,
        "service_name": "auth-service"
    }
)

result = response.json()
print(f"Analysis: {result['analysis']}")
print(f"Confidence: {result['confidence']}")
```

### Example 2: Batch Analysis

```python
import requests

response = requests.post(
    "http://localhost:8000/analyze-batch",
    json=[
        {"raw_log": "Database timeout error...", "service_name": "auth-service"},
        {"raw_log": "Rate limit exceeded...", "service_name": "payment-service"}
    ]
)

results = response.json()
for i, result in enumerate(results['results']):
    print(f"Incident {i+1}: {result['confidence']}")
```

## 📁 Project Structure

```
SentinelRecall/
├── src/
│   ├── config.py              # Environment configuration
│   ├── utils/
│   │   └── log_normalizer.py  # Log normalization utility
│   ├── ingestion/
│   │   ├── processor.py       # Document processing
│   │   └── vector_store.py    # Pinecone integration
│   ├── retrieval/
│   │   └── chain.py           # LangChain retrieval
│   └── api/
│       └── app.py             # FastAPI application
├── data/
│   ├── postmortems/           # Markdown postmortem files
│   └── logs/                  # Raw log files
├── scripts/
│   └── ingest_documents.py    # Ingestion script
├── tests/
│   ├── test_normalizer.py
│   └── test_retrieval.py
├── requirements.txt
├── .env.example
└── README.md
```

## 🧪 Testing

```bash
# Run all tests
pytest tests/

# Run specific test file
pytest tests/test_normalizer.py -v

# Run with coverage
pytest --cov=src tests/
```

## 🔍 Monitoring & Evaluation

The system logs structured JSON for every retrieval, enabling failure case analysis:

```json
{
  "timestamp": "2024-01-15T10:30:45Z",
  "request_id": "uuid",
  "service_name": "auth-service",
  "similarity_scores": [0.89, 0.76, 0.65],
  "confidence": "high",
  "response_time_ms": 245
}
```

### Identifying Failure Cases

1. **Low Similarity**: Alerts when `max(similarity_scores) < 0.5`
2. **High Variance**: Warns when score variance > 0.1 (noisy retrieval)
3. **No Results**: Tracks queries with no historical matches

## 🎨 Customization

### Adding Custom Normalization Patterns

```python
from src.utils.log_normalizer import LogNormalizer
import re

custom_patterns = {
    "custom_id": re.compile(r'CUSTOM-\d{6}')
}

normalizer = LogNormalizer(custom_patterns=custom_patterns)
```

### Adjusting Chunk Size

Edit `.env`:
```
CHUNK_SIZE=1500
CHUNK_OVERLAP=300
```

### Changing Similarity Threshold

Edit `.env`:
```
SIMILARITY_THRESHOLD=0.6
TOP_K_RESULTS=10
```

## 🚨 Anti-Hallucination Measures

The system enforces strict anti-hallucination rules:

1. **Explicit Prompt Instructions**: LLM is instructed to respond with "No historical record found" if context is irrelevant
2. **Similarity Thresholds**: Filters out low-confidence retrievals
3. **Source Citation**: Analysis must cite which historical incidents it's based on
4. **Confidence Scoring**: Transparent confidence levels based on similarity scores

## 📊 Production Considerations

### Scaling

- **Pinecone**: Use paid tier for higher throughput
- **API**: Deploy with Gunicorn/Uvicorn workers
- **Caching**: Add Redis for frequently queried incidents

### Security

- **API Keys**: Use secrets manager (AWS Secrets Manager, HashiCorp Vault)
- **Rate Limiting**: Add rate limiting middleware
- **Authentication**: Implement JWT/OAuth for production

### Monitoring

- **Logs**: Export to CloudWatch/ELK
- **Metrics**: Add Prometheus/Grafana
- **Alerts**: Set up PagerDuty/Opsgenie for low-confidence retrievals

## 🤝 Contributing

This is a production-ready template. Customize for your organization's needs:

1. Add your actual postmortems and logs
2. Tune similarity thresholds based on your data
3. Extend metadata schema for your use case
4. Add custom normalization patterns

## 📝 License

MIT License - feel free to use in your organization.

## 🙏 Acknowledgments

Built with:
- [LangChain](https://github.com/langchain-ai/langchain)
- [Pinecone](https://www.pinecone.io/)
- [FastAPI](https://fastapi.tiangolo.com/)
- [OpenAI](https://openai.com/)

---

**Note**: This system is designed for internal tool failure memory. Always review AI-generated suggestions before applying fixes to production systems.
