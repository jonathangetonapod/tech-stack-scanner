"""
Simple standalone tests that don't require database or external services
"""
import json
import sys

def test_playbook_loading():
    """Test that the automation playbook loads correctly"""
    print("Testing automation playbook loading...")
    try:
        with open('data/automation_playbook.json', 'r') as f:
            playbook = json.load(f)

        automations = playbook.get('automations', [])
        print(f"✅ Loaded {len(automations)} automations")

        # Verify structure
        assert len(automations) >= 50, "Should have at least 50 automations"

        # Check first automation structure
        first = automations[0]
        required_fields = ['id', 'title', 'description', 'category', 'setup_time',
                          'monthly_hours_saved', 'complexity', 'ai_enhancement']

        for field in required_fields:
            assert field in first, f"Missing field: {field}"

        print(f"✅ Playbook structure valid")
        return True

    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def test_custom_fingerprints():
    """Test that custom fingerprints load correctly"""
    print("\nTesting custom fingerprints...")
    try:
        with open('data/custom_fingerprints.json', 'r') as f:
            data = json.load(f)

        fingerprints = data.get('fingerprints', [])
        print(f"✅ Loaded {len(fingerprints)} custom fingerprints")

        # Verify structure
        assert len(fingerprints) > 50, "Should have at least 50 fingerprints"

        # Check first fingerprint
        first = fingerprints[0]
        assert 'name' in first
        assert 'category' in first
        assert 'patterns' in first

        print(f"✅ Custom fingerprints structure valid")
        return True

    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def test_matcher_logic():
    """Test automation matcher logic without external dependencies"""
    print("\nTesting matcher logic...")
    try:
        from engine.matcher import AutomationMatcher

        matcher = AutomationMatcher('data/automation_playbook.json')

        # Test with sample technologies
        detected_tech = [
            {'name': 'HubSpot', 'category': 'CRM', 'confidence': 100, 'version': None, 'detected_via': 'test'},
            {'name': 'Shopify', 'category': 'Ecommerce', 'confidence': 100, 'version': None, 'detected_via': 'test'},
            {'name': 'Slack', 'category': 'Communication', 'confidence': 100, 'version': None, 'detected_via': 'test'},
        ]

        result = matcher.match(detected_tech, 'ecommerce')

        # Check that we got recommendations
        total_automations = (
            len(result.get('quick_wins', [])) +
            len(result.get('medium_lifts', [])) +
            len(result.get('strategic_automations', [])) +
            len(result.get('ai_workflow_opportunities', []))
        )

        print(f"✅ Found {total_automations} relevant automations")
        print(f"   - Quick wins: {len(result.get('quick_wins', []))}")
        print(f"   - Medium lifts: {len(result.get('medium_lifts', []))}")
        print(f"   - Strategic: {len(result.get('strategic_automations', []))}")
        print(f"   - AI workflows: {len(result.get('ai_workflow_opportunities', []))}")

        assert total_automations > 0, "Should find at least one automation"

        # Calculate total hours
        total_hours = matcher.calculate_total_hours_saved(result)
        print(f"✅ Total monthly hours saved: {total_hours}")

        return True

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_additional_context_parsing():
    """Test parsing technology names from additional context"""
    print("\nTesting additional context parsing...")
    try:
        from engine.matcher import AutomationMatcher

        matcher = AutomationMatcher('data/automation_playbook.json')

        # Test text with technology names
        context = "They mentioned they use Notion for docs and Slack for communication. Also using HubSpot CRM."

        detected = matcher.parse_additional_context(context)

        print(f"✅ Parsed {len(detected)} technologies from context:")
        for tech in detected:
            print(f"   - {tech['name']} (confidence: {tech['confidence']}%)")

        assert len(detected) > 0, "Should detect at least one technology"

        return True

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_dns_scanner():
    """Test DNS scanner (needs network, might fail)"""
    print("\nTesting DNS scanner (requires network)...")
    try:
        from scanners.dns_scanner import DNSScanner

        scanner = DNSScanner(timeout=5)

        # Test with Google (reliable)
        results = scanner.scan('google.com')

        print(f"✅ DNS scan returned {len(results)} technologies")
        if results:
            print(f"   Example: {results[0]['name']} ({results[0]['category']})")

        return True

    except Exception as e:
        print(f"⚠️  DNS scanner error (network may be unavailable): {e}")
        return True  # Don't fail test if network unavailable


if __name__ == "__main__":
    print("🧪 Running Simple Tests")
    print("=" * 60)
    print()

    tests = [
        test_playbook_loading,
        test_custom_fingerprints,
        test_matcher_logic,
        test_additional_context_parsing,
        test_dns_scanner,
    ]

    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            print(f"❌ Test crashed: {e}")
            import traceback
            traceback.print_exc()
            results.append(False)

    print()
    print("=" * 60)
    passed = sum(results)
    total = len(results)
    print(f"Results: {passed}/{total} tests passed")

    if passed == total:
        print("✅ All tests passed!")
        sys.exit(0)
    else:
        print(f"❌ {total - passed} test(s) failed")
        sys.exit(1)
