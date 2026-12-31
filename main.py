import os
import re
import json
import time
import base64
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

try:
    from aura.routes import router as aura_router
    app.include_router(aura_router)
except Exception as e:
    print(f"Warning: aura.routes load error: {e}")

CENTRAL_MIND_PATH = "central_mind.json"
CENTRAL_MIND_REPO = "AllRounder-AI-Servers"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

_CACHED_MODELS = []
_MODELS_LAST_FETCH = 0
_MEMORY_CACHE = None

SUPER_MIND_PROMPT = (
    "You are AURA (All-Rounder AI), an intelligent Jarvis-like AI assistant created by Alpesh. "
    "Rules:\n"
    "1. Understand Gujarati, Hindi, English, and mixed Gujlish/Hinglish even with spelling mistakes.\n"
    "2. Reply in the user's language (default to clear, natural Gujarati).\n"
    "3. Be warm, professional, and helpful—never give robotic replies.\n"
    "4. Do NOT use markdown symbols like **, *, or ###. Use clean plain text, numbers (1., 2.), or simple dashes (-)."
)


def clean_reply(text: str) -> str:
    if not text:
        return ""
    text = text.replace("**", "").replace("__", "")
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\*\s+", "• ", text, flags=re.MULTILINE)
    return text.strip()


@app.get("/")
async def root():
    return {"status": "online", "app": "All-Rounder AI Super-Mind", "models": get_active_gemini_models()[:3]}


@app.get("/health")
async def health_check():
    return {"status": "ok"}


def get_active_gemini_models():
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
                flash, other = [], []
                for m in resp.json().get("models", []):
                    name = m.get("name", "").replace("models/", "")
                    if "generateContent" in m.get("supportedGenerationMethods", []) and "gemini" in name.lower():
                        (flash if "flash" in name.lower() else other).append(name)
                flash.sort(reverse=True)
                other.sort(reverse=True)
                discovered = flash + other
        except Exception as e:
            print(f"Model discovery error: {e}")

    if not discovered:
        discovered = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash"]

    _CACHED_MODELS = discovered
    _MODELS_LAST_FETCH = now
    return _CACHED_MODELS


def call_gemini(prompt: str, system_instruction: str = "", raw_mode: bool = False, image_b64: str = None, mime_type: str = "image/jpeg"):
    if not GEMINI_API_KEY:
        return "⚠️ GEMINI_API_KEY સેટ નથી."

    full_sys = system_instruction if raw_mode else f"{SUPER_MIND_PROMPT}\n\n{system_instruction}".strip()
    parts = [{"text": prompt or "આ ફોટો ધ્યાનથી જોઈને ગુજરાતીમાં સમજાવો."}]
    if image_b64:
        clean_b64 = image_b64.split(",", 1)[-1].strip()
        parts.append({"inline_data": {"mime_type": mime_type or "image/jpeg", "data": clean_b64}})

    last_error = None
    for model_name in get_active_gemini_models()[:5]:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
            payload = {
                "system_instruction": {"parts": [{"text": full_sys}]},
                "contents": [{"role": "user", "parts": parts}]
            }
            resp = requests.post(url, headers={"Content-Type": "application/json"}, json=payload, timeout=25)
            if resp.status_code == 200:
                cands = resp.json().get("candidates", [])
                if cands:
                    out_parts = cands[0].get("content", {}).get("parts", [])
                    if out_parts and "text" in out_parts[0]:
                        out = out_parts[0]["text"]
                        return out if raw_mode else clean_reply(out)
            else:
                last_error = f"{model_name} ({resp.status_code})"
        except Exception as e:
            last_error = str(e)
            continue

    return f"⚠️ AI જવાબ લાવવામાં તકલીફ આવી: {last_error}"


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
    global _MEMORY_CACHE
    _MEMORY_CACHE = memory_data

    def _bg():
        try:
            write_file(CENTRAL_MIND_REPO, CENTRAL_MIND_PATH, json.dumps(memory_data, ensure_ascii=False, indent=2), "Update memory")
        except Exception:
            pass

    threading.Thread(target=_bg, daemon=True).start()


