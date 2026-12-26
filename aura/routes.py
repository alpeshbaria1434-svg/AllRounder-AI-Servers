from fastapi import APIRouter
from pydantic import BaseModel
from aura.master_brain import AuraMasterBrain
from aura.agents.council import EightAgentCouncil

router = APIRouter(prefix="/aura", tags=["AURA Brain"])
aura_brain = AuraMasterBrain()
council_team = EightAgentCouncil(aura_brain.router, aura_brain.app_rules)

# ભવિષ્યમાં APK અપડેટ કર્યા વગર નવા મોડ્સ અહીંથી સીધા એપમાં ઉમેરી શકશો
DYNAMIC_MODES = [
    {
        "id": "study_tutor",
        "name": "📚 Gujarati Study Tutor",
        "system_prompt": "You are a helpful Gujarati tutor for ITI Wireman, Police Constable, and GSRTC exams. Explain clearly in simple Gujarati with examples."
    },
    {
        "id": "code_reviewer",
        "name": "⚡ Fast Code Fixer",
        "system_prompt": "You are an expert Python & Android Kotlin developer. Find bugs quickly and give clean, working fixed code."
    }
]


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


class DynamicRunRequest(BaseModel):
    mode: str
    message: str


class MemorySaveRequest(BaseModel):
    category: str = "note"
    title: str
    content: str


@router.get("/health")
def aura_health():
    """AURA ની લાઈવ સ્થિતિ, નિયમો, Supabase અને સેફ્ટી લોગ્સ તપાસો."""
    try:
        return aura_brain.get_health_status()
    except Exception as e:
        return {"status": "error", "message": str(e)}


@router.get("/dynamic-modes")
def get_dynamic_modes():
    """Android એપ માટે ડાયનામિક મોડ્સનું લિસ્ટ મોકલે છે."""
    return {
        "status": "ok",
        "modes": [{"id": m["id"], "name": m["name"]} for m in DYNAMIC_MODES]
    }


@router.post("/dynamic-run")
def run_dynamic_mode(req: DynamicRunRequest):
    """પસંદ કરેલા ડાયનામિક મોડને SmartModelRouter દ્વારા ચલાવે છે."""
    try:
        selected = next((m for m in DYNAMIC_MODES if m["id"] == req.mode), None)
        sys_prompt = selected["system_prompt"] if selected else "You are AURA, a smart AI assistant. Reply in Gujarati."
        res = aura_brain.router.generate(req.message, system_prompt=sys_prompt, tier="fast")
        if res.get("status") == "ok":
            return {"status": "ok", "reply": res.get("response", ""), "model": res.get("model", "")}
        return {"status": "error", "reply": f"⚠️ એરર: {res.get('message', 'Model failed')}"}
    except Exception as e:
        return {"status": "error", "reply": f"⚠️ ડાયનામિક રન એરર: {str(e)}"}


@router.post("/plan")
def aura_plan(req: PlanRequest):
    """AST Analysis + Multi-Possibility Simulation પ્લાન બનાવે છે."""
    try:
        return aura_brain.run_plan_and_simulate(req.command, req.file_path)
    except Exception as e:
        return {"status": "error", "response": f"⚠️ Plan એરર: {str(e)}"}


@router.post("/upgrade-pr")
def aura_upgrade_pr(req: UpgradePRRequest):
    """Safety Gate + Independent Critic પાસ કરીને GitHub Pull Request બનાવે છે."""
    try:
        return aura_brain.propose_safe_upgrade(req.file_path, req.new_code, req.goal)
    except Exception as e:
        return {"status": "error", "message": str(e)}


@router.post("/heal")
def aura_heal(req: HealRequest):
    """Self-Healing Engine: Error નું મૂળ કારણ અને સુરક્ષિત ફિક્સ આપે છે."""
    try:
        return aura_brain.heal_error(req.error_log, req.file_path)
    except Exception as e:
        return {"status": "error", "response": f"⚠️ Heal એરર: {str(e)}"}


@router.post("/research")
def aura_research(req: ResearchRequest):
    """AI Research & Discovery Engine ચલાવે છે."""
    try:
        return aura_brain.research(req.topic)
    except Exception as e:
        return {"status": "error", "response": f"⚠️ Research એરર: {str(e)}"}


@router.get("/memory")
def aura_memory_logs(limit: int = 10):
    """Supabase માંથી AURA ની તાજેતરની મેમરી બતાવે છે."""
    try:
        return {"logs": aura_brain.memory.get_recent(limit)}
    except Exception as e:
        return {"logs": [], "error": str(e)}


@router.post("/memory/save")
def aura_save_memory(req: MemorySaveRequest):
    """નવી માહિતી સીધી Supabase Cloud Memory માં સેવ કરે છે."""
    try:
        aura_brain.memory.save(req.category, req.title, req.content, "manual")
        return {"status": "ok", "message": "મેમરી Supabase માં સેવ થઈ ગઈ."}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@router.post("/council")
def aura_eight_agent_council(req: CouncilTaskRequest):
    """8-Agent Expert Council ચલાવે છે અને નિર્ણય Supabase માં સેવ કરે છે."""
    try:
        result = council_team.deliberate(req.task)
        aura_brain.memory.save("council", req.task, result.get("final_verdict", ""), result.get("judge_model", ""))
        return result
    except Exception as e:
        return {"status": "error", "final_verdict": f"⚠️ Council એરર: {str(e)}"}


@router.get("/usage")
def aura_usage_stats():
    """કયા AI મોડલનો કેટલો ઉપયોગ થયો અને સ્પીડ કેટલી રહી તેનો રિપોર્ટ."""
    return {
        "status": "ok",
        "total_calls": len(aura_brain.router.usage_log),
        "recent_logs": aura_brain.router.usage_log[-15:]
    }
