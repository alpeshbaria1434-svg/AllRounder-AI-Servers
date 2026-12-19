import os
import json
import base64
import requests

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GITHUB_OWNER = "alpeshbaria1434-svg"

ALLOWED_REPOS = [
    "AllRounder-AI-Servers",
    "AllRounder-AI-Android",
    "AllRounder-AI",
]

HEADERS = {
    "Authorization": f"token {GITHUB_TOKEN}",
    "Accept": "application/vnd.github.v3+json",
}


def get_file(repo: str, path: str):
    url = f"https://api.github.com/repos/{GITHUB_OWNER}/{repo}/contents/{path}"
    r = requests.get(url, headers=HEADERS, timeout=20)
    if r.status_code == 200:
        data = r.json()
        content = base64.b64decode(data["content"]).decode("utf-8", errors="ignore")
        return {"exists": True, "sha": data["sha"], "content": content}
    return {"exists": False, "sha": None, "content": ""}


def write_file(repo: str, path: str, content: str, message: str = "Auto-update by Dev Agent"):
    url = f"https://api.github.com/repos/{GITHUB_OWNER}/{repo}/contents/{path}"
    existing = get_file(repo, path)
    payload = {
        "message": message,
        "content": base64.b64encode(content.encode("utf-8")).decode("utf-8"),
    }
    if existing["exists"]:
        payload["sha"] = existing["sha"]
    r = requests.put(url, headers=HEADERS, json=payload, timeout=25)
    return r.status_code in (200, 201), r.json()


def delete_file(repo: str, path: str, message: str = "Auto-delete by Dev Agent"):
    url = f"https://api.github.com/repos/{GITHUB_OWNER}/{repo}/contents/{path}"
    existing = get_file(repo, path)
    if not existing["exists"]:
        return False, {"error": "File not found"}
    payload = {"message": message, "sha": existing["sha"]}
    r = requests.delete(url, headers=HEADERS, json=payload, timeout=20)
    return r.status_code == 200, r.json()


def ask_gemini_json(prompt: str):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    r = requests.post(url, json=body, timeout=45)
    r.raise_for_status()
    text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text)


def run_dev_command(command: str, repo: str = "AllRounder-AI-Android", file_path: str = ""):
    if repo not in ALLOWED_REPOS:
        return {"status": "error", "message": f"Invalid repo. Choose from: {ALLOWED_REPOS}"}
    if not GITHUB_TOKEN or not GEMINI_API_KEY:
        return {"status": "error", "message": "GITHUB_TOKEN or GEMINI_API_KEY missing in Render."}

    current_code = ""
    if file_path:
        file_data = get_file(repo, file_path)
        current_code = file_data["content"]

    prompt = f"""
You are an Autonomous Developer Agent for GitHub repo '{repo}'.
User Command: {command}
Target File Path (if given): {file_path}

Current File Content:
