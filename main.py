import os
import ast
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

app = FastAPI(title="All-Rounder AI Backend Server", version="2.0")

# Android App અને વેબ પરથી કનેક્ટ થવા માટે CORS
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
GITHUB_REPO = os.environ.get("GITHUB_REPO", "alpeshbaria1434-svg/AllRounder-AI-Servers")
GITHUB_FILE = "main.py"

client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
]


OPENROUTER_MODELS = {
    "DeepSeek": "deepseek/deepseek-r1-0528:free",
    "Llama 3.3": "meta-llama/llama-3.3-70b-instruct:free",
    "Qwen": "qwen/qwen3-235b-a22b:free",
    "Mistral": "mistralai/mistral-small-3.1-24b-instruct:free",
}

# --- Request Models ---
class ChatRequest(BaseModel):
    message: str
    memory_context: str = ""
    use_search: bool = False
    personality: str = "સામાન્ય મિત્ર"

class CouncilRequest(BaseModel):
    question: str
    memory_context: str = ""

class WebRequest(BaseModel):
    url: str
    instruction: str = "ગુજરાતીમાં મુદ્દાસર સારાંશ આપો"

# --- Helper Functions ---
def smart_gemini(prompt: str, use_search: bool = False) -> str:
    if not client:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY સેટ નથી.")
    last_error = ""
    for m in FALLBACK_MODELS:
        for attempt in range(2):
            try:
                if use_search:
                    cfg = types.GenerateContentConfig(tools=[{"google_search": {}}])
                    resp = client.models.generate_content(model=m, contents=prompt, config=cfg)
                else:
                    resp = client.models.generate_content(model=m, contents=prompt)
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
        return ""
    for mid in [model_id, "openrouter/free"]:
        try:
            url = "https://openrouter.ai/api/v1/chat/completions"
            payload = json.dumps({
                "model": mid,
                "messages": [{"role": "user", "content": prompt}],
            }).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=payload,
                headers={
                    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://allrounder-ai-servers.onrender.com",
                    "X-Title": "All-Rounder AI",
                },
            )
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["choices"][0]["message"]["content"]
        except Exception:
            continue
    return ""

def run_self_upgrade(instruction: str) -> str:
    if not GITHUB_TOKEN:
        return "⚠️ Render માં GITHUB_TOKEN સેટ નથી, એટલે Self-Upgrade નહીં થઈ શકે."
    try:
        api_url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE}"
        headers = {
            "Authorization": f"Bearer {GITHUB_TOKEN}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "All-Rounder-AI-Upgrader",
        }
        # 1. GitHub પરથી અત્યારનો કોડ લાવો
        req = urllib.request.Request(api_url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            file_data = json.loads(resp.read().decode("utf-8"))
        sha = file_data["sha"]
        current_code = base64.b64decode(file_data["content"]).decode("utf-8")

        # 2. Gemini પાસે કોડ અપગ્રેડ કરાવો
        upgrade_prompt = (
            f"નીચે મારા FastAPI સર્વર (`main.py`) નો અત્યારનો કોડ છે:\n\n"
            f"```python\n{current_code}\n```\n\n"
            f"યુઝરનો અપગ્રેડ ઓર્ડર: {instruction}\n\n"
            f"નિયમો:\n"
            f"1. ફક્ત પૂરો અને સાચો Python કોડ જ આપો (કોઈ સમજૂતી કે markdown ``` વગર).\n"
            f"2. અત્યારના બધા endpoints (`/`, `/chat`, `/council`, `/read-web`) અને `run_self_upgrade` ફંક્શન સલામત રાખો.\n"
            f"3. કોઈ નવી એક્સટર્નલ લાઇબ્રેરી ઇમ્પોર્ટ કરશો નહીં."
        )
        new_code = smart_gemini(upgrade_prompt, use_search=False).strip()
        if new_code.startswith("```"):
            lines = new_code.splitlines()
            new_code = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:]).strip()

        # 3. Syntax Check (કોડ તૂટે નહીં તેની ખાતરી)
        ast.parse(new_code)

        # 4. GitHub પર નવો કોડ અપલોડ કરો
        update_payload = json.dumps({
            "message": f"Self-Upgrade: {instruction[:50]}",
            "content": base64.b64encode(new_code.encode("utf-8")).decode("utf-8"),
            "sha": sha,
        }).encode("utf-8")
        put_req = urllib.request.Request(api_url, data=update_payload, headers=headers, method="PUT")
        with urllib.request.urlopen(put_req, timeout=20) as resp:
            if resp.status in (200, 201):
                return "✅ Self-Upgrade સફળ! નવો કોડ GitHub પર અપડેટ થઈ ગયો છે. 1-2 મિનિટમાં Render પર લાઈવ થઈ જશે."
            return f"⚠️ અપડેટમાં સમસ્યા આવી (Status: {resp.status})"
    except SyntaxError as se:
        return f"❌ નવા કોડમાં Syntax Error હતી, એટલે સર્વર બચાવવા અપડેટ કેન્સલ કર્યું: {se}"
    except Exception as e:
        return f"❌ Self-Upgrade ફેલ થયું: {str(e)[:150]}"

