from fastapi import APIRouter
from pydantic import BaseModel
from aura.master_brain import AuraMasterBrain

router = APIRouter(prefix="/aura", tags=["AURA Brain"])
aura_brain = AuraMasterBrain()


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


@router.get("/health")
def aura_health():
    """AURA ની લાઈવ સ્થિતિ, નિયમો અને સેફ્ટી લોગ્સ તપાસો."""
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
