import os
import re
import time
import requests
from typing import Dict, Any, List
from google import genai


class CircuitBreaker:
    """જો કોઈ AI મોડલ વારંવાર ફેલ થાય, તો તેને થોડા સમય માટે બ્લોક કરે છે."""
    def __init__(self, failure_threshold: int = 3, recovery_timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failures: Dict[str, int] = {}
        self.blocked_until: Dict[str, float] = {}

    def is_available(self, model_id: str) -> bool:
        if model_id in self.blocked_until:
            if time.time() < self.blocked_until[model_id]:
                return False
            del self.blocked_until[model_id]
            self.failures[model_id] = 0
        return True

    def record_failure(self, model_id: str):
        self.failures[model_id] = self.failures.get(model_id, 0) + 1
        if self.failures[model_id] >= self.failure_threshold:
            self.blocked_until[model_id] = time.time() + self.recovery_timeout

    def record_success(self, model_id: str):
        self.failures[model_id] = 0


class SmartModelRouter:
    """
    AURA Smart Router:
    - Google GenAI SDK (gemini-2.5-flash / gemini-2.0-flash)
    - OpenRouter Auto-Free Router (openrouter/free — ક્યારેય 404 નહીં આવે)
    - GitHub Models Fallback (gpt-4o-mini via GITHUB_TOKEN)
    - Secret Masking (એરરમાં ક્યારેય API Key લીક નહીં થાય)
    """
    def __init__(self):
        self.gemini_key = os.getenv("GEMINI_API_KEY", "")
        self.openrouter_key = os.getenv("OPENROUTER_API_KEY", "")
        self.github_token = os.getenv("GITHUB_TOKEN", "")
        self.breaker = CircuitBreaker()
        self.usage_log: List[Dict[str, Any]] = []

        self.model_tiers = {
            "fast": [
                ("gemini", "gemini-2.5-flash"),
                ("gemini", "gemini-2.0-flash"),
                ("openrouter", "openrouter/free"),
                ("github", "gpt-4o-mini"),
            ],
            "complex": [
                ("gemini", "gemini-2.5-flash"),
                ("openrouter", "openrouter/free"),
                ("github", "gpt-4o-mini"),
                ("gemini", "gemini-2.0-flash"),
            ]
        }

    def _sanitize_error(self, err_msg: str) -> str:
        """એરર મેસેજમાંથી API Keys હંમેશા છુપાવી દે છે."""
        return re.sub(r"(key=)[^&\s]+", r"\1***HIDDEN***", str(err_msg))

    def _call_gemini(self, model: str, prompt: str, system_prompt: str = "") -> str:
        if not self.gemini_key:
            raise ValueError("GEMINI_API_KEY missing")
        client = genai.Client(api_key=self.gemini_key)
        full_text = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
        response = client.models.generate_content(model=model, contents=full_text)
        return response.text

    def _call_openrouter(self, model: str, prompt: str, system_prompt: str = "") -> str:
        if not self.openrouter_key:
            raise ValueError("OPENROUTER_API_KEY missing")
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.openrouter_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://allrounder-ai-servers.onrender.com",
            "X-Title": "AURA All-Rounder AI"
        }
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        res = requests.post(url, headers=headers, json={"model": model, "messages": messages}, timeout=45)
        res.raise_for_status()
        return res.json()["choices"][0]["message"]["content"]

    def _call_github(self, model: str, prompt: str, system_prompt: str = "") -> str:
        if not self.github_token:
            raise ValueError("GITHUB_TOKEN missing")
        url = "https://models.inference.ai.azure.com/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.github_token}",
            "Content-Type": "application/json"
        }
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        res = requests.post(url, headers=headers, json={"model": model, "messages": messages}, timeout=45)
        res.raise_for_status()
        return res.json()["choices"][0]["message"]["content"]

    def generate(self, prompt: str, system_prompt: str = "", tier: str = "fast") -> Dict[str, Any]:
        candidates = self.model_tiers.get(tier, self.model_tiers["fast"])
        errors = []

        for provider, model in candidates:
            model_id = f"{provider}:{model}"
            if not self.breaker.is_available(model_id):
                continue

            for attempt in range(2):
                start_time = time.time()
                try:
                    if provider == "gemini":
                        output = self._call_gemini(model, prompt, system_prompt)
                    elif provider == "openrouter":
                        output = self._call_openrouter(model, prompt, system_prompt)
                    else:
                        output = self._call_github(model, prompt, system_prompt)

                    latency = round(time.time() - start_time, 2)
                    self.breaker.record_success(model_id)
                    self.usage_log.append({
                        "model": model_id,
                        "tier": tier,
                        "latency_sec": latency,
                        "status": "success"
                    })
                    return {"status": "ok", "model": model_id, "response": output, "latency": latency}

                except Exception as e:
                    errors.append(f"{model_id} (try {attempt+1}): {self._sanitize_error(e)}")
                    time.sleep(1.5)

            self.breaker.record_failure(model_id)

        return {"status": "error", "message": "All models failed", "errors": errors}
