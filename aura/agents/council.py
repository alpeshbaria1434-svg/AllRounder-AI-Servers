from typing import Dict, Any
from aura.model_router import SmartModelRouter


class EightAgentCouncil:
    """
    AURA 8-Agent Expert Council:
    1. Architect | 2. Developer | 3. Research | 4. Security
    5. Testing   | 6. Performance | 7. Critic | 8. Judge
    (Free tier પર ઝડપ જાળવવા માટે 3 સ્માર્ટ રાઉન્ડમાં ચાલે છે)
    """

    def __init__(self, router: SmartModelRouter, app_rules: str = ""):
        self.router = router
        self.app_rules = app_rules

    def deliberate(self, task: str) -> Dict[str, Any]:
        # Round 1: Architect + Research + Developer
        r1_prompt = (
            f"Task: {task}\n\n"
            "Act as 3 specialists and give concise bullet points for each:\n"
            "1) Architect Agent: Best modular structure.\n"
            "2) Research Agent: Best lightweight Python tools/approach.\n"
            "3) Developer Agent: Exact implementation plan."
        )
        round1 = self.router.generate(r1_prompt, system_prompt=self.app_rules, tier="complex")

        # Round 2: Security + Testing + Performance + Critic
        r2_prompt = (
            f"Task: {task}\n"
            f"Proposal from Round 1:\n{round1.get('response', '')}\n\n"
            "Act as 4 strict reviewers:\n"
            "4) Security Agent: Any API key/injection/crash risk?\n"
            "5) Testing Agent: What tests must pass?\n"
            "6) Performance Agent: Memory/speed impact on free Render server?\n"
            "7) Critic Agent: Find flaws or missing edge cases."
        )
        round2 = self.router.generate(r2_prompt, system_prompt="Be strict and practical.", tier="fast")

        # Round 3: Judge Agent (Final Decision)
        r3_prompt = (
            f"Task: {task}\n"
            f"Proposal:\n{round1.get('response', '')}\n\n"
            f"Reviews:\n{round2.get('response', '')}\n\n"
            "Act as 8) Judge Agent: Combine the best parts, resolve Critic's warnings, "
            "and deliver one clear, final, safe action plan."
        )
        judge = self.router.generate(r3_prompt, system_prompt="Give a decisive, structured final verdict.", tier="complex")

        return {
            "status": "ok",
            "round1_design": round1.get("response", ""),
            "round2_review": round2.get("response", ""),
            "final_verdict": judge.get("response", ""),
            "judge_model": judge.get("model", ""),
        }
