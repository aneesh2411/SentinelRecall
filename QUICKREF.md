# 🎯 Quick Reference Guide

## Installation

```bash
# Run the quick start script
./quickstart.sh

# Or manually:
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your API keys
```

## Ingest Data

```bash
python scripts/ingest_documents.py \
  --postmortems data/postmortems \
  --logs data/logs \
  --create-index
```

## Start Server

```bash
uvicorn src.api.app:app --reload --host 0.0.0.0 --port 8000
```

## Test API

```bash
# Health check
curl http://localhost:8000/health

# Analyze incident
curl -X POST http://localhost:8000/analyze-incident \
  -H "Content-Type: application/json" \
  -d '{
    "raw_log": "ERROR: Database connection timeout after 30s. Pool exhausted.",
    "service_name": "auth-service"
  }'
```

## API Endpoints

- **GET /** - API info
- **GET /health** - Health check with index stats
- **POST /analyze-incident** - Analyze single incident
- **POST /analyze-batch** - Analyze multiple incidents
- **GET /docs** - Interactive API documentation

## Project Structure

```
SentinelRecall/
├── src/
│   ├── config.py              # Configuration
│   ├── utils/
│   │   └── log_normalizer.py  # Log normalization
│   ├── ingestion/
│   │   ├── processor.py       # Document processing
│   │   └── vector_store.py    # Pinecone integration
│   ├── retrieval/
│   │   └── chain.py           # Retrieval chain
│   └── api/
│       └── app.py             # FastAPI app
├── data/
│   ├── postmortems/           # Markdown files
│   └── logs/                  # Log files
├── scripts/
│   └── ingest_documents.py    # Ingestion script
├── tests/
│   └── test_normalizer.py     # Unit tests
├── requirements.txt
├── .env.example
├── quickstart.sh
└── README.md
```

## Key Features

✅ **Log Normalization** - 13+ regex patterns for identifier removal  
✅ **Metadata Extraction** - From filenames and content  
✅ **Anti-Hallucination** - Strict prompt engineering  
✅ **Confidence Scoring** - Based on similarity scores  
✅ **Structured Logging** - JSON logs for evaluation  
✅ **Production Ready** - Error handling, type safety, tests

## Environment Variables

```bash
OPENAI_API_KEY=sk-...
PINECONE_API_KEY=...
PINECONE_ENVIRONMENT=us-east-1
PINECONE_INDEX_NAME=incident-memory
CHUNK_SIZE=1000
CHUNK_OVERLAP=200
TOP_K_RESULTS=5
SIMILARITY_THRESHOLD=0.5
```

## Testing

```bash
# Run all tests
pytest tests/test_normalizer.py -v

# Expected: 12 passed
```

## Next Steps

1. **Add Your Data**: Replace sample postmortems/logs with your actual data
2. **Tune Thresholds**: Adjust `SIMILARITY_THRESHOLD` based on your results
3. **Deploy**: Use Docker, AWS Lambda, or Kubernetes
4. **Monitor**: Export logs to CloudWatch/ELK for analysis
5. **Iterate**: Add custom normalization patterns as needed
