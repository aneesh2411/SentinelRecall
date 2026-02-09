#!/bin/bash

# Quick Start Script for Internal Tool Failure Memory System
# This script helps you get started quickly

set -e

echo "================================================"
echo "Internal Tool Failure Memory System - Quick Start"
echo "================================================"
echo ""

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "[1/5] Creating virtual environment..."
    python3 -m venv venv
else
    echo "[1/5] Virtual environment already exists"
fi

# Activate virtual environment
echo "[2/5] Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "[3/5] Installing dependencies..."
pip install -q --upgrade pip
pip install -q -r requirements.txt

# Check for .env file
if [ ! -f ".env" ]; then
    echo "[4/5] Creating .env file from template..."
    cp .env.example .env
    echo ""
    echo "⚠️  IMPORTANT: Please edit .env file with your API keys:"
    echo "   - OPENAI_API_KEY"
    echo "   - PINECONE_API_KEY"
    echo "   - PINECONE_ENVIRONMENT"
    echo ""
    read -p "Press Enter after you've updated .env file..."
else
    echo "[4/5] .env file already exists"
fi

# Run tests
echo "[5/5] Running tests..."
pytest tests/test_normalizer.py -v

echo ""
echo "================================================"
echo "✅ Setup Complete!"
echo "================================================"
echo ""
echo "Next steps:"
echo ""
echo "1. Ingest sample data:"
echo "   python scripts/ingest_documents.py --postmortems data/postmortems --logs data/logs --create-index"
echo ""
echo "2. Start the API server:"
echo "   uvicorn src.api.app:app --reload --host 0.0.0.0 --port 8000"
echo ""
echo "3. Test the API:"
echo "   curl http://localhost:8000/health"
echo ""
echo "4. View API docs:"
echo "   http://localhost:8000/docs"
echo ""
