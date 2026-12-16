"""数据模型。"""

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable, Optional


@dataclass
class PendingAction:
    token: str
    operation: str
    summary: str
    stream_id: str
    user_id: str
    expires_at: float
    callback: Callable[[], Awaitable[str]]


@dataclass
class ShellTask:
    id: str
    command: str
    cwd: Path
    timeout_seconds: int
    stream_id: str
    output_path: Path
    created_at: float
    started_at: float = 0.0
    finished_at: float = 0.0
    status: str = "starting"
    returncode: Optional[int] = None
    error: str = ""
    pid: Optional[int] = None
    process: Optional[asyncio.subprocess.Process] = None
    runner: Optional[asyncio.Task] = None
    stop_requested: bool = False
    output_truncated: bool = False
