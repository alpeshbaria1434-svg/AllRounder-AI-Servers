import os
from typing import Dict, Any
from aura.model_router import SmartModelRouter
from aura.safety.controller import SafetyUpgradeController
from aura.engines.core_engines import CoreEngines
from aura.memory.supabase_memory import AuraMemory


class AuraMasterBrain:
    """
    AURA Master Orchestrator:
    બધા એન્જિન્સ (Router, Core Engines, Safety Controller, Supabase Memory) ને
    એક સાથે જોડીને સુરક્ષિત રીતે કામ ચલાવે છે.
    """

    def __init__(self):
        self.app_rules = self._load_rules()
        self.router = SmartModelRouter()
        self.safety = SafetyUpgradeController()
        self.engines = CoreEngines(self.router, self.app_rules)
        self.memory = AuraMemory()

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
        if simulation.get("status") == "ok":
            self.memory.save("plan", command, simulation.get("response", ""), simulation.get("model", ""))

        return {
            "status": "ok",
            "file_analyzed": file_path,
            "context": context,
            "simulation": simulation,
        }

    def propose_safe_upgrade(self, file_path: str, new_code: str, goal: str) -> Dict[str, Any]:
        """Step 4-6: Independent Critic + Safety Gate પાસ કરીને GitHub Pull Request (PR) બનાવે છે."""
        gate = self.safety.verify_before_upgrade(file_path, new_code)
        if not gate["approved"]:
            return {"status": "blocked_by_safety", "details": gate}

        critic = self.engines.verify_independently(new_code, goal)
        critic_text = critic.get("response", "")
        if "VERDICT: REJECT" in critic_text.upper():
            return {
                "status": "rejected_by_critic",
                "critic_report": critic_text,
            }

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
        self.memory.save("pr", goal, str(pr_result), critic.get("model", ""))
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
        result = self.engines.self_heal(error_log, code)
        if result.get("status") == "ok":
            self.memory.save("heal", error_log[:100], result.get("response", ""), result.get("model", ""))
        return result

    def research(self, topic: str) -> Dict[str, Any]:
        """AI Research Engine ચલાવે છે."""
        result = self.engines.research_topic(topic)
        if result.get("status") == "ok":
            self.memory.save("research", topic, result.get("response", ""), result.get("model", ""))
        return result

    def get_health_status(self) -> Dict[str, Any]:
        """AURA ની લાઈવ હેલ્થ, મેમરી સ્ટેટસ અને ઓડિટ લોગ બતાવે છે."""
        return {
            "aura_status": "online",
            "rules_loaded": len(self.app_rules) > 0,
            "supabase_configured": bool(self.memory.url and self.memory.key),
            "recent_model_calls": self.router.usage_log[-10:],
            "recent_safety_logs": self.safety.audit_log[-10:],
        }
