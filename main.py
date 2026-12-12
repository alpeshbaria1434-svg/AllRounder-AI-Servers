import os
import time
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google import genai
from google.genai import types

app = FastAPI(title="All-Rounder AI Backend Server", version="1.0")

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
        return "⚠️ OpenRouter API Key સેટ નથી."
    try:
        url = "https://openrouter.ai/api/v1/chat/completions"
        payload = json.dumps({
            "model": model_id,
            "messages": [{"role": "user", "content": prompt}],
        }).encode("utf-8")
        req = urllib.request.Request(
            url,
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

# --- API Endpoints ---
@app.get("/")
def home():
    return {
        "status": "All-Rounder AI Server is Live!",
        "version": "1.0",
        "gemini_ready": bool(GEMINI_API_KEY),
        "openrouter_ready": bool(OPENROUTER_API_KEY),
    }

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
