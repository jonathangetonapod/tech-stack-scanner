"""
DNS Scanner - Layer 2 Detection
Detects technologies from DNS records (MX, TXT, etc.)
"""
import dns.resolver
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)


class DNSScanner:
    """Scan DNS records to detect email providers and SaaS tools"""

    def __init__(self, timeout: int = 5):
        self.timeout = timeout
        self.resolver = dns.resolver.Resolver()
        self.resolver.timeout = timeout
        self.resolver.lifetime = timeout

    def scan(self, domain: str) -> List[Dict]:
        """
        Scan domain DNS records and return detected technologies

        Returns:
            List of dicts with: name, category, confidence, version, detected_via
        """
        detected = []

        # Detect email provider from MX records
        email_provider = self._detect_email_provider(domain)
        if email_provider:
            detected.append(email_provider)

        # Detect services from TXT/SPF records
        services = self._detect_from_txt_records(domain)
        detected.extend(services)

        return detected

    def _detect_email_provider(self, domain: str) -> Optional[Dict]:
        """Detect email provider from MX records"""
        try:
            mx_records = dns.resolver.resolve(domain, 'MX')
            mx_hosts = [str(r.exchange).lower() for r in mx_records]

            # Check against known providers
            for mx in mx_hosts:
                if 'google' in mx or 'gmail' in mx:
                    return {
                        'name': 'Google Workspace',
                        'category': 'Email Provider',
                        'confidence': 95,
                        'version': None,
                        'detected_via': 'mx_records'
                    }
                elif 'outlook' in mx or 'microsoft' in mx or 'protection.outlook.com' in mx:
                    return {
                        'name': 'Microsoft 365',
                        'category': 'Email Provider',
                        'confidence': 95,
                        'version': None,
                        'detected_via': 'mx_records'
                    }
                elif 'zoho' in mx:
                    return {
                        'name': 'Zoho Mail',
                        'category': 'Email Provider',
                        'confidence': 95,
                        'version': None,
                        'detected_via': 'mx_records'
                    }
                elif 'protonmail' in mx:
                    return {
                        'name': 'ProtonMail',
                        'category': 'Email Provider',
                        'confidence': 95,
                        'version': None,
                        'detected_via': 'mx_records'
                    }
                elif 'fastmail' in mx:
                    return {
                        'name': 'Fastmail',
                        'category': 'Email Provider',
                        'confidence': 95,
                        'version': None,
                        'detected_via': 'mx_records'
                    }
                elif 'mimecast' in mx:
                    return {
                        'name': 'Mimecast',
                        'category': 'Email Security',
                        'confidence': 95,
                        'version': None,
                        'detected_via': 'mx_records'
                    }
                elif 'pphosted' in mx:
                    return {
                        'name': 'Proofpoint',
                        'category': 'Email Security',
                        'confidence': 95,
                        'version': None,
                        'detected_via': 'mx_records'
                    }

        except dns.resolver.NXDOMAIN:
            logger.warning(f"Domain {domain} does not exist")
        except dns.resolver.NoAnswer:
            logger.debug(f"No MX records for {domain}")
        except dns.resolver.Timeout:
            logger.warning(f"DNS timeout for {domain}")
        except Exception as e:
            logger.error(f"Error checking MX records for {domain}: {e}")

        return None

    def _detect_from_txt_records(self, domain: str) -> List[Dict]:
        """Detect services from TXT/SPF records"""
        detected = []
        detected_names = set()  # Prevent duplicates

        try:
            txt_records = dns.resolver.resolve(domain, 'TXT')

            for record in txt_records:
                txt = str(record).lower()

                # Email sending platforms
                checks = [
                    ('sendgrid.net', 'SendGrid', 'Email Sending'),
                    ('mailchimp.com', 'Mailchimp', 'Email Marketing'),
                    ('mandrillapp.com', 'Mailchimp', 'Email Marketing'),
                    ('mailgun.org', 'Mailgun', 'Email Sending'),
                    ('amazonses.com', 'Amazon SES', 'Email Sending'),
                    ('_spf.hubspot.com', 'HubSpot', 'CRM/Marketing'),
                    ('salesforce.com', 'Salesforce', 'CRM'),
                    ('zendesk.com', 'Zendesk', 'Support'),
                    ('freshdesk.com', 'Freshdesk', 'Support'),
                    ('intercom.io', 'Intercom', 'Customer Support'),
                    ('postmarkapp.com', 'Postmark', 'Email Sending'),
                    ('activecampaign.com', 'ActiveCampaign', 'Email Marketing'),
                    ('convertkit.com', 'ConvertKit', 'Email Marketing'),
                    ('klaviyo.com', 'Klaviyo', 'Email Marketing'),
                    ('constantcontact.com', 'Constant Contact', 'Email Marketing'),
                    ('sendinblue.com', 'Brevo', 'Email Marketing'),
                    ('brevo.com', 'Brevo', 'Email Marketing'),
                    ('sparkpost.com', 'SparkPost', 'Email Sending'),
                    ('elastic-email.com', 'Elastic Email', 'Email Sending'),
                    ('pepipost.com', 'Pepipost', 'Email Sending'),
                    ('mailjet.com', 'Mailjet', 'Email Sending'),
                    ('spf.protection.outlook.com', 'Microsoft 365', 'Email Provider'),
                    ('_spf.google.com', 'Google Workspace', 'Email Provider'),
                    ('stripe.com', 'Stripe', 'Payment Processing'),
                    ('paypal.com', 'PayPal', 'Payment Processing'),
                    ('shopify.com', 'Shopify', 'Ecommerce'),
                    ('atlassian.net', 'Atlassian', 'Collaboration'),
                    ('slack.com', 'Slack', 'Team Communication'),
                    ('zoom.us', 'Zoom', 'Video Conferencing'),
                    ('docusign.net', 'DocuSign', 'E-Signature'),
                    ('calendly.com', 'Calendly', 'Scheduling'),
                    ('typeform.com', 'Typeform', 'Forms'),
                ]

                for pattern, name, category in checks:
                    if pattern in txt and name not in detected_names:
                        detected.append({
                            'name': name,
                            'category': category,
                            'confidence': 90,
                            'version': None,
                            'detected_via': 'txt_records'
                        })
                        detected_names.add(name)

        except dns.resolver.NXDOMAIN:
            pass  # Already logged in MX check
        except dns.resolver.NoAnswer:
            logger.debug(f"No TXT records for {domain}")
        except dns.resolver.Timeout:
            logger.warning(f"DNS timeout for TXT records on {domain}")
        except Exception as e:
            logger.error(f"Error checking TXT records for {domain}: {e}")

        return detected


# Standalone function for easy import
def scan_dns(domain: str, timeout: int = 5) -> List[Dict]:
    """
    Convenience function to scan DNS records

    Args:
        domain: Domain to scan
        timeout: DNS query timeout in seconds

    Returns:
        List of detected technologies
    """
    scanner = DNSScanner(timeout=timeout)
    return scanner.scan(domain)
