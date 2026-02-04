"""
Wap Scanner - Layer 1 Detection
Uses wap library (Wappalyzer fingerprints) for HTTP-based detection
"""
import requests
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)

# Try to import wap library
try:
    import wap
    WAP_AVAILABLE = True
except ImportError:
    WAP_AVAILABLE = False
    logger.warning("wap library not installed. Layer 1 detection will be limited.")


class WapScanner:
    """Scan websites using Wappalyzer fingerprints via wap library"""

    def __init__(self, timeout: int = 15, user_agent: str = None):
        self.timeout = timeout
        self.user_agent = user_agent or (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
        )

        # Load wap technologies database
        if WAP_AVAILABLE:
            try:
                self.technologies, self.categories = wap.load_file()
                logger.info(f"Loaded {len(self.technologies)} technologies from wap")
            except Exception as e:
                logger.error(f"Failed to load wap technologies: {e}")
                self.technologies = None
                self.categories = None
        else:
            self.technologies = None
            self.categories = None

    def scan(self, domain: str) -> List[Dict]:
        """
        Scan domain using wap library

        Returns:
            List of dicts with: name, category, confidence, version, detected_via
        """
        if not WAP_AVAILABLE or not self.technologies:
            logger.warning("wap not available, skipping Layer 1 detection")
            return []

        detected = []

        # Try HTTPS first, fallback to HTTP
        for protocol in ['https', 'http']:
            url = f"{protocol}://{domain}"
            try:
                response = self._fetch_url(url)
                if response:
                    detected = self._analyze_response(response)
                    if detected:
                        logger.info(f"Detected {len(detected)} technologies via wap on {url}")
                        break
            except Exception as e:
                logger.debug(f"Failed to scan {url}: {e}")
                continue

        return detected

    def _fetch_url(self, url: str) -> Optional[requests.Response]:
        """Fetch URL with proper headers and error handling"""
        try:
            response = requests.get(
                url,
                timeout=self.timeout,
                headers={
                    'User-Agent': self.user_agent,
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.5',
                    'Accept-Encoding': 'gzip, deflate',
                    'Connection': 'keep-alive',
                    'Upgrade-Insecure-Requests': '1'
                },
                allow_redirects=True,
                verify=False  # Allow self-signed certs
            )

            if response.status_code == 200:
                return response
            else:
                logger.debug(f"Got status {response.status_code} for {url}")
                return None

        except requests.exceptions.Timeout:
            logger.warning(f"Timeout fetching {url}")
        except requests.exceptions.ConnectionError:
            logger.warning(f"Connection error for {url}")
        except Exception as e:
            logger.error(f"Error fetching {url}: {e}")

        return None

    def _analyze_response(self, response: requests.Response) -> List[Dict]:
        """Analyze HTTP response using wap"""
        if not self.technologies:
            return []

        detected = []

        try:
            # Use wap to discover technologies
            matches = wap.discover_requests_technologies(self.technologies, response)

            for match in matches:
                # Extract technology info
                tech_name = match.technology.name
                version = match.version if hasattr(match, 'version') else None
                confidence = match.confidence if hasattr(match, 'confidence') else 100

                # Get categories
                categories = []
                if hasattr(match.technology, 'categories') and match.technology.categories:
                    categories = [cat.name for cat in match.technology.categories]

                category = categories[0] if categories else "Unknown"

                detected.append({
                    'name': tech_name,
                    'category': category,
                    'confidence': confidence,
                    'version': version,
                    'detected_via': 'wap_library'
                })

        except Exception as e:
            logger.error(f"Error analyzing response with wap: {e}")

        return detected


# Standalone function for easy import
def scan_wap(domain: str, timeout: int = 15) -> List[Dict]:
    """
    Convenience function to scan with wap

    Args:
        domain: Domain to scan
        timeout: HTTP request timeout in seconds

    Returns:
        List of detected technologies
    """
    scanner = WapScanner(timeout=timeout)
    return scanner.scan(domain)