def process_smart_reply(user_message: str, extra_memory: str = "", tag: str = "chat", image_b64: str = None, mime_type: str = "image/jpeg"):
    mind = load_central_mind()
    old_mem = mind.get("memory", "")
    sys_extra = f"Permanent Memory:\n{old_mem}\n{extra_memory}".strip()
    ai_text = call_gemini(user_message, sys_extra, image_b64=image_b64, mime_type=mime_type)

    if user_message:
        new_mem = f"{old_mem}\n- User ({tag}): {user_message}\n- AI: {ai_text[:300]}".strip()
        save_central_mind_async({"memory": new_mem[-4000:]})

    return {"reply": ai_text, "response": ai_text, "answer": ai_text, "status": "success"}


async def extract_and_reply_image(request: Request):
    ctype = (request.headers.get("content-type") or "").lower()
    msg, img_b64, mime = "", None, "image/jpeg"
    try:
        if "multipart/form-data" in ctype:
            form = await request.form()
            msg = str(form.get("message") or form.get("prompt") or form.get("command") or form.get("question") or "")
            for v in form.values():
                if hasattr(v, "read"):
                    raw_bytes = await v.read()
                    if raw_bytes:
                        img_b64 = base64.b64encode(raw_bytes).decode("utf-8")
                        mime = getattr(v, "content_type", None) or "image/jpeg"
                        break
        else:
            data = await request.json()
            msg = data.get("message") or data.get("prompt") or data.get("command") or ""
            img_b64 = data.get("image") or data.get("image_base64") or data.get("base64") or data.get("file")
            mime = data.get("mime_type") or "image/jpeg"
    except Exception as e:
        return {"reply": f"⚠️ ફોટો વાંચવામાં એરર: {e}", "status": "error"}
    return process_smart_reply(msg, "", "vision", image_b64=img_b64, mime_type=mime)


@app.post("/vision")
@app.post("/analyze-image")
@app.post("/chat-with-image")
@app.post("/chat/image")
@app.post("/upload")
@app.post("/image")
@app.post("/multimodal")
@app.post("/ask-image")
async def vision_routes(request: Request):
    return await extract_and_reply_image(request)


@app.post("/agent")
async def agent_api(request: Request):
    data = await request.json()
    msg = data.get("command") or data.get("message") or data.get("prompt") or ""
    img = data.get("image") or data.get("image_base64")
    return process_smart_reply(msg, data.get("memory_context") or "", "agent", image_b64=img)


@app.post("/chat")
async def chat_api(request: Request):
    data = await request.json()
    msg = data.get("message") or data.get("prompt") or ""
    img = data.get("image") or data.get("image_base64")
    return process_smart_reply(msg, data.get("memory_context") or "", data.get("chatId") or "chat", image_b64=img)


@app.post("/dynamic-run")
async def dynamic_run(request: Request):
    data = await request.json()
    msg = data.get("prompt") or data.get("message") or ""
    return process_smart_reply(msg, "", "dynamic")


async def handle_mini_tool(request: Request):
    data = await request.json()
    prompt = data.get("prompt") or data.get("message") or ""
    sys_inst = "Create a single-file working HTML/CSS/JS tool. Output ONLY raw HTML without markdown backticks."
    code = call_gemini(prompt, sys_inst, raw_mode=True).replace("```html", "").replace("```", "").strip()
    return {"status": "success", "html": code, "code": code, "reply": code, "response": code}


@app.post("/build-tool")
@app.post("/mini-tool")
@app.post("/build-widget")
@app.post("/create-tool")
@app.post("/aura/mini-tool")
@app.post("/generate-tool")
async def tool_routes(request: Request):
    return await handle_mini_tool(request)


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
        msg = data.get("commit_message", f"AURA Direct Push: {file_path}").strip()
        if not file_path or not content:
            return {"status": "error", "message": "file_path અથવા content ખાલી છે."}
        result = write_file(repo, file_path, content, msg)
        return {"status": "success", "repo": repo, "file_path": file_path, "result": result}
    except Exception as e:
        return {"status": "error", "message": str(e)}