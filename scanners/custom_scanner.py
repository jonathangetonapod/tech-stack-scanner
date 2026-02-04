"""
Custom Scanner - Layer 3 Detection
Custom fingerprint matching for technologies not covered by wap
"""
import requests
import json
from typing import List, Dict, Optional
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class CustomScanner:
    """Scan using custom fingerprint patterns"""

    def __init__(self, fingerprints_path: str = "data/custom_fingerprints.json", timeout: int = 15):
        self.timeout = timeout
        self.fingerprints = self._load_fingerprints(fingerprints_path)
        self.user_agent = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
        )

    def _load_fingerprints(self, path: str) -> List[Dict]:
        """Load custom fingerprints from JSON file"""
        try:
            fingerprints_file = Path(path)
            if fingerprints_file.exists():
                with open(fingerprints_file, 'r') as f:
                    data = json.load(f)
                    fingerprints = data.get('fingerprints', [])
                    logger.info(f"Loaded {len(fingerprints)} custom fingerprints")
                    return fingerprints
            else:
                logger.warning(f"Custom fingerprints file not found: {path}")
                return []
        except Exception as e:
            logger.error(f"Error loading custom fingerprints: {e}")
            return []

    def scan(self, domain: str) -> List[Dict]:
        """
        Scan domain using custom fingerprints

        Returns:
            List of dicts with: name, category, confidence, version, detected_via
        """
        if not self.fingerprints:
            return []

        # Fetch the domain
        response = self._fetch_domain(domain)
        if not response:
            return []

        # Extract data to match against
        html = response.text.lower()
        headers = {k.lower(): v.lower() for k, v in response.headers.items()}

        # Find script sources
        scripts = self._extract_scripts(response.text)

        # Match against fingerprints
        detected = []
        detected_names = set()

        for fingerprint in self.fingerprints:
            name = fingerprint.get('name')
            category = fingerprint.get('category', 'Unknown')
            patterns = fingerprint.get('patterns', {})

            if name in detected_names:
                continue

            matched = False

            # Check HTML patterns
            if 'html' in patterns:
                for pattern in patterns['html']:
                    if pattern.lower() in html:
                        matched = True
                        break

            # Check script sources
            if not matched and 'scripts' in patterns:
                for pattern in patterns['scripts']:
                    if any(pattern.lower() in script.lower() for script in scripts):
                        matched = True
                        break

            # Check headers
            if not matched and 'headers' in patterns:
                for header_name, header_value in patterns['headers'].items():
                    if header_name.lower() in headers:
                        # If value is empty string, just check header exists
                        if header_value == "" or header_value.lower() in headers[header_name.lower()]:
                            matched = True
                            break

            if matched:
                detected.append({
                    'name': name,
                    'category': category,
                    'confidence': 90,
                    'version': None,
                    'detected_via': 'custom_fingerprint'
                })
                detected_names.add(name)

        if detected:
            logger.info(f"Detected {len(detected)} technologies via custom fingerprints on {domain}")

        return detected

    def _fetch_domain(self, domain: str) -> Optional[requests.Response]:
        """Fetch domain HTML"""
        for protocol in ['https', 'http']:
            url = f"{protocol}://{domain}"
            try:
                response = requests.get(
                    url,
                    timeout=self.timeout,
                    headers={'User-Agent': self.user_agent},
                    allow_redirects=True,
                    verify=False
                )
                if response.status_code == 200:
                    return response
            except Exception as e:
                logger.debug(f"Failed to fetch {url}: {e}")
                continue
        return None

    def _extract_scripts(self, html: str) -> List[str]:
        """Extract script src URLs from HTML"""
        scripts = []
        try:
            # Simple regex-free extraction
            html_lower = html.lower()
            idx = 0
            while True:
                idx = html_lower.find('<script', idx)
                if idx == -1:
                    break

                # Find src attribute
                src_idx = html_lower.find('src=', idx)
                if src_idx == -1 or src_idx > html_lower.find('>', idx):
                    idx += 1
                    continue

                # Extract the URL
                start = src_idx + 4
                if html[start] in ['"', "'"]:
                    quote = html[start]
                    start += 1
                    end = html.find(quote, start)
                else:
                    end = html.find(' ', start)
                    if end == -1:
                        end = html.find('>', start)

                if end != -1:
                    scripts.append(html[start:end])

                idx = end + 1

        except Exception as e:
            logger.error(f"Error extracting scripts: {e}")

        return scripts


# Standalone function
def scan_custom(domain: str, fingerprints_path: str = "data/custom_fingerprints.json", timeout: int = 15) -> List[Dict]:
    """
    Convenience function for custom scanning

    Args:
        domain: Domain to scan
        fingerprints_path: Path to custom fingerprints JSON
        timeout: HTTP timeout

    Returns:
        List of detected technologies
    """
    scanner = CustomScanner(fingerprints_path=fingerprints_path, timeout=timeout)
    return scanner.scan(domain)
