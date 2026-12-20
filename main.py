import os
import time
import json
import base64
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google import genai
from google.genai import types

app = FastAPI(title="All-Rounder AI Backend Server", version="5.0")
from aura.routes import router as aura_router
app.include_router(aura_router)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")

client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None

FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
]

OPENROUTER_MODELS = {
    "DeepSeek": "deepseek/deepseek-chat:free",
    "Llama 3.3": "meta-llama/llama-3.3-70b-instruct:free",
    "Qwen 2.5": "qwen/qwen-2.5-72b-instruct:free",
}

class ChatRequest(BaseModel):
    message: str
    memory_context: str = ""
    use_search: bool = False
    personality: str = "સામાન્ય મિત્ર"

class AgentRequest(BaseModel):
    command: str
    memory_context: str = ""

class ToolRequest(BaseModel):
    prompt: str
    memory_context: str = ""

class CouncilRequest(BaseModel):
    question: str
    memory_context: str = ""

class WebRequest(BaseModel):
    url: str
    instruction: str = "ગુજરાતીમાં મુદ્દાસર સારાંશ આપો"

class FileRequest(BaseModel):
    file_base64: str
    mime_type: str
    prompt: str = "આ ફાઈલ/ફોટો સમજાવો"
    memory_context: str = ""

def smart_gemini(contents, use_search: bool = False) -> str:
    if not client:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY સેટ નથી.")
    last_error = ""
    for m in FALLBACK_MODELS:
        for attempt in range(2):
            try:
                if use_search:
                    cfg = types.GenerateContentConfig(tools=[{"google_search": {}}])
                    resp = client.models.generate_content(model=m, contents=contents, config=cfg)
                else:
                    resp = client.models.generate_content(model=m, contents=contents)
                if resp.text:
                    return resp.text
            except Exception as e:
                last_error = str(e)
                if "503" in last_error or "429" in last_error or "UNAVAILABLE" in last_error:
                    time.sleep(2 * (attempt + 1))
                else:
                    break
    raise HTTPException(status_code=503, detail=f"બધા Gemini મોડેલ બિઝી છે: {last_error[:150]}")

