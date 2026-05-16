"""
Шифрование сниппетов кода (Fernet).

Ключ: переменная окружения ENCRYPTION_KEY (44-символьный url-safe base64 от Fernet.generate_key()).
В development при отсутствии ключа генерируется ephemeral (логируется предупреждение).
"""
from __future__ import annotations

import logging
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger(__name__)

# Один глобальный ephemeral-ключ на весь процесс (не пересоздаём при каждом запросе)
_ephemeral_fernet: Fernet | None = None


class CodeVault:
    """Обёртка над Fernet для шифрования/расшифровки текста."""

    def __init__(self, fernet: Fernet) -> None:
        self._fernet = fernet

    def encrypt(self, plaintext: str) -> bytes:
        return self._fernet.encrypt(plaintext.encode("utf-8"))

    def decrypt(self, token: bytes) -> str:
        return self._fernet.decrypt(token).decode("utf-8")

    def decrypt_safe(self, token: bytes) -> Optional[str]:
        try:
            return self.decrypt(token)
        except InvalidToken:
            return None


def build_fernet_from_env(encryption_key: str | None, *, allow_ephemeral: bool) -> CodeVault:
    global _ephemeral_fernet
    if encryption_key:
        f = Fernet(encryption_key.strip().encode("ascii"))
        return CodeVault(f)
    if allow_ephemeral:
        if _ephemeral_fernet is None:
            key = Fernet.generate_key()
            _ephemeral_fernet = Fernet(key)
            logger.warning(
                "ENCRYPTION_KEY не задан: используется ephemeral Fernet key "
                "(данные не переживут перезапуск). "
                "Задайте ENCRYPTION_KEY в .env для постоянного шифрования."
            )
        return CodeVault(_ephemeral_fernet)
    raise RuntimeError("ENCRYPTION_KEY is required in this environment")
