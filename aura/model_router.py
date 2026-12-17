import os
import time
import requests
from typing import Optional, Dict, Any, List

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
    """સામાન્ય કામ માટે ફાસ્ટ/ફ્રી મોડલ અને જટિલ કામ માટે પાવરફુલ મોડલ + Auto-Fallback."""
    def __init__(self):
        self.gemini_key = os.getenv("GEMINI_API_KEY", "")
        self.openrouter_key = os.getenv("OPENROUTER_API_KEY", "")
        self.breaker = CircuitBreaker()
        self.usage_log: List[Dict[str, Any]] = []

        # ટાસ્ક મુજબ મોડલની પ્રાથમિકતા (Free/Low-cost first)
        self.model_tiers = {
            "fast": [
                ("gemini", "gemini-2.0-flash"),
                ("openrouter", "meta-llama/llama-3.3-70b-instruct:free"),
                ("openrouter", "qwen/qwen-2.5-72b-instruct:free"),
            ],
            "complex": [
                ("gemini", "gemini-2.5-pro"),
                ("openrouter", "deepseek/deepseek-r1:free"),
                ("openrouter", "meta-llama/llama-3.3-70b-instruct:free"),
            ]
        }

    def _call_gemini(self, model: str, prompt: str, system_prompt: str = "") -> str:
        if not self.gemini_key:
            raise ValueError("GEMINI_API_KEY missing")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self.gemini_key}"
        full_text = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
        payload = {"contents": [{"parts": [{"text": full_text}]}]}
        res = requests.post(url, json=payload, timeout=45)
        res.raise_for_status()
        data = res.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    def _call_openrouter(self, model: str, prompt: str, system_prompt: str = "") -> str:
        if not self.openrouter_key:
            raise ValueError("OPENROUTER_API_KEY missing")
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.openrouter_key}",
            "Content-Type": "application/json"
        }
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        payload = {"model": model, "messages": messages}
        res = requests.post(url, headers=headers, json=payload, timeout=45)
        res.raise_for_status()
        return res.json()["choices"][0]["message"]["content"]

    def generate(self, prompt: str, system_prompt: str = "", tier: str = "fast") -> Dict[str, Any]:
        candidates = self.model_tiers.get(tier, self.model_tiers["fast"])
        errors = []

        for provider, model in candidates:
            model_id = f"{provider}:{model}"
            if not self.breaker.is_available(model_id):
                continue

            for attempt in range(2):  # 1 Retry per model
                start_time = time.time()
                try:
                    if provider == "gemini":
                        output = self._call_gemini(model, prompt, system_prompt)
                    else:
                        output = self._call_openrouter(model, prompt, system_prompt)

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
                    errors.append(f"{model_id} (try {attempt+1}): {str(e)}")
                    time.sleep(1.5)  # Rate-limit backoff

            self.breaker.record_failure(model_id)

        return {"status": "error", "message": "All models failed", "errors": errors}
