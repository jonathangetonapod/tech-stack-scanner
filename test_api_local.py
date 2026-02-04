"""
Test API endpoints locally without requiring databases
Uses mock data and in-memory storage
"""
import requests
import json
import time

API_BASE = "http://localhost:8000"

def test_api():
    print("🧪 Testing Tech Stack Scanner API")
    print("=" * 60)
    print()

    # Test 1: Health check
    print("1. Testing /health endpoint...")
    try:
        response = requests.get(f"{API_BASE}/health", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"   ✅ Status: {data['status']}")
            print(f"   ✅ Playbook version: {data['playbook_version']}")
            print(f"   ✅ Technologies in playbook: {data['technologies_in_playbook']}")
        else:
            print(f"   ❌ Error: {response.status_code}")
            return
    except requests.exceptions.ConnectionError:
        print("   ❌ Cannot connect to API. Is it running?")
        print()
        print("   To start the API:")
        print("   $ source venv/bin/activate")
        print("   $ REDIS_URL='' DATABASE_URL='' uvicorn main:app --reload")
        print()
        return
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return

    print()

    # Test 2: Manual scan (doesn't need database)
    print("2. Testing /scan/manual endpoint...")
    try:
        response = requests.post(
            f"{API_BASE}/scan/manual",
            headers={"X-API-Key": "your-secret-api-key-change-this"},
            json={
                "technologies": ["HubSpot", "Shopify", "Slack", "Google Workspace", "Stripe"],
                "company_name": "Test Company",
                "industry": "ecommerce"
            },
            timeout=10
        )

        if response.status_code == 200:
            data = response.json()
            print(f"   ✅ Success!")
            print(f"   📊 Technologies detected: {data['scan_summary']['technologies_detected']}")
            print(f"   🤖 Automations found: {data['scan_summary']['automations_found']}")
            print(f"   ⏰ Monthly hours saved: {data['scan_summary']['estimated_monthly_hours_saved']}")
            print()

            # Show top 3 quick wins
            quick_wins = data['automation_report']['quick_wins']
            if quick_wins:
                print("   🚀 Top Quick Wins:")
                for i, auto in enumerate(quick_wins[:3], 1):
                    print(f"      {i}. {auto['title']}")
                    print(f"         Setup: {auto['setup_time']}, Saves: {auto['monthly_hours_saved']}h/month")
        else:
            print(f"   ❌ Error: {response.status_code} - {response.text}")

    except Exception as e:
        print(f"   ❌ Error: {e}")

    print()

    # Test 3: Try domain scan (might fail without database)
    print("3. Testing /scan endpoint...")
    try:
        response = requests.post(
            f"{API_BASE}/scan",
            headers={"X-API-Key": "your-secret-api-key-change-this"},
            json={
                "domain": "shopify.com",
                "company_name": "Shopify",
                "industry": "ecommerce",
                "scan_type": "balanced"
            },
            timeout=30
        )

        if response.status_code == 200:
            data = response.json()
            print(f"   ✅ Success!")
            print(f"   📊 Technologies detected: {data['scan_summary']['technologies_detected']}")
            print(f"   🤖 Automations found: {data['scan_summary']['automations_found']}")

            # Show detected technologies
            if data['detected_technologies']:
                print()
                print("   🔍 Detected technologies:")
                for tech in data['detected_technologies'][:5]:
                    print(f"      - {tech['name']} ({tech['category']}) via {tech['detected_via']}")
        else:
            print(f"   ⚠️  Scan endpoint error (may need Redis/PostgreSQL)")
            print(f"      Status: {response.status_code}")

    except Exception as e:
        print(f"   ⚠️  Scan endpoint unavailable (may need databases)")

    print()
    print("=" * 60)
    print("✅ Testing complete!")
    print()
    print("Next steps:")
    print("  - View interactive API docs: http://localhost:8000/docs")
    print("  - Start full Docker stack: docker-compose up -d")
    print("  - Monitor workers: http://localhost:5555 (after starting Docker)")


if __name__ == "__main__":
    test_api()
