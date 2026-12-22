import os
import ast
import json
import base64
import importlib.util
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
    try:
        url = f"https://api.github.com/repos/{GITHUB_OWNER}/{repo}/contents/{path}"
        r = requests.get(url, headers=HEADERS, timeout=20)
        if r.status_code == 200:
            data = r.json()
            content = base64.b64decode(data["content"]).decode("utf-8", errors="ignore")
            return {"exists": True, "sha": data["sha"], "content": content}
    except Exception:
        pass
    return {"exists": False, "sha": None, "content": ""}


def write_file(repo: str, path: str, content: str, message: str = "Auto-update by Dev Agent"):
    try:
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
    except Exception as e:
        return False, {"error": str(e)}


def delete_file(repo: str, path: str, message: str = "Auto-delete by Dev Agent"):
    try:
        url = f"https://api.github.com/repos/{GITHUB_OWNER}/{repo}/contents/{path}"
        existing = get_file(repo, path)
        if not existing["exists"]:
            return False, {"error": "File not found"}
        payload = {"message": message, "sha": existing["sha"]}
        r = requests.delete(url, headers=HEADERS, json=payload, timeout=20)
        return r.status_code == 200, r.json()
    except Exception as e:
        return False, {"error": str(e)}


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
                                parsed = json.loads(text)
                if isinstance(parsed, list) and len(parsed) > 0:
                    return parsed[0]
                return parsed
                
            last_err = f"{model}: {r.status_code} - {r.text[:200]}"
        except Exception as e:
            last_err = f"{model}: {str(e)}"
    raise Exception(f"All Gemini models failed. Last error: {last_err}")


def hard_validate_python(path: str, content: str):
    """Render પર અપલોડ કરતા પહેલા કડક ચેકિંગ — એરર હોય તો અપલોડ રોકી દેશે."""
    try:
        tree = ast.parse(content)
    except SyntaxError as e:
        return False, f"SyntaxError at line {e.lineno}: {e.msg}"

    if path == "main.py" and "FastAPI" not in content:
        return False, "main.py માં FastAPI missing છે — અપલોડ રોકવામાં આવ્યું."

    missing_libs = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mod = alias.name.split(".")[0]
                if mod not in ("aura",) and importlib.util.find_spec(mod) is None:
                    missing_libs.append(mod)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mod = node.module.split(".")[0]
            if mod not in ("aura",) and importlib.util.find_spec(mod) is None:
                missing_libs.append(mod)

    if missing_libs:
        return False, f"આ લાઇબ્રેરી Render પર ઇન્સ્ટોલ નથી: {', '.join(set(missing_libs))}"

    return True, "Python validation passed."


def verify_and_fix_code(path: str, content: str, original_content: str):
    py_err = ""
    if path.endswith(".py"):
        ok, msg = hard_validate_python(path, content)
        if not ok:
            py_err = msg

    review_prompt = (
        f"You are a strict senior code reviewer. Check this updated code for '{path}'.\n"
        f"Detected Error (if any): {py_err}\n\n"
        f"Updated Code:\n---\n{content}\n---\n\n"
        "Fix any syntax errors, missing imports, uninstalled Python libraries, or broken logic.\n"
        "Return ONLY valid JSON:\n"
        '{"has_error": true or false, "fixed_content": "full corrected code if has_error is true, else empty string", '
        '"review_note": "short note in Gujarati"}'
    )
    try:
        review = ask_gemini_json(review_prompt)
        if review.get("has_error") and review.get("fixed_content"):
            content = review["fixed_content"]
            note = review.get("review_note", "કોડ ઓટો-ફિક્સ કરવામાં આવ્યો.")
        else:
            note = review.get("review_note", "કોઈ એરર નથી મળી.")
    except Exception:
        note = "Reviewer skipped."

    # અપલોડ કરતા પહેલા છેલ્લું કડક ચેક (Hard Lock)
    if path.endswith(".py"):
        ok, final_msg = hard_validate_python(path, content)
        if not ok:
            return None, f"❌ અપલોડ રોકવામાં આવ્યું (Render સુરક્ષિત છે): {final_msg}"

    return content, note


def run_dev_command(command: str, repo: str = "AllRounder-AI-Android", file_path: str = ""):
    try:
        if not file_path:
            cmd_lower = command.lower()
            if "dev_agent" in cmd_lower:
                repo = "AllRounder-AI-Servers"
                file_path = "aura/dev_agent.py"
            elif any(k in cmd_lower for k in ("main.py", "server", "dynamic", "central mind")):
                repo = "AllRounder-AI-Servers"
                file_path = "main.py"
            elif any(k in cmd_lower for k in ("mainactivity", "android", "app", "ui", "chat")):
                repo = "AllRounder-AI-Android"
                file_path = "app/src/main/java/com/alpesh/allrounderai/MainActivity.kt"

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
            "Decide the exact action and return ONLY valid JSON:\n"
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
            new_code = plan.get("new_content", "")
            review_note = ""
            if target_path.endswith((".py", ".kt", ".java")):
                new_code, review_note = verify_and_fix_code(target_path, new_code, current_code)
                if new_code is None:
                    return {
                        "status": "blocked",
                        "action": "write",
                        "path": target_path,
                        "summary": review_note,
                    }
            ok, res = write_file(repo, target_path, new_code, msg)
            return {
                "status": "success" if ok else "error",
                "action": "write",
                "path": target_path,
                "summary": plan.get("summary"),
                "review_note": review_note,
                "github": res.get("commit", {}).get("html_url", res),
            }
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
