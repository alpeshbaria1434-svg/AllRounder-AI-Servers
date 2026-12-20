import os
import json
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from aura.dev_agent import get_file, write_file

app = FastAPI()

CENTRAL_MIND_PATH = "central_mind.json"
CENTRAL_MIND_REPO = "AllRounder-AI-Servers"

def load_central_mind():
    try:
        res = get_file(CENTRAL_MIND_REPO, CENTRAL_MIND_PATH)
        if res["exists"] and res["content"]:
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
    
    # 1. Load old memory from central_mind.json
    mind = load_central_mind()
    old_memory = mind.get("memory", "")
    
    # 2. Inject into Gemini system instruction or context (simulated here)
    system_instruction = f"Permanent Central Mind / Old Memory: {old_memory}"
    
    # Placeholder for actual Gemini call with system instruction
    response_text = f"Processed with memory. Response for: {user_message}"
    
    # 3. Background/Post update to central_mind.json if new important info exists
    if user_message:
        new_memory = f"{old_memory}\n- {user_message}".strip()
        save_central_mind({"memory": new_memory})
        
    return {"status": "success", "response": response_text, "memory_loaded": old_memory}

@app.post("/chat")
async def chat_api(request: Request):
    data = await request.json()
    user_message = data.get("message") or ""
    
    mind = load_central_mind()
    old_memory = mind.get("memory", "")
    
    system_instruction = f"Permanent Central Mind / Old Memory: {old_memory}"
    
    response_text = f"Chat response with memory for: {user_message}"
    
    if user_message:
        new_memory = f"{old_memory}\n- {user_message}".strip()
        save_central_mind({"memory": new_memory})
        
    return {"status": "success", "response": response_text, "memory_loaded": old_memory}
@app.post("/aura/dev-agent")
async def dev_agent_endpoint(payload: dict):
    from aura.dev_agent import run_dev_command
    return run_dev_command(
        command=payload.get("command", ""),
        repo=payload.get("repo", "AllRounder-AI-Android"),
        file_path=payload.get("file_path", "")
    )