def call_openrouter(model_id: str, prompt: str) -> str:
    if not OPENROUTER_API_KEY:
        return "⚠️ OpenRouter Key સેટ નથી."
    try:
        payload = json.dumps({
            "model": model_id,
            "messages": [{"role": "user", "content": prompt}],
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"]
    except Exception as e:
        return f"⚠️ જવાબ મળ્યો નથી ({str(e)[:60]})"

def call_github_gpt(prompt: str) -> str:
    if not GITHUB_TOKEN:
        return "⚠️ GITHUB_TOKEN સેટ નથી."
    try:
        payload = json.dumps({
            "model": "gpt-4o-mini",
            "messages": [{"role": "user", "content": prompt}],
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://models.inference.ai.azure.com/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {GITHUB_TOKEN}",
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"]
    except Exception as e:
        return f"⚠️ GitHub GPT એરર ({str(e)[:60]})"

@app.get("/")
def home():
    return {
        "status": "All-Rounder AI Server v5.0 (Mini-Tool Studio Ready) is Live!",
        "gemini_ready": bool(GEMINI_API_KEY),
        "openrouter_ready": bool(OPENROUTER_API_KEY),
        "github_gpt_ready": bool(GITHUB_TOKEN),
    }

@app.post("/build-tool")
def build_mini_tool(req: ToolRequest):
    builder_prompt = f"""તમે એક Expert Mobile Web-App & Widget Developer છો.
યુઝરની માંગ: "{req.prompt}"
યુઝરની મેમરી: {req.memory_context}

તમારે એક સંપૂર્ણ, મોબાઈલ-ફ્રેન્ડલી, સુંદર અને તરત કામ કરતી Single-File HTML/CSS/JS મિની-એપ (Widget) બનાવવાની છે.
નિયમો:
1. પહેલી જ લાઈનમાં માત્ર ટૂલનું ટૂંકું નામ આ ફોર્મેટમાં લખો: TITLE: <નામ>
2. બીજી લાઈનથી સીધો <!DOCTYPE html> થી </html> સુધીનો સંપૂર્ણ કોડ લખો (કોઈ ```html માર્કડાઉન કે વધારાનું લખાણ નહીં).
3. બધું CSS અને JS આ જ ફાઈલમાં અંદર (inline) રાખો — કોઈ બહારની CDN લિંક ન વાપરવી જેથી ઓફલાઈન પણ ચાલે.
4. ડેટા સેવ કરવા માટે localStorage નો ઉપયોગ કરો.
5. બટનો મોટા, ક્લીન અને મોબાઈલ ટચ માટે સરળ રાખો, અને લખાણ ગુજરાતી/સરળ અંગ્રેજીમાં રાખો.
"""
    raw = smart_gemini(builder_prompt, use_search=False).strip()
    title = "Custom Mini-Tool"
    html_code = raw

    lines = raw.splitlines()
    if lines and lines[0].upper().startswith("TITLE:"):
        title = lines[0].split(":", 1)[1].strip() or title
        html_code = "\n".join(lines[1:]).strip()

    if html_code.startswith("```"):
        html_code = html_code.split("\n", 1)[-1].rsplit("```", 1)[0].strip()

    return {"title": title, "html": html_code}

@app.post("/agent")
def autonomous_agent(req: AgentRequest):
    planner_prompt = f"""તમે All-Rounder AI ના Autonomous Phone Agent છો.
યુઝરની મેમરી: {req.memory_context}
યુઝરનો આદેશ: "{req.command}"

તમારે નક્કી કરવાનું છે કે યુઝર ફોનમાં કયું કામ કરાવવા માંગે છે અને ફક્ત નીચેના JSON ફોર્મેટમાં જ જવાબ આપવાનો છે (કોઈ વધારાનું લખાણ નહીં):
{{
  "action": "open_youtube | set_alarm | open_whatsapp | open_url | dial_number | open_app | web_search | chat",
  "target": "જરૂરી ડેટા",
  "extra": "વધારાની માહિતી",
  "reply": "ગુજરાતીમાં યુઝરને આપવાનો ટૂંકો જવાબ"
}}

નિયમો:
1. YouTube જોવા/શોધવા -> action="open_youtube", target="સર્ચ ટોપિક".
2. એલાર્મ મૂકવા -> action="set_alarm", target="HH:MM" (24-hour), extra="એલાર્મનું નામ".
3. WhatsApp મેસેજ -> action="open_whatsapp", target="મેસેજનું લખાણ".
4. વેબસાઈટ ખોલવા -> action="open_url", target="https://...".
5. નંબર ડાયલ/કૉલ -> action="dial_number", target="ફોન નંબર".
6. Camera, Settings, Maps કે Calculator -> action="open_app", target="camera|settings|maps|calculator", extra="maps લોકેશન".
7. તાજા સમાચાર, હવામાન, ભાવ -> action="web_search".
8. સામાન્ય સવાલ -> action="chat", reply="ગુજરાતીમાં સંપૂર્ણ જવાબ".
"""
    raw = smart_gemini(planner_prompt, use_search=False).strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()

    try:
        plan = json.loads(raw)
    except Exception:
        plan = {"action": "chat", "target": "", "extra": "", "reply": raw}

    if plan.get("action") == "web_search":
        plan["reply"] = smart_gemini(
            f"મેમરી: {req.memory_context}\nસવાલ: {req.command}\nતાજી માહિતી શોધીને ગુજરાતીમાં સચોટ જવાબ આપો.",
            use_search=True,
        )
    return plan

@app.post("/chat")
def personal_chat(req: ChatRequest):
    full_prompt = (
        f"અંદાજ: {req.personality}.\n"
        f"યુઝરની જૂની મેમરી: {req.memory_context}\n\n"
        f"યુઝરનો સવાલ: {req.message}\n"
        f"જવાબ ગુજરાતીમાં સ્પષ્ટ અને સચોટ આપો."
    )
    reply = smart_gemini(full_prompt, use_search=req.use_search)
    return {"reply": reply, "search_used": req.use_search}

@app.post("/analyze-file")
def analyze_file(req: FileRequest):
    try:
        file_bytes = base64.b64decode(req.file_base64)
        file_part = types.Part.from_bytes(data=file_bytes, mime_type=req.mime_type)
        full_prompt = (
            f"યુઝરની મેમરી: {req.memory_context}\n"
            f"આ અપલોડ કરેલ ફોટો/PDF ને ધ્યાનથી તપાસીને ગુજરાતીમાં જવાબ આપો.\n"
            f"યુઝરનો સવાલ: {req.prompt}"
        )
        reply = smart_gemini([file_part, full_prompt], use_search=False)
        return {"reply": reply}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"ફાઈલ વાંચવામાં ભૂલ: {str(e)[:120]}")

@app.post("/council")
def ai_council(req: CouncilRequest):
    prompt = f"મેમરી: {req.memory_context}\nસવાલ: {req.question}\nટૂંકો અને સચોટ જવાબ આપો."
    results = {}

    def run_model(name, model_id):
        if name == "Gemini":
            return name, smart_gemini(prompt, use_search=False)
        if name == "GPT-4o (GitHub)":
            return name, call_github_gpt(prompt)
        return name, call_openrouter(model_id, prompt)

    tasks = [("Gemini", "gemini"), ("GPT-4o (GitHub)", "gpt")] + list(OPENROUTER_MODELS.items())
    with ThreadPoolExecutor(max_workers=5) as executor:
        for name, ans in executor.map(lambda t: run_model(t[0], t[1]), tasks):
            results[name] = ans

    judge_prompt = (
        f"સવાલ: {req.question}\n\n"
        f"5 AI મોડેલ્સના જવાબો:\n{json.dumps(results, ensure_ascii=False)}\n\n"
        f"તમે Master Judge છો. બધા જવાબો તપાસીને ગુજરાતીમાં એક શ્રેષ્ઠ ફાઈનલ નિર્ણય આપો."
    )
    verdict = smart_gemini(judge_prompt, use_search=False)
    return {"opinions": results, "master_verdict": verdict}

@app.post("/read-web")
def read_website(req: WebRequest):
    clean_url = req.url.strip()
    if not clean_url.startswith(("http://", "https://")):
        clean_url = "https://" + clean_url
    try:
        r = urllib.request.Request(
            f"https://r.jina.ai/{clean_url}",
            headers={"User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(r, timeout=20) as resp:
            text = resp.read().decode("utf-8", errors="ignore")[:10000]
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"વેબસાઈટ વાંચવામાં ભૂલ: {e}")

    summary = smart_gemini(
        f"વેબસાઈટ ({clean_url}) નો ડેટા:\n{text}\n\nકામ: {req.instruction}"
    )
    return {"url": clean_url, "summary": summary}
from aura.dev_agent import run_dev_command

class DevCommandRequest(BaseModel):
    command: str
    repo: str = "AllRounder-AI-Android"
    file_path: str = ""

@app.post("/aura/dev-agent")
def aura_dev_agent(req: DevCommandRequest):
    return run_dev_command(req.command, req.repo, req.file_path)

@app.get("/aura/dynamic-modes")
def get_dynamic_modes():
    return {
        "modes": [
            {"name": "⚡ Quick AI Coder", "id": "quick_coder"},
            {"name": "🧠 Deep Thinker", "id": "deep_thinker"},
            {"name": "🌟 Gemini Pro", "id": "gemini_pro"}
        ]
    }

class DynamicRunRequest(BaseModel):
    mode: str
    message: str

@app.post("/aura/dynamic-run")
def dynamic_run(req: DynamicRunRequest):
    system_instruction = ""
    if req.mode == "quick_coder":
        system_instruction = "You are a fast, concise AI Coder. Provide direct, working code snippets and brief explanations."
    elif req.mode == "deep_thinker":
        system_instruction = "You are a deep thinking, analytical AI. Provide thorough, well-reasoned, and detailed responses."
    else:
        system_instruction = "You are a helpful assistant."
    
    contents = [types.Content(role="user", parts=[types.Part.from_text(text=f"System Instruction: {system_instruction}\n\nUser Message: {req.message}")])]
    
    if req.mode == "gemini_pro":
        if not client:
            raise HTTPException(status_code=500, detail="GEMINI_API_KEY સેટ નથી.")
        try:
            resp = client.models.generate_content(model="gemini-2.5-pro", contents=contents)
            if resp.text:
                return {"reply": resp.text}
        except Exception:
            pass
        response_text = smart_gemini(contents, use_search=False)
    else:
        response_text = smart_gemini(contents, use_search=False)
        
    return {"reply": response_text}
