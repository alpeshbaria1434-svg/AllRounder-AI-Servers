import os
import json
import time
import threading
import requests
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from aura.dev_agent import get_file, write_file

app = FastAPI(title="All-Rounder AI Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# aura/routes.py ના બધા મોડ્સને સુરક્ષિત રીતે કનેક્ટ કરવા
try:
    from aura.routes import router as aura_router
    app.include_router(aura_router)
except Exception as e:
    print(f"Warning: aura.routes load error: {e}")

CENTRAL_MIND_PATH = "central_mind.json"
CENTRAL_MIND_REPO = "AllRounder-AI-Servers"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# Cache for active models & memory (prevents 404 & timeout)
_CACHED_MODELS = []
_MODELS_LAST_FETCH = 0
_MEMORY_CACHE = None


@app.get("/")
async def root():
    return {"status": "online", "app": "All-Rounder AI Server", "active_models": get_active_gemini_models()[:3]}


@app.get("/health")
async def health_check():
    return {"status": "ok"}


def get_active_gemini_models():
    """Auto-discovers currently working Gemini models from Google API so 404 never happens."""
    global _CACHED_MODELS, _MODELS_LAST_FETCH
    now = time.time()
    if _CACHED_MODELS and (now - _MODELS_LAST_FETCH) < 3600:
        return _CACHED_MODELS

    discovered = []
    if GEMINI_API_KEY:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}"
            resp = requests.get(url, timeout=10)
            if resp.status_code == 200:
                models_data = resp.json().get("models", [])
                flash_models = []
                other_models = []
                for m in models_data:
                    methods = m.get("supportedGenerationMethods", [])
                    name = m.get("name", "").replace("models/", "")
                    if "generateContent" in methods and "gemini" in name.lower():
                        # Skip experimental/deprecated/vision-only if possible
                        if "flash" in name.lower():
                            flash_models.append(name)
                        else:
                            other_models.append(name)
                # Prefer newest flash models first (reverse sorted puts higher versions first)
                flash_models.sort(reverse=True)
                other_models.sort(reverse=True)
                discovered = flash_models + other_models
        except Exception as e:
            print(f"Model discovery error: {e}")

    if not discovered:
        discovered = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash"]

    _CACHED_MODELS = discovered
    _MODELS_LAST_FETCH = now
    return _CACHED_MODELS


def call_gemini(prompt: str, system_instruction: str = ""):
    if not GEMINI_API_KEY:
        return f"Gemini API key not configured. Received: {prompt}"

    models_to_try = get_active_gemini_models()[:5]
    last_error = None

    for model_name in models_to_try:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
            headers = {"Content-Type": "application/json"}

            contents = []
            if system_instruction:
                contents.append({
                    "role": "user",
                    "parts": [{"text": f"System Instruction: {system_instruction}"}]
                })

            contents.append({
                "role": "user",
                "parts": [{"text": prompt}]
            })

            payload = {"contents": contents}
            response = requests.post(url, headers=headers, json=payload, timeout=15)

            if response.status_code == 200:
                res_data = response.json()
                candidates = res_data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts and "text" in parts[0]:
                        return parts[0]["text"]
            else:
                last_error = f"Model {model_name} -> Status {response.status_code}: {response.text[:180]}"
        except Exception as e:
            last_error = f"Model {model_name} -> {str(e)}"
            continue

    return f"Error calling Gemini AI: {str(last_error)}"


def load_central_mind():
    global _MEMORY_CACHE
    if _MEMORY_CACHE is not None:
        return _MEMORY_CACHE
    try:
        res = get_file(CENTRAL_MIND_REPO, CENTRAL_MIND_PATH)
        if res and res.get("exists") and res.get("content"):
            _MEMORY_CACHE = json.loads(res["content"])
            return _MEMORY_CACHE
    except Exception:
        pass
    _MEMORY_CACHE = {"memory": ""}
    return _MEMORY_CACHE


def save_central_mind_async(memory_data):
    """Saves memory to GitHub in background thread so user never gets timeout."""
    global _MEMORY_CACHE
    _MEMORY_CACHE = memory_data

    def _bg_save():
        try:
            content_str = json.dumps(memory_data, ensure_ascii=False, indent=2)
            write_file(CENTRAL_MIND_REPO, CENTRAL_MIND_PATH, content_str, "Update Central Mind memory")
        except Exception:
            pass

    threading.Thread(target=_bg_save, daemon=True).start()


