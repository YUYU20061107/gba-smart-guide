"""行程分享编码：偏好 JSON → URL 安全 base64，无需后端存储。"""
from __future__ import annotations
import base64, json
from .models import Preferences

def encode_share(prefs: Preferences) -> str:
    raw = json.dumps(prefs.model_dump(mode="json"), ensure_ascii=False, separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")

def decode_share(code: str) -> Preferences:
    pad = "=" * (-len(code) % 4)
    raw = base64.urlsafe_b64decode(code + pad).decode()
    return Preferences.model_validate(json.loads(raw))
