import os
import json
import requests
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from aura.dev_agent import get_file, write_file

app = FastAPI()

CENTRAL_MIND_PATH = "central_mind.json"
CENTRAL_MIND_REPO = "AllRounder-AI-Servers"

FALLBACK_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-1.5-flash",
    "gemini-1.5-pro",
    "gemini-pro"
]

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

def call_gemini(prompt: str, system_instruction: str = ""):
    if not GEMINI_API_KEY:
        return f"Gemini API key not configured. Received: {prompt}"
    
    last_error = None
    for model_name in FALLBACK_MODELS:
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
            
            payload = {
                "contents": contents
            }
            
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            if response.status_code == 200:
                res_data = response.json()
                candidates = res_data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts and "text" in parts[0]:
                        return parts[0]["text"]
            else:
                last_error = f"Status {response.status_code}: {response.text}"
        except Exception as e:
            last_error = e
            continue
            
    return f"Error calling Gemini AI: {str(last_error)}"

def load_central_mind():
    try:
        res = get_file(CENTRAL_MIND_REPO, CENTRAL_MIND_PATH)
        if res and res.get("exists") and res.get("content"):
            return json.loads(res["content"])
    except Exception:
        pass
    return {"memory": ""}

def save_central_mind(memory_data):
    try:
        content_str = json.dumps(memory_data, ensure_ascii=False, indent=2)
        write_file(CENTRAL_MIND_REPO, CENTRAL_MIND_PATH, content_str, "Update Central Mind memory")
    except Exception:
        pass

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
        save_central_mind({"memory": new_memory})
        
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
        save_central_mind({"memory": new_memory})
        
    return {
        "reply": ai_text,
        "response": ai_text,
        "answer": ai_text,
        "status": "success",
        "memory_loaded": old_memory,
        "chatId": chat_id
    }

@app.post("/aura/dev-agent")
async def dev_agent_endpoint(payload: dict):
    from aura.dev_agent import run_dev_command
    return run_dev_command(
        command=payload.get("command", ""),
        repo=payload.get("repo", "AllRounder-AI-Android"),
        file_path=payload.get("file_path", "")
    )