@app.post("/dynamic-run")
async def dynamic_run(request: Request):
    data = await request.json()
    user_message = data.get("prompt") or data.get("message") or ""

    mind = load_central_mind()
    old_memory = mind.get("memory", "")

    system_instruction = f"Permanent Central Mind / Old Memory: {old_memory}"
    ai_text = call_gemini(user_message, system_instruction)

    if user_message:
        new_memory = f"{old_memory}\n- User: {user_message}\n- AI: {ai_text}".strip()
        save_central_mind_async({"memory": new_memory[-4000:]})

    return {
        "reply": ai_text,
        "response": ai_text,
        "answer": ai_text,
        "status": "success",
        "memory_loaded": old_memory
    }


@app.post("/chat")
async def chat_api(request: Request):
    data = await request.json()
    user_message = data.get("message") or ""
    chat_id = data.get("chatId") or "default"

    mind = load_central_mind()
    old_memory = mind.get("memory", "")

    system_instruction = f"Permanent Central Mind / Old Memory: {old_memory} | ChatId: {chat_id}"
    ai_text = call_gemini(user_message, system_instruction)

    if user_message:
        new_memory = f"{old_memory}\n- User ({chat_id}): {user_message}\n- AI: {ai_text}".strip()
        save_central_mind_async({"memory": new_memory[-4000:]})

    return {
        "reply": ai_text,
        "response": ai_text,
        "answer": ai_text,
        "status": "success",
        "memory_loaded": old_memory,
        "chatId": chat_id
    }


async def handle_mini_tool_builder(request: Request):
    data = await request.json()
    user_prompt = data.get("prompt") or data.get("message") or data.get("query") or ""

    system_instruction = (
        "You are an expert full-stack developer. Create a fully working, beautiful, single-file HTML/CSS/JS tool "
        "based on the user request. Output ONLY valid HTML code containing embedded CSS (<style>) and JavaScript (<script>). "
        "Do not include markdown code block syntax like ```html or ```, just return the raw HTML string."
    )

    html_code = call_gemini(user_prompt, system_instruction)

    if html_code.startswith("```html"):
        html_code = html_code[7:]
    elif html_code.startswith("```"):
        html_code = html_code[3:]
    if html_code.endswith("```"):
        html_code = html_code[:-3]
    html_code = html_code.strip()

    return {
        "status": "success",
        "html": html_code,
        "code": html_code,
        "reply": html_code,
        "response": html_code
    }


@app.post("/build-tool")
async def build_tool_route(request: Request):
    return await handle_mini_tool_builder(request)


@app.post("/mini-tool")
async def mini_tool_route(request: Request):
    return await handle_mini_tool_builder(request)


@app.post("/build-widget")
async def build_widget_route(request: Request):
    return await handle_mini_tool_builder(request)


@app.post("/create-tool")
async def create_tool_route(request: Request):
    return await handle_mini_tool_builder(request)


@app.post("/aura/mini-tool")
async def aura_mini_tool_route(request: Request):
    return await handle_mini_tool_builder(request)


@app.post("/generate-tool")
async def generate_tool_route(request: Request):
    return await handle_mini_tool_builder(request)


@app.post("/aura/dev-agent")
async def dev_agent_endpoint(payload: dict):
    from aura.dev_agent import run_dev_command
    return run_dev_command(
        command=payload.get("command", ""),
        repo=payload.get("repo", "AllRounder-AI-Android"),
        file_path=payload.get("file_path", "")
    )


@app.post("/aura/direct-push")
async def direct_push_endpoint(request: Request):
    try:
        data = await request.json()
        repo = data.get("repo", "AllRounder-AI-Android").strip()
        file_path = data.get("file_path", "").strip()
        content = data.get("content", "")
        commit_message = data.get("commit_message", f"AURA Direct Push: {file_path}").strip()

        if not file_path or not content:
            return {"status": "error", "message": "file_path અથવા content ખાલી છે."}

        result = write_file(repo, file_path, content, commit_message)
        return {
            "status": "success",
            "repo": repo,
            "file_path": file_path,
            "result": result
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}