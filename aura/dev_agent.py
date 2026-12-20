import os
import json
import base64
import ast
import requests

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GITHUB_OWNER = "alpeshbaria1434-svg"

ALLOWED_REPOS = [
    "AllRounder-AI-Servers",
    "AllRounder-AI-Android",
    "AllRounder-AI",
]
FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-3.8-flash",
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
    last_err = ""
    for model in FALLBACK_MODELS:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
            body = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            }
            r = requests.post(url, json=body, timeout=60)
            if r.status_code == 200:
                text = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                if text.startswith("```"):
                    text = text.strip("`").replace("json", "", 1).strip()
                return json.loads(text)
            last_err = f"{model}: {r.status_code} - {r.text[:200]}"
        except Exception as e:
            last_err = f"{model}: {str(e)}"
    raise Exception(f"All Gemini models failed. Last error: {last_err}")


def verify_and_fix_code(path: str, content: str, original_content: str):
    if path.endswith(".py"):
        try:
            ast.parse(content)
        except SyntaxError as e:
            syntax_prompt = (
                f"Fix the following Python syntax error:\nError: {e}\n"
                f"Code:\n---\n{content}\n---\n"
                f"Return ONLY valid JSON: {{"has_error": true, "fixed_content": "corrected full code", "review_note": "explanation"}}"
            -----
            )
            try:
                res = ask_gemini_json(syntax_prompt)
                if res.get("has_error") and res.get("fixed_content"):
                    content = res["fixed_content"]
            except Exception:
                pass

    review_prompt = (
        f"Review the following code update for path '{path}'.\n"
        f"Original Code:\n---\n{original_content}\n---\n"
        f"Proposed New Code:\n---\n{content}\n---\n"
        f"Check strictly for: missing imports, uninitialized Kotlin properties, syntax/bracket errors, typos in Android APIs, or accidentally deleted existing code.\n"
        f"Return ONLY valid JSON in this exact format:\n"
        f"{{\"has_error\": bool, \"fixed_content\": "full corrected code if error found else same as proposed", \"review_note\": "explanation of fixes or empty string"}}"
    )

    try:
        review_res = ask_gemini_json(review_prompt)
        if review_res.get("has_error") and review_res.get("fixed_content"):
            return review_res["fixed_content"], review_res.get("review_note", "")
    except Exception:
        pass

    return content, ""


def run_dev_command(command: str, repo: str = "AllRounder-AI-Android", file_path: str = ""):
    try:
        if repo not in ALLOWED_REPOS:
            return {"status": "error", "message": f"Invalid repo. Choose from: {ALLOWED_REPOS}"}
        if not GITHUB_TOKEN or not GEMINI_API_KEY:
            return {"status": "error", "message": "GITHUB_TOKEN or GEMINI_API_KEY missing in Render."}

        current_code = ""
        if file_path:
            file_data = get_file(repo, file_path)
            current_code = file_data["content"]

        prompt = (
            f"You are an Autonomous Developer Agent for GitHub repo '{repo}'.\n"
            f"User Command: {command}\n"
            f"Target File Path (if given): {file_path}\n\n"
            f"Current File Content:\n---\n{current_code}\n---\n\n"
            f"Decide the exact action and return ONLY valid JSON:\n"
            '{"action": "write" or "delete" or "read", '
            '"path": "exact/file/path", '
            '"commit_message": "short commit message", '
            '"new_content": "full updated file content if action is write, else empty string", '
            '"summary": "short explanation in Gujarati of what you did"}'
        )

        plan = ask_gemini_json(prompt)
        action = plan.get("action")
        target_path = plan.get("path") or file_path
        msg = plan.get("commit_message", "Dev Agent update")

        if action == "write":
            raw_new_content = plan.get("new_content", "")
            fixed_new_content, review_note = verify_and_fix_code(target_path, raw_new_content, current_code)
            ok, res = write_file(repo, target_path, fixed_new_content, msg)
            response_data = {
                "status": "success" if ok else "error",
                "action": "write",
                "path": target_path,
                "summary": plan.get("summary"),
                "github": res.get("commit", {}).get("html_url", res),
            }
            if review_note:
                response_data["review_note"] = review_note
            return response_data
        elif action == "delete":
            ok, res = delete_file(repo, target_path, msg)
            return {
                "status": "success" if ok else "error",
                "action": "delete",
                "path": target_path,
                "summary": plan.get("summary"),
            }
        else:
            data = get_file(repo, target_path)
            return {
                "status": "success" if data["exists"] else "error",
                "action": "read",
                "path": target_path,
                "summary": plan.get("summary"),
                "content_preview": data["content"][:500],
            }
    except Exception as e:
        return {"status": "error", "message": str(e)}
