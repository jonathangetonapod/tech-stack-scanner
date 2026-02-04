#!/bin/bash
# Quick setup script for Tech Stack Scanner

echo "🚀 Tech Stack Scanner - Setup Script"
echo "===================================="
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "📝 Creating .env file from .env.example..."
    cp .env.example .env
    echo "⚠️  Please edit .env and set your API_KEY and DB_PASSWORD"
else
    echo "✅ .env file already exists"
fi

echo ""
echo "🐳 Starting Docker services..."
docker-compose up -d postgres redis

echo ""
echo "⏳ Waiting for databases to be ready..."
sleep 10

echo ""
echo "📊 Initializing database..."
python -c "from models.database import init_database; from config import get_settings; init_database(get_settings().database_url)" 2>/dev/null && echo "✅ Database initialized" || echo "⚠️  Database already initialized or error occurred"

echo ""
echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "  1. Edit .env and set your API_KEY"
echo "  2. Start the full stack: docker-compose up -d"
echo "  3. View logs: docker-compose logs -f"
echo "  4. Access API docs: http://localhost:8000/docs"
echo "  5. Monitor workers: http://localhost:5555"
echo ""
echo "Or run locally:"
echo "  1. Terminal 1: uvicorn main:app --reload"
echo "  2. Terminal 2: celery -A queue.celery_app worker --loglevel=info"
echo ""
