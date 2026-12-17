import ast
import base64
import os
import re
import time
import requests
from typing import Dict, Any, List


class SafetyUpgradeController:
    """
    AURA નો Autonomous Upgrade Controller:
    1. AST Codebase Analysis & Syntax Validation
    2. Security Audit (API Keys / Dangerous Code Check)
    3. GitHub PR-First Workflow (ક્યારેય સીધું main પર push નહીં)
    4. 1-Click Rollback Support & Audit Log
    """

    def __init__(self, repo_owner: str = "alpeshbaria1434-svg", repo_name: str = "AllRounder-AI-Servers"):
        self.github_token = os.getenv("GITHUB_TOKEN", "")
        self.repo_owner = repo_owner
        self.repo_name = repo_name
        self.api_base = f"https://api.github.com/repos/{repo_owner}/{repo_name}"
        self.audit_log: List[Dict[str, Any]] = []

        # સંવેદનશીલ Keys કે ખતરનાક પેટર્ન્સની યાદી
        self.secret_patterns = [
            r"AIza[0-9A-Za-z\-_]{35}",          # Gemini / Google API Key
            r"sk-or-v1-[0-9a-zA-Z]{20,}",       # OpenRouter Key
            r"ghp_[0-9a-zA-Z]{36}",             # GitHub Classic Token
            r"github_pat_[0-9a-zA-Z_]{20,}",    # GitHub Fine-grained Token
            r"sk-[0-9a-zA-Z]{32,}",             # OpenAI-style Key
        ]

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.github_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def _log(self, action: str, status: str, details: Any):
        self.audit_log.append({
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "action": action,
            "status": status,
            "details": details,
        })

    # 1. AST Codebase Analysis & Syntax Check
    def analyze_python_code(self, code: str) -> Dict[str, Any]:
        try:
            tree = ast.parse(code)
            functions = [node.name for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
            classes = [node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]
            imports = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports.extend([alias.name for alias in node.names])
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imports.append(node.module)

            result = {
                "valid_syntax": True,
                "functions": sorted(set(functions)),
                "classes": sorted(set(classes)),
                "imports": sorted(set(imports)),
            }
            self._log("ast_analysis", "passed", {"functions_count": len(functions), "classes_count": len(classes)})
            return result
        except SyntaxError as e:
            err = f"Line {e.lineno}: {e.msg}"
            self._log("ast_analysis", "failed", err)
            return {"valid_syntax": False, "error": err}

    # 2. Security Audit
    def security_audit(self, code: str) -> Dict[str, Any]:
        issues = []
        for pattern in self.secret_patterns:
            if re.search(pattern, code):
                issues.append("Hardcoded API Key / Secret detected!")

        dangerous_calls = ["os.system(", "shutil.rmtree(", "eval(", "exec("]
        for call in dangerous_calls:
            if call in code:
                issues.append(f"Potentially dangerous call detected: {call}")

        passed = len(issues) == 0
        self._log("security_audit", "passed" if passed else "blocked", issues)
        return {"safe": passed, "issues": issues}

    # 3. Pre-Flight Gate (Syntax + Security)
    def verify_before_upgrade(self, file_path: str, new_code: str) -> Dict[str, Any]:
        sec = self.security_audit(new_code)
        if not sec["safe"]:
            return {"approved": False, "stage": "security", "details": sec["issues"]}

        if file_path.endswith(".py"):
            ast_res = self.analyze_python_code(new_code)
            if not ast_res["valid_syntax"]:
                return {"approved": False, "stage": "syntax", "details": ast_res["error"]}
            return {"approved": True, "stage": "passed", "analysis": ast_res}

        return {"approved": True, "stage": "passed", "analysis": {}}

    # 4. GitHub PR-First Auto-Upgrade (નવી બ્રાન્ચ + Commit + Pull Request)
    def create_upgrade_pr(self, file_path: str, new_code: str, pr_title: str, pr_body: str) -> Dict[str, Any]:
        if not self.github_token:
            return {"status": "error", "message": "GITHUB_TOKEN environment variable missing."}

        # પહેલાં Safety Gate પાસ કરવું ફરજિયાત છે
        check = self.verify_before_upgrade(file_path, new_code)
        if not check["approved"]:
            return {"status": "blocked", "reason": check}

        try:
            # A. main બ્રાન્ચનો લેટેસ્ટ SHA મેળવો (Backup Reference)
            ref_res = requests.get(f"{self.api_base}/git/ref/heads/main", headers=self._headers(), timeout=20)
            ref_res.raise_for_status()
            main_sha = ref_res.json()["object"]["sha"]

            # B. નવી સુરક્ષિત બ્રાન્ચ બનાવો
            branch_name = f"aura-upgrade-{int(time.time())}"
            branch_payload = {"ref": f"refs/heads/{branch_name}", "sha": main_sha}
            b_res = requests.post(f"{self.api_base}/git/refs", headers=self._headers(), json=branch_payload, timeout=20)
            b_res.raise_for_status()

            # C. જો ફાઈલ પહેલેથી હોય તો તેનો SHA મેળવો
            file_sha = None
            f_check = requests.get(f"{self.api_base}/contents/{file_path}?ref={branch_name}", headers=self._headers(), timeout=20)
            if f_check.status_code == 200:
                file_sha = f_check.json().get("sha")

            # D. નવી બ્રાન્ચમાં કોડ Commit કરો
            encoded_content = base64.b64encode(new_code.encode("utf-8")).decode("utf-8")
            commit_payload = {
                "message": f"[AURA Upgrade] {pr_title}",
                "content": encoded_content,
                "branch": branch_name,
            }
            if file_sha:
                commit_payload["sha"] = file_sha

            c_res = requests.put(f"{self.api_base}/contents/{file_path}", headers=self._headers(), json=commit_payload, timeout=20)
            c_res.raise_for_status()

            # E. Pull Request (PR) ઓપન કરો (સીધું main પર merge નહીં)
            pr_payload = {
                "title": f"🤖 AURA PR: {pr_title}",
                "head": branch_name,
                "base": "main",
                "body": f"{pr_body}\n\n---\n**Backup Main SHA:** `{main_sha}`\n*Auto-verified by AURA Safety Controller.*",
            }
            pr_res = requests.post(f"{self.api_base}/pulls", headers=self._headers(), json=pr_payload, timeout=20)
            pr_res.raise_for_status()
            pr_data = pr_res.json()

            self._log("create_pr", "success", {"pr_url": pr_data["html_url"], "backup_sha": main_sha})
            return {
                "status": "pr_created",
                "pr_number": pr_data["number"],
                "pr_url": pr_data["html_url"],
                "branch": branch_name,
                "backup_sha": main_sha,
            }

        except Exception as e:
            self._log("create_pr", "error", str(e))
            return {"status": "error", "message": str(e)}
