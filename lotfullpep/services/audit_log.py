"""Запись событий безопасности в audit.log (без паролей и токенов)."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

_audit_logger: logging.Logger | None = None


def init_audit_logging(log_path: Path) -> None:
    """Настраивает отдельный логгер в файл (идемпотентно)."""
    global _audit_logger
    if _audit_logger is not None:
        return
    log_path.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(log_path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)sZ %(message)s"))
    lg = logging.getLogger("lotfullpep.audit")
    lg.setLevel(logging.INFO)
    lg.handlers.clear()
    lg.addHandler(handler)
    lg.propagate = False
    _audit_logger = lg


def audit_event(event: str, **fields: Any) -> None:
    """Фиксирует событие: event + безопасные поля (dict JSON одной строкой)."""
    if _audit_logger is None:
        return
    payload: dict[str, Any] = {"event": event, "ts": datetime.now(timezone.utc).isoformat()}
    for k, v in fields.items():
        if k.lower() in {"password", "token", "csrf", "secret"}:
            continue
        payload[k] = v
    _audit_logger.info(json.dumps(payload, ensure_ascii=False, default=str))


def audit_request(event: str, request, user_id: int | None = None, **extra: Any) -> None:
    """Добавляет IP и user-agent (укороченный) из request."""
    ip = request.headers.get("X-Forwarded-For", request.remote_addr)
    if ip and "," in ip:
        ip = ip.split(",")[0].strip()
    ua = (request.headers.get("User-Agent") or "")[:200]
    audit_event(event, ip=ip, user_agent=ua, user_id=user_id, **extra)
