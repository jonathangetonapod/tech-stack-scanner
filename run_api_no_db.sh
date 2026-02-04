#!/bin/bash
# Run API without database dependencies (for testing)

echo "🚀 Starting Tech Stack Scanner API (No DB Mode)"
echo "=============================================="
echo ""
echo "⚠️  Running without Redis/PostgreSQL"
echo "    Caching and batch processing will not work"
echo "    Only /health and /scan/manual will function"
echo ""

# Activate virtual environment
source venv/bin/activate

# Set environment variables to disable database features
export REDIS_URL=""
export DATABASE_URL=""
export API_KEY="your-secret-api-key-change-this"

# Run API
echo "Starting API on http://localhost:8000"
echo "Press Ctrl+C to stop"
echo ""

uvicorn main:app --reload --port 8000
