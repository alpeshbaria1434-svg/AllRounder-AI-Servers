import os
from typing import Dict, Any
from aura.model_router import SmartModelRouter
from aura.safety.controller import SafetyUpgradeController
from aura.engines.core_engines import CoreEngines


class AuraMasterBrain:
    """
    AURA Master Orchestrator:
    બધા એન્જિન્સ (Router, Core Engines, Safety Controller) ને એક સાથે જોડીને
    7-Step Workflow મુજબ સુરક્ષિત રીતે કામ ચલાવે છે.
    """

    def __init__(self):
        self.app_rules = self._load_rules()
        self.router = SmartModelRouter()
        self.safety = SafetyUpgradeController()
        self.engines = CoreEngines(self.router, self.app_rules)

    def _load_rules(self) -> str:
        try:
            if os.path.exists("APP_RULES.md"):
                with open("APP_RULES.md", "r", encoding="utf-8") as f:
                    return f.read()
        except Exception:
            pass
        return "Never push directly to main. Never hardcode API keys. Preserve existing features."

    def run_plan_and_simulate(self, command: str, file_path: str = "main.py") -> Dict[str, Any]:
        """Step 1-3: હાલની ફાઈલનું AST Analysis કરીને Multi-Possibility પ્લાન બનાવે છે."""
        context = "File not found locally."
        if os.path.exists(file_path):
            with open(file_path, "r", encoding="utf-8") as f:
                code = f.read()
            ast_info = self.safety.analyze_python_code(code)
            context = f"File: {file_path} | AST Summary: {ast_info}"

        simulation = self.engines.simulate_possibilities(command, context)
        return {
            "status": "ok",
            "file_analyzed": file_path,
            "context": context,
            "simulation": simulation,
        }

    def propose_safe_upgrade(self, file_path: str, new_code: str, goal: str) -> Dict[str, Any]:
        """Step 4-6: Independent Critic + Safety Gate પાસ કરીને GitHub Pull Request (PR) બનાવે છે."""
        # 1. Pre-Flight Safety Gate (Syntax + Security)
        gate = self.safety.verify_before_upgrade(file_path, new_code)
        if not gate["approved"]:
            return {"status": "blocked_by_safety", "details": gate}

        # 2. Independent Verification (Critic Agent)
        critic = self.engines.verify_independently(new_code, goal)
        critic_text = critic.get("response", "")
        if "VERDICT: REJECT" in critic_text.upper():
            return {
                "status": "rejected_by_critic",
                "critic_report": critic_text,
            }

        # 3. Create GitHub Pull Request (ક્યારેય સીધું main પર push નહીં)
        pr_body = (
            f"### Goal\n{goal}\n\n"
            f"### Independent Critic Report\n{critic_text[:1500]}"
        )
        pr_result = self.safety.create_upgrade_pr(
            file_path=file_path,
            new_code=new_code,
            pr_title=goal[:70],
            pr_body=pr_body,
        )
        return {
            "status": pr_result.get("status"),
            "pr_details": pr_result,
            "critic_summary": critic_text[:500],
        }

    def heal_error(self, error_log: str, file_path: str = "main.py") -> Dict[str, Any]:
        """Self-Healing: એરર લોગ વાંચીને સુરક્ષિત ફિક્સ સૂચવે છે."""
        code = ""
        if os.path.exists(file_path):
            with open(file_path, "r", encoding="utf-8") as f:
                code = f.read()
        return self.engines.self_heal(error_log, code)

    def research(self, topic: str) -> Dict[str, Any]:
        """AI Research Engine ચલાવે છે."""
        return self.engines.research_topic(topic)

    def get_health_status(self) -> Dict[str, Any]:
        """AURA ની લાઈવ હેલ્થ અને ઓડિટ લોગ બતાવે છે."""
        return {
            "aura_status": "online",
            "rules_loaded": len(self.app_rules) > 0,
            "recent_model_calls": self.router.usage_log[-10:],
            "recent_safety_logs": self.safety.audit_log[-10:],
        }
