"""
Automation Matcher Engine
Matches detected technologies to automation recommendations from playbook
"""
import json
from typing import List, Dict, Optional
from pathlib import Path
import logging
from rapidfuzz import fuzz, process

logger = logging.getLogger(__name__)


class AutomationMatcher:
    """Match detected technologies to automation opportunities"""

    def __init__(self, playbook_path: str = "data/automation_playbook.json"):
        self.playbook = self._load_playbook(playbook_path)
        self.automations = self.playbook.get('automations', [])
        self.playbook_version = self.playbook.get('playbook_version', 'unknown')

        # Build tech name lookup for additional_context parsing
        self.known_tech_names = self._build_tech_names()

    def _load_playbook(self, path: str) -> Dict:
        """Load automation playbook from JSON"""
        try:
            playbook_file = Path(path)
            if playbook_file.exists():
                with open(playbook_file, 'r') as f:
                    playbook = json.load(f)
                    logger.info(f"Loaded playbook with {len(playbook.get('automations', []))} automations")
                    return playbook
            else:
                logger.error(f"Playbook file not found: {path}")
                return {'automations': [], 'playbook_version': 'unknown'}
        except Exception as e:
            logger.error(f"Error loading playbook: {e}")
            return {'automations': [], 'playbook_version': 'unknown'}

    def _build_tech_names(self) -> set:
        """Build set of known technology names from playbook for fuzzy matching"""
        tech_names = set()
        for automation in self.automations:
            tech_names.update(automation.get('requires_any', []))
            tech_names.update(automation.get('requires_all', []))
            tech_names.update(automation.get('enhanced_by', []))
        return tech_names

    def parse_additional_context(self, text: str) -> List[Dict]:
        """
        Parse additional_context for technology names using fuzzy matching

        Returns:
            List of detected technologies from context
        """
        if not text or not self.known_tech_names:
            return []

        detected = []
        detected_names = set()

        # Use fuzzy matching to find tech names in the text
        matches = process.extract(
            text,
            self.known_tech_names,
            scorer=fuzz.partial_ratio,
            limit=None,
            score_cutoff=85  # High threshold to avoid false positives
        )

        for tech_name, score, _ in matches:
            if tech_name not in detected_names:
                detected.append({
                    'name': tech_name,
                    'category': 'Unknown',
                    'confidence': 80,  # Lower confidence for context-based detection
                    'version': None,
                    'detected_via': 'additional_context'
                })
                detected_names.add(tech_name)

        if detected:
            logger.info(f"Parsed {len(detected)} technologies from additional context")

        return detected

    def match(
        self,
        detected_technologies: List[Dict],
        industry: Optional[str] = None
    ) -> Dict:
        """
        Match detected technologies to automation recommendations

        Args:
            detected_technologies: List of detected tech dicts
            industry: Optional industry for filtering

        Returns:
            Dict with categorized automation recommendations
        """
        # Extract technology names
        tech_names = set([tech['name'] for tech in detected_technologies])

        # Match automations
        matched_automations = []

        for automation in self.automations:
            if self._is_match(automation, tech_names, industry):
                score = self._score_automation(automation, tech_names)
                matched_automations.append((automation, score))

        # Sort by score (highest first)
        matched_automations.sort(key=lambda x: x[1], reverse=True)

        # Categorize automations
        categorized = {
            'quick_wins': [],
            'medium_lifts': [],
            'strategic_automations': [],
            'ai_workflow_opportunities': []
        }

        for automation, score in matched_automations:
            category = automation['category']
            formatted = self._format_automation(automation, tech_names)

            if category == 'quick_win':
                categorized['quick_wins'].append(formatted)
            elif category == 'medium_lift':
                categorized['medium_lifts'].append(formatted)
            elif category == 'strategic_automation':
                categorized['strategic_automations'].append(formatted)
            elif category == 'ai_workflow':
                categorized['ai_workflow_opportunities'].append(formatted)

        return categorized

    def _is_match(self, automation: Dict, tech_names: set, industry: Optional[str]) -> bool:
        """Check if automation matches the detected tech and industry"""
        # Check requires_all
        requires_all = automation.get('requires_all', [])
        if requires_all:
            if not all(tech in tech_names for tech in requires_all):
                return False

        # Check requires_any
        requires_any = automation.get('requires_any', [])
        if requires_any:
            if not any(tech in tech_names for tech in requires_any):
                return False

        # If both are empty, it matches all tech stacks
        if not requires_all and not requires_any:
            pass  # Universal automation

        # Check industry filter
        industries = automation.get('industries', [])
        if industries and industry:
            if industry not in industries:
                return False  # Industry specific and doesn't match

        return True

    def _score_automation(self, automation: Dict, tech_names: set) -> float:
        """Score automation based on match quality and potential impact"""
        score = 0.0

        # Base score from requirements met
        requires_any = set(automation.get('requires_any', []))
        requires_all = set(automation.get('requires_all', []))

        # Full match on requires_all
        if requires_all and requires_all.issubset(tech_names):
            score += 100

        # Partial match on requires_any
        if requires_any:
            matches = len(requires_any.intersection(tech_names))
            score += (matches / len(requires_any)) * 50

        # Bonus for enhanced_by technologies
        enhanced_by = set(automation.get('enhanced_by', []))
        if enhanced_by:
            enhancements = len(enhanced_by.intersection(tech_names))
            score += enhancements * 25

        # Factor in potential impact
        monthly_hours = automation.get('monthly_hours_saved', 0)
        score += monthly_hours * 2

        # Penalize complexity
        complexity = automation.get('complexity', 3)
        score -= complexity * 5

        return score

    def _format_automation(self, automation: Dict, tech_names: set) -> Dict:
        """Format automation for response"""
        # Replace placeholders in tools_involved_template
        tools_template = automation.get('tools_involved_template', '')
        tools_involved = []

        # Simple placeholder replacement
        for tech in tech_names:
            tech_lower = tech.lower()
            if '{crm}' in tools_template and any(crm in tech_lower for crm in ['hubspot', 'salesforce', 'pipedrive']):
                tools_template = tools_template.replace('{crm}', tech)
                tools_involved.append(tech)
            elif '{ecommerce}' in tools_template and any(ec in tech_lower for ec in ['shopify', 'woocommerce', 'bigcommerce']):
                tools_template = tools_template.replace('{ecommerce}', tech)
                tools_involved.append(tech)
            elif '{calendar}' in tools_template and any(cal in tech_lower for cal in ['google workspace', 'microsoft 365', 'calendly']):
                tools_template = tools_template.replace('{calendar}', tech)
                tools_involved.append(tech)
            elif '{email}' in tools_template and 'workspace' in tech_lower or '365' in tech_lower:
                tools_template = tools_template.replace('{email}', tech)
                tools_involved.append(tech)

        # Add enhanced_by tools if detected
        enhanced_by = automation.get('enhanced_by', [])
        for tech in enhanced_by:
            if tech in tech_names and tech not in tools_involved:
                tools_involved.append(tech)

        # If tools_involved is empty, use requires_any/all
        if not tools_involved:
            tools_involved = list(set(
                automation.get('requires_any', []) + automation.get('requires_all', [])
            ))

        return {
            'id': automation['id'],
            'title': automation['title'],
            'description': automation['description'],
            'tools_involved': tools_involved,
            'setup_time': automation['setup_time'],
            'monthly_hours_saved': automation['monthly_hours_saved'],
            'complexity': automation['complexity'],
            'ai_enhancement': automation['ai_enhancement']
        }

    def calculate_total_hours_saved(self, automation_report: Dict) -> int:
        """Calculate total monthly hours saved from all automations"""
        total = 0
        for category in automation_report.values():
            if isinstance(category, list):
                for automation in category:
                    total += automation.get('monthly_hours_saved', 0)
        return total


# Standalone function
def match_automations(
    detected_technologies: List[Dict],
    industry: Optional[str] = None,
    playbook_path: str = "data/automation_playbook.json"
) -> Dict:
    """
    Convenience function to match automations

    Args:
        detected_technologies: List of detected tech dicts
        industry: Optional industry filter
        playbook_path: Path to automation playbook

    Returns:
        Dict with categorized automation recommendations
    """
    matcher = AutomationMatcher(playbook_path=playbook_path)
    return matcher.match(detected_technologies, industry)
