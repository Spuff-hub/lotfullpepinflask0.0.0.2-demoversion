"""
Запуск pycodestyle в изолированной временной директории с таймаутом.

Код не выполняется — только статический анализ. Рабочая директория subprocess — песочница.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import List


_LINE_RE = re.compile(
    r"^.+:(?P<line>\d+):(?P<col>\d+): (?P<code>[EW]\d+) (?P<message>.+)$"
)


@dataclass
class PepViolation:
    line: int
    column: int
    code: str
    message: str


@dataclass
class PepResult:
    violations: List[PepViolation]
    raw_output: str
    error: str | None = None   # сообщение об ошибке запуска


def run_pycodestyle(code: str, *, sandbox_root: Path, timeout_sec: int = 20) -> PepResult:
    """
    Пишет код во временный .py файл внутри sandbox_root и запускает pycodestyle.
    Если pycodestyle не установлен или произошла ошибка — возвращает PepResult.error.
    """
    sandbox_root.mkdir(parents=True, exist_ok=True)
    name = f"snippet_{uuid.uuid4().hex}.py"
    path = sandbox_root / name
    path.write_text(code, encoding="utf-8", newline="\n")

    child_env = os.environ.copy()
    child_env["PYTHONNOUSERSITE"] = "1"

    cmd = [sys.executable, "-m", "pycodestyle", str(path)]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(sandbox_root),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            env=child_env,
            check=False,
        )
    except FileNotFoundError:
        path.unlink(missing_ok=True)
        return PepResult(violations=[], raw_output="", error="Python-интерпретатор не найден.")
    except subprocess.TimeoutExpired:
        path.unlink(missing_ok=True)
        return PepResult(violations=[], raw_output="", error="Превышен таймаут проверки (25 сек).")
    finally:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass

    out = (proc.stdout or "") + (proc.stderr or "")

    # pycodestyle не установлен — в stderr будет "No module named pycodestyle"
    if proc.returncode not in (0, 1) or "No module named" in out:
        return PepResult(
            violations=[],
            raw_output=out.strip(),
            error=(
                "pycodestyle не установлен или недоступен. "
                "Выполните: pip install pycodestyle"
            ),
        )

    violations: List[PepViolation] = []
    for line in out.splitlines():
        m = _LINE_RE.match(line.strip())
        if not m:
            continue
        violations.append(
            PepViolation(
                line=int(m.group("line")),
                column=int(m.group("col")),
                code=m.group("code"),
                message=m.group("message").strip(),
            )
        )
    return PepResult(violations=violations, raw_output=out.strip())