# --- API Endpoints ---
@app.get("/")
def home():
    return {
        "status": "All-Rounder AI Server is Live!",
        "version": "2.0",
        "gemini_ready": bool(GEMINI_API_KEY),
        "openrouter_ready": bool(OPENROUTER_API_KEY),
        "self_upgrade_ready": bool(GITHUB_TOKEN),
    }

@app.post("/chat")
def personal_chat(req: ChatRequest):
    msg = req.message.strip()
    # Self-Upgrade ટ્રિગર (Personal Chat માંથી જ સીધું અપગ્રેડ)
    if msg.lower().startswith("/upgrade ") or msg.startswith("અપગ્રેડ "):
        instruction = msg.split(" ", 1)[1].strip()
        status_msg = run_self_upgrade(instruction)
        return {"reply": status_msg, "search_used": False}

    full_prompt = (
        f"અંદાજ: {req.personality}.\n"
        f"યુઝરની જૂની મેમરી: {req.memory_context}\n\n"
        f"યુઝરનો સવાલ: {req.message}\n"
        f"જે ભાષામાં સવાલ પૂછ્યો હોય તે જ ભાષામાં સીધો, સ્પષ્ટ અને સચોટ જવાબ આપો."
    )
    reply = smart_gemini(full_prompt, use_search=req.use_search)
    return {"reply": reply, "search_used": req.use_search}

@app.post("/council")
def ai_council(req: CouncilRequest):
    prompt = f"મેમરી: {req.memory_context}\nસવાલ: {req.question}\nટૂંકો અને સચોટ જવાબ આપો."
    results = {}

    def run_model(name, model_id):
        if name == "Gemini":
            return name, smart_gemini(prompt, use_search=False)
        return name, call_openrouter(model_id, prompt)

    tasks = [("Gemini", "gemini")] + list(OPENROUTER_MODELS.items())
    with ThreadPoolExecutor(max_workers=5) as executor:
        for name, ans in executor.map(lambda t: run_model(t[0], t[1]), tasks):
            if ans:
                results[name] = ans

    judge_prompt = (
        f"યુઝરનો સવાલ: {req.question}\n\n"
        f"સંદર્ભ જવાબો:\n{json.dumps(results, ensure_ascii=False)}\n\n"
        f"સૂચના:\n"
        f"1. ઉપરની માહિતીમાંથી સૌથી સાચો અને સચોટ જવાબ તૈયાર કરીને સીધો યુઝરને આપો.\n"
        f"2. જવાબમાં 'Master Judge', 'ફાઈનલ નિર્ણય', કોઈ AI મોડેલના નામ કે કોઈ એરરનો ઉલ્લેખ બિલકુલ કરવો નહીં.\n"
        f"3. યુઝરે જે ભાષામાં સવાલ પૂછ્યો હોય (ગુજરાતી/હિન્દી/અંગ્રેજી) તે જ ભાષામાં સીધો જવાબ આપો."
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
            f"[https://r.jina.ai/](https://r.jina.ai/){clean_url}",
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
