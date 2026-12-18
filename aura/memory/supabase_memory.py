import os
import time
import requests
from typing import Dict, Any, List


class AuraMemory:
    """Supabase REST API દ્વારા કાયમી મેમરી (Keys ન હોય તો Safe Local Fallback)."""

    def __init__(self):
        self.url = os.getenv("SUPABASE_URL", "").rstrip("/")
        self.key = os.getenv("SUPABASE_KEY", "")
        self.fallback_memory: List[Dict[str, Any]] = []

    def _headers(self) -> Dict[str, str]:
        return {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }

    def save(self, category: str, title: str, content: str, model_used: str = "aura") -> Dict[str, Any]:
        record = {
            "category": category,
            "title": title[:150],
            "content": content[:8000],
            "model_used": model_used,
        }
        if not self.url or not self.key:
            record["created_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            self.fallback_memory.append(record)
            return {"status": "saved_local_fallback"}

        try:
            res = requests.post(
                f"{self.url}/rest/v1/aura_memory",
                headers=self._headers(),
                json=record,
                timeout=15,
            )
            res.raise_for_status()
            return {"status": "saved_supabase"}
        except Exception as e:
            self.fallback_memory.append(record)
            return {"status": "fallback_error", "error": str(e)}

    def get_recent(self, limit: int = 10) -> List[Dict[str, Any]]:
        if not self.url or not self.key:
            return self.fallback_memory[-limit:]

        try:
            res = requests.get(
                f"{self.url}/rest/v1/aura_memory?select=*&order=created_at.desc&limit={limit}",
                headers=self._headers(),
                timeout=15,
            )
            res.raise_for_status()
            return res.json()
        except Exception:
            return self.fallback_memory[-limit:]
