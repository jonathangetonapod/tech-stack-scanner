# Tech Stack Scanner API

A reverse lead magnet tool for AI agencies. Scan company domains, detect their tech stack, and automatically match them to specific automation & AI workflow opportunities.

## Features

- **3-Layer Tech Detection**:
  - DNS/MX records (email providers, SaaS tools)
  - Wappalyzer fingerprints (7,232+ technologies)
  - Custom fingerprints (modern tools like Calendly, Drift, Notion)

- **50+ Automation Recommendations**: Categorized by complexity (quick wins, medium lifts, strategic automations, AI workflows)

- **Batch Processing**: Scan 20,000 domains in ~10-15 minutes with parallel processing

- **Smart Caching**: 30-day Redis cache with 50%+ hit rates on repeat scans

- **Clay Integration**: Structured JSON responses perfect for Clay enrichment workflows

## Architecture

```
FastAPI API Server
    ↓
3-Layer Detection (DNS + Wap + Custom)
    ↓
Automation Matcher Engine
    ↓
Redis Cache + PostgreSQL Storage
    ↓
Celery Workers (Background Processing)
```

## Quick Start

### 1. Clone and Setup

```bash
git clone <your-repo>
cd tech-stack-scanner

# Copy environment file
cp .env.example .env

# Edit .env and set your API key
nano .env
```

### 2. Install Dependencies (Local Development)

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Setup Databases

**Option A: Using Docker** (Recommended)

```bash
# Start only databases
docker-compose up -d postgres redis

# Initialize database
python -c "from models.database import init_database; from config import get_settings; init_database(get_settings().database_url)"
```

**Option B: Local Installation**

```bash
# Install PostgreSQL and Redis
# macOS:
brew install postgresql redis
brew services start postgresql
brew services start redis

# Create database
createdb techscanner

# Initialize database
python -c "from models.database import init_database; from config import get_settings; init_database(get_settings().database_url)"
```

### 4. Run the Application

**Option A: Docker (Full Stack)**

```bash
# Start everything
docker-compose up -d

# Scale workers for higher throughput
docker-compose up -d --scale worker=16

# View logs
docker-compose logs -f api

# Access:
# - API: http://localhost:8000
# - Docs: http://localhost:8000/docs
# - Flower (monitor): http://localhost:5555
```

**Option B: Local Development**

```bash
# Terminal 1: Start API
uvicorn main:app --reload --port 8000

# Terminal 2: Start Celery Worker
celery -A queue.celery_app worker --loglevel=info --concurrency=10

# Terminal 3: Start Flower (optional)
celery -A queue.celery_app flower --port=5555
```

## API Endpoints

### Health Check

```bash
curl http://localhost:8000/health
```

### Scan Single Domain

```bash
curl -X POST http://localhost:8000/scan \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-api-key" \
  -d '{
    "domain": "hubspot.com",
    "company_name": "HubSpot",
    "industry": "saas",
    "scan_type": "balanced"
  }'
```

**Response:**
```json
{
  "success": true,
  "domain": "hubspot.com",
  "company_name": "HubSpot",
  "scan_summary": {
    "technologies_detected": 12,
    "automations_found": 18,
    "estimated_monthly_hours_saved": 85,
    "scan_timestamp": "2026-02-04T14:30:00Z"
  },
  "detected_technologies": [
    {
      "name": "HubSpot",
      "category": "CRM/Marketing",
      "confidence": 100,
      "version": null,
      "detected_via": "custom_fingerprint"
    }
  ],
  "automation_report": {
    "quick_wins": [...],
    "medium_lifts": [...],
    "strategic_automations": [...],
    "ai_workflow_opportunities": [...]
  }
}
```

### Manual Tech Stack Input

```bash
curl -X POST http://localhost:8000/scan/manual \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-api-key" \
  -d '{
    "technologies": ["HubSpot", "Shopify", "Slack", "Google Workspace"],
    "company_name": "Example Corp",
    "industry": "ecommerce"
  }'
```

### Batch Processing

**1. Upload CSV:**

```bash
curl -X POST http://localhost:8000/batch \
  -H "X-API-Key: your-api-key" \
  -F "file=@domains.csv" \
  -F "scan_type=balanced" \
  -F "industry=saas"
```

**CSV Format:**
```csv
domain,company_name,industry
example.com,Example Corp,saas
test.com,Test Inc,ecommerce
demo.com,Demo LLC,agency
```

**Response:**
```json
{
  "batch_id": "abc-123-def",
  "total_domains": 1000,
  "duplicates_removed": 50,
  "cached_results": 300,
  "to_scan": 700,
  "status": "processing",
  "estimated_completion_minutes": 7.5
}
```

**2. Check Status:**

```bash
curl http://localhost:8000/batch/abc-123-def/status \
  -H "X-API-Key: your-api-key"
```

**3. Download Results:**

```bash
curl http://localhost:8000/batch/abc-123-def/download \
  -H "X-API-Key: your-api-key" \
  -o results.csv
```

## Performance & Scaling

### Throughput Benchmarks

| Workers | Concurrency | Throughput | 20k Domains |
|---------|-------------|------------|-------------|
| 3       | 30 parallel | 180/min    | ~110 min    |
| 8       | 160 parallel| 960/min    | ~21 min     |
| 16      | 320 parallel| 1920/min   | ~10 min     |

