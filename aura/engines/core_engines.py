from typing import Dict, Any
from aura.model_router import SmartModelRouter


class CoreEngines:
    """
    AURA ના 4 મુખ્ય એન્જિન્સ:
    1. Possibility Simulation Engine (અનેક ઉકેલોની તુલના)
    2. Independent Verification Engine (સ્વતંત્ર Critic & Judge)
    3. Self-Healing Engine (Error શોધીને Auto-Fix)
    4. AI Research & Discovery Engine (નવી ટેક્નોલોજી અને આર્કિટેક્ચર રિસર્ચ)
    """

    def __init__(self, router: SmartModelRouter, app_rules: str = ""):
        self.router = router
        self.app_rules = app_rules

    def simulate_possibilities(self, goal: str, current_context: str = "") -> Dict[str, Any]:
        """એક જ સમસ્યાના 3 થી 5 અલગ ઉકેલો વિચારીને Speed, Safety અને Scalability ની તુલના કરે છે."""
        system_prompt = (
            "You are AURA's Possibility Simulation Engine. "
            "Follow these strict rules:\n" + self.app_rules
        )
        prompt = (
            f"Goal/Task: {goal}\n"
            f"Current App Context: {current_context}\n\n"
            "Generate 3 distinct architectural solutions (Solution A: Minimal safe patch, "
            "Solution B: Modular upgrade, Solution C: Advanced scalable design). "
            "Compare them on: 1) Crash Risk, 2) Speed, 3) Security, 4) Maintainability. "
            "Recommend the safest and best option clearly."
        )
        return self.router.generate(prompt, system_prompt=system_prompt, tier="complex")

    def verify_independently(self, proposed_code: str, goal: str) -> Dict[str, Any]:
        """બીજા એજન્ટે લખેલા કોડની સ્વતંત્ર Critic તરીકે તપાસ કરે છે."""
        system_prompt = (
            "You are AURA's Independent Verification & Critic Engine. "
            "Your job is to find bugs, logic flaws, missing imports, or broken existing features. "
            "Be strict. End your response with VERDICT: APPROVE or VERDICT: REJECT."
        )
        prompt = (
            f"Original Goal: {goal}\n\n"
            f"Proposed Code:\n```python\n{proposed_code}\n```\n\n"
            "Check for: 1) Breaking changes to existing endpoints, 2) Security leaks, "
            "3) Edge cases, 4) Cleanliness."
        )
        return self.router.generate(prompt, system_prompt=system_prompt, tier="complex")

    def self_heal(self, error_log: str, broken_code: str) -> Dict[str, Any]:
        """Error નું મૂળ કારણ શોધીને માત્ર જરૂરી લાઈનમાં જ સુરક્ષિત ફિક્સ આપે છે."""
        system_prompt = (
            "You are AURA's Self-Healing Engine. "
            "Do NOT rewrite the whole file unnecessarily. Find the exact root cause and fix it safely."
        )
        prompt = (
            f"Error Traceback:\n{error_log}\n\n"
            f"Relevant Code:\n```python\n{broken_code}\n```\n\n"
            "1) Explain the root cause briefly.\n"
            "2) Provide the exact fixed Python code."
        )
        return self.router.generate(prompt, system_prompt=system_prompt, tier="complex")

    def research_topic(self, topic: str) -> Dict[str, Any]:
        """નવી AI ટેક્નોલોજી, મોડલ્સ કે અલ્ગોરિધમ પર પ્રેક્ટિકલ રિસર્ચ રિપોર્ટ આપે છે."""
        system_prompt = (
            "You are AURA's AI Research & Discovery Engine. "
            "Provide concise, practical, production-ready insights suitable for a lightweight Python/FastAPI cloud server."
        )
        prompt = (
            f"Research Topic: {topic}\n\n"
            "Provide: 1) Best modern approach, 2) Lightweight Python libraries, "
            "3) Cost/Performance trade-offs, 4) Integration steps."
        )
        return self.router.generate(prompt, system_prompt=system_prompt, tier="fast")
