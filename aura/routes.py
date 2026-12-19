from fastapi import APIRouter
from pydantic import BaseModel
from aura.master_brain import AuraMasterBrain
from aura.agents.council import EightAgentCouncil

router = APIRouter(prefix="/aura", tags=["AURA Brain"])
aura_brain = AuraMasterBrain()
council_team = EightAgentCouncil(aura_brain.router, aura_brain.app_rules)


class PlanRequest(BaseModel):
    command: str
    file_path: str = "main.py"


class UpgradePRRequest(BaseModel):
    file_path: str
    new_code: str
    goal: str


class HealRequest(BaseModel):
    error_log: str
    file_path: str = "main.py"


class ResearchRequest(BaseModel):
    topic: str


class CouncilTaskRequest(BaseModel):
    task: str


@router.get("/health")
def aura_health():
    """AURA ની લાઈવ સ્થિતિ, નિયમો, Supabase અને સેફ્ટી લોગ્સ તપાસો."""
    return aura_brain.get_health_status()


@router.post("/plan")
def aura_plan(req: PlanRequest):
    """AST Analysis + Multi-Possibility Simulation પ્લાન બનાવે છે."""
    return aura_brain.run_plan_and_simulate(req.command, req.file_path)


@router.post("/upgrade-pr")
def aura_upgrade_pr(req: UpgradePRRequest):
    """Safety Gate + Independent Critic પાસ કરીને GitHub Pull Request બનાવે છે."""
    return aura_brain.propose_safe_upgrade(req.file_path, req.new_code, req.goal)


@router.post("/heal")
def aura_heal(req: HealRequest):
    """Self-Healing Engine: Error નું મૂળ કારણ અને સુરક્ષિત ફિક્સ આપે છે."""
    return aura_brain.heal_error(req.error_log, req.file_path)


@router.post("/research")
def aura_research(req: ResearchRequest):
    """AI Research & Discovery Engine ચલાવે છે."""
    return aura_brain.research(req.topic)


@router.get("/memory")
def aura_memory_logs(limit: int = 10):
    """Supabase માંથી AURA ની તાજેતરની મેમરી બતાવે છે."""
    return {"logs": aura_brain.memory.get_recent(limit)}


@router.post("/council")
def aura_eight_agent_council(req: CouncilTaskRequest):
    """8-Agent Expert Council ચલાવે છે અને નિર્ણય Supabase માં સેવ કરે છે."""
    result = council_team.deliberate(req.task)
    aura_brain.memory.save("council", req.task, result.get("final_verdict", ""), result.get("judge_model", ""))
    return result