### Scaling Workers

```bash
# Scale to 16 workers for maximum speed
docker-compose up -d --scale worker=16

# Scale back down after batch completes
docker-compose up -d --scale worker=3
```

### Cache Hit Rates

- First scan: 0% cache hit (full detection)
- Repeat domain scans: 100% cache hit (instant)
- Large batches with overlap: 30-50% cache hit

## Configuration

### Environment Variables

```bash
# API Configuration
API_KEY=your-secret-key               # Authentication key
PORT=8000                             # API port

# Database
DATABASE_URL=postgresql://...         # PostgreSQL connection

# Redis
REDIS_URL=redis://localhost:6379/0   # Redis connection

# Scanning
REQUEST_TIMEOUT=15                    # HTTP request timeout (seconds)
CACHE_TTL_DAYS=30                    # Cache retention period

# Workers
CELERY_WORKER_CONCURRENCY=20         # Tasks per worker
```

### Updating the Automation Playbook

Edit `data/automation_playbook.json` to add new automations:

```json
{
  "id": "new-automation",
  "title": "Automation Title",
  "description": "What it does",
  "category": "quick_win",
  "requires_any": ["HubSpot", "Salesforce"],
  "requires_all": [],
  "enhanced_by": ["Slack"],
  "industries": ["saas"],
  "setup_time": "2-3 hours",
  "monthly_hours_saved": 10,
  "complexity": 2,
  "ai_enhancement": "How AI makes it better"
}
```

No code changes needed - restart API to load new playbook.

## Development

### Project Structure

```
tech-stack-scanner/
├── main.py                      # FastAPI app
├── routes_batch.py              # Batch endpoints
├── config.py                    # Settings
├── models/
│   ├── requests.py              # Request schemas
│   ├── responses.py             # Response schemas
│   └── database.py              # SQLAlchemy models
├── scanners/
│   ├── dns_scanner.py           # DNS detection
│   ├── wap_scanner.py           # Wappalyzer detection
│   ├── custom_scanner.py        # Custom fingerprints
│   └── cache.py                 # Redis cache manager
├── engine/
│   └── matcher.py               # Automation matcher
├── queue/
│   ├── celery_app.py            # Celery config
│   └── tasks.py                 # Background tasks
└── data/
    ├── automation_playbook.json # 50+ automations
    └── custom_fingerprints.json # Custom tech patterns
```

### Running Tests

```bash
pytest tests/ -v
```

### Adding Custom Fingerprints

Edit `data/custom_fingerprints.json`:

```json
{
  "name": "NewTool",
  "category": "Category",
  "patterns": {
    "html": ["newtool.com", "newtool-widget"],
    "scripts": ["cdn.newtool.com/script.js"],
    "headers": {"x-powered-by": "NewTool"}
  }
}
```

## Deployment

### Production Checklist

- [ ] Change `API_KEY` in `.env` to a strong random key
- [ ] Change `DB_PASSWORD` to a secure password
- [ ] Set up SSL/TLS (use nginx reverse proxy)
- [ ] Configure firewall (only expose ports 80/443)
- [ ] Set up monitoring (Flower dashboard at port 5555)
- [ ] Configure backup for PostgreSQL database
- [ ] Set up log aggregation
- [ ] Review CORS settings in `main.py`

### Recommended Hardware

- **CPU**: 16+ cores (for parallel processing)
- **RAM**: 32-64 GB
- **Storage**: 100 GB SSD (for database + cache)
- **Network**: 1 Gbps+ (for external HTTP requests)

### Monitoring

- **Flower Dashboard**: http://localhost:5555 - Monitor Celery workers
- **API Docs**: http://localhost:8000/docs - Interactive API documentation
- **Health Check**: http://localhost:8000/health - System status

## Troubleshooting

### Workers Not Processing Jobs

```bash
# Check worker status
docker-compose logs worker

# Restart workers
docker-compose restart worker

# Check Redis connection
docker-compose exec redis redis-cli ping
```

### Database Connection Errors

```bash
# Check PostgreSQL status
docker-compose logs postgres

# Reinitialize database
python -c "from models.database import init_database; from config import get_settings; init_database(get_settings().database_url)"
```

### Cache Not Working

```bash
# Check Redis
docker-compose exec redis redis-cli info stats

# Clear cache
docker-compose exec redis redis-cli FLUSHDB
```

### Scans Timing Out

- Increase `REQUEST_TIMEOUT` in `.env`
- Some domains block automated requests - expected 5-10% failure rate
- Check if domain requires authentication

## API Integration Examples

### Clay Integration

1. In Clay, add "HTTP API" enrichment
2. Configure:
   - Method: POST
   - URL: `https://your-server.com/scan`
   - Headers: `X-API-Key: your-key`
   - Body: `{"domain": "{{domain}}", "industry": "{{industry}}"}`
3. Map response fields to Clay columns

### Python Client

```python
import requests

response = requests.post(
    "http://localhost:8000/scan",
    headers={"X-API-Key": "your-key"},
    json={
        "domain": "example.com",
        "industry": "saas"
    }
)

result = response.json()
print(f"Found {result['scan_summary']['automations_found']} automations")
```

## License

MIT License

## Support

For issues and questions, please open a GitHub issue.
