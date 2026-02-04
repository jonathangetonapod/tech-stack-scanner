"""
Simple API test script
Run: python scripts/test_api.py
"""
import requests
import json
import time

API_BASE = "http://localhost:8000"
API_KEY = "your-secret-api-key-change-this"  # Change this to match your .env

def test_health():
    """Test health endpoint"""
    print("Testing /health endpoint...")
    response = requests.get(f"{API_BASE}/health")
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    print()

def test_scan():
    """Test single domain scan"""
    print("Testing /scan endpoint with hubspot.com...")
    response = requests.post(
        f"{API_BASE}/scan",
        headers={"X-API-Key": API_KEY},
        json={
            "domain": "hubspot.com",
            "company_name": "HubSpot",
            "industry": "saas",
            "scan_type": "balanced"
        }
    )
    print(f"Status: {response.status_code}")

    if response.status_code == 200:
        data = response.json()
        print(f"Technologies detected: {data['scan_summary']['technologies_detected']}")
        print(f"Automations found: {data['scan_summary']['automations_found']}")
        print(f"Monthly hours saved: {data['scan_summary']['estimated_monthly_hours_saved']}")

        print("\nTop 3 technologies:")
        for tech in data['detected_technologies'][:3]:
            print(f"  - {tech['name']} ({tech['category']}) - Confidence: {tech['confidence']}%")

        print("\nQuick wins:")
        for auto in data['automation_report']['quick_wins'][:3]:
            print(f"  - {auto['title']} (saves {auto['monthly_hours_saved']} hours/month)")
    else:
        print(f"Error: {response.text}")
    print()

def test_manual():
    """Test manual tech stack input"""
    print("Testing /scan/manual endpoint...")
    response = requests.post(
        f"{API_BASE}/scan/manual",
        headers={"X-API-Key": API_KEY},
        json={
            "technologies": ["HubSpot", "Shopify", "Slack", "Google Workspace"],
            "company_name": "Test Corp",
            "industry": "ecommerce"
        }
    )
    print(f"Status: {response.status_code}")

    if response.status_code == 200:
        data = response.json()
        print(f"Automations found: {data['scan_summary']['automations_found']}")
        print(f"Monthly hours saved: {data['scan_summary']['estimated_monthly_hours_saved']}")
    else:
        print(f"Error: {response.text}")
    print()

def test_batch():
    """Test batch processing"""
    print("Testing batch endpoints...")

    # Create test CSV
    csv_content = """domain,company_name,industry
shopify.com,Shopify,ecommerce
stripe.com,Stripe,saas
notion.so,Notion,saas"""

    # Upload batch
    print("Uploading batch...")
    response = requests.post(
        f"{API_BASE}/batch",
        headers={"X-API-Key": API_KEY},
        files={"file": ("test.csv", csv_content, "text/csv")},
        data={"scan_type": "balanced"}
    )

    if response.status_code != 200:
        print(f"Error creating batch: {response.text}")
        return

    batch_data = response.json()
    batch_id = batch_data['batch_id']
    print(f"Batch created: {batch_id}")
    print(f"Total domains: {batch_data['total_domains']}")
    print(f"To scan: {batch_data['to_scan']}")
    print(f"Estimated time: {batch_data['estimated_completion_minutes']:.1f} minutes")

    # Check status
    print("\nChecking batch status...")
    time.sleep(2)

    response = requests.get(
        f"{API_BASE}/batch/{batch_id}/status",
        headers={"X-API-Key": API_KEY}
    )

    if response.status_code == 200:
        status = response.json()
        print(f"Status: {status['status']}")
        print(f"Progress: {status['progress']['completed']}/{status['progress']['total']} ({status['progress']['percent']:.1f}%)")

    print()

if __name__ == "__main__":
    print("🧪 Tech Stack Scanner API Test Suite")
    print("=" * 50)
    print()

    try:
        test_health()
        test_manual()
        test_scan()
        test_batch()

        print("✅ All tests completed!")
        print("\nNext steps:")
        print("  - View API docs: http://localhost:8000/docs")
        print("  - Monitor workers: http://localhost:5555")

    except requests.exceptions.ConnectionError:
        print("❌ Error: Could not connect to API")
        print("   Make sure the API is running: docker-compose up -d")
        print("   Or: uvicorn main:app --reload")
    except Exception as e:
        print(f"❌ Error: {e}")
