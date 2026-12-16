"""终端工具 mixin：PowerShell 后台任务的启动、执行与清理。"""

import asyncio
import os
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any

from maibot_sdk import Tool

from .constants import (
    DEFAULT_SHELL_TIMEOUT,
    MAX_SHELL_COMMAND_BYTES,
    MAX_SHELL_OUTPUT_BYTES,
    MAX_SHELL_TIMEOUT,
    OWNER_QQ,
    _as_path,
    _integer,
    _object_schema,
    _preview,
    _string,
)
from .models import ShellTask


class ShellToolsMixin:
    @Tool(
        "pc_shell",
        description=(
            "在当前 Windows 用户权限下运行任意 PowerShell 命令。命令须经所有者一次性确认，确认前不会执行。"
            "确认后作为后台任务启动，使用 /pc_tasks、/pc_output、/pc_stop 查看或终止。"
            "默认超时 120 秒，最大 900 秒；输出有上限。不得请求管理员提权或绕过 UAC。"
        ),
        parameters=_object_schema(
            {
                "command": _string("完整 PowerShell 命令或脚本"),
                "cwd": _string("工作目录；留空使用当前用户主目录", ""),
                "timeout_seconds": _integer("任务超时秒数", DEFAULT_SHELL_TIMEOUT, 1, MAX_SHELL_TIMEOUT),
            },
            ["command"],
        ),
        platforms="qq",
        chat_scope="private",
        visibility="visible",
    )
    async def pc_shell(
        self,
        command: str,
        cwd: str = "",
        timeout_seconds: int = DEFAULT_SHELL_TIMEOUT,
        **kwargs: Any,
    ) -> dict[str, str]:
        stream_id, error = self._authorize(kwargs, "pc_shell")
        if error:
            return {"content": error}
        try:
            if not command.strip():
                raise ValueError("command 不能为空")
            if len(command.encode("utf-8")) > MAX_SHELL_COMMAND_BYTES:
                raise ValueError("PowerShell 命令不能超过 128 KiB")
            timeout = int(timeout_seconds)
            if not 1 <= timeout <= MAX_SHELL_TIMEOUT:
                raise ValueError("timeout_seconds 必须在 1..900 之间")
            workdir = _as_path(cwd or str(Path.home()))
            if not workdir.is_dir():
                raise NotADirectoryError(str(workdir))

            async def action() -> str:
                return await self._start_shell(command, workdir, timeout, stream_id or "")

            return await self._request_confirmation(
                stream_id=stream_id or "",
                operation="pc_shell",
                summary=f"运行 PowerShell：{_preview(command, 500)}；cwd={workdir}；timeout={timeout}s",
                callback=action,
                details={
                    "command_preview": _preview(command, 2000),
                    "command_length": len(command),
                    "cwd": str(workdir),
                    "timeout_seconds": timeout,
                },
            )
        except Exception as exc:
            return {"content": f"无法请求终端任务：{exc}"}

    async def _start_shell(self, command: str, cwd: Path, timeout: int, stream_id: str) -> str:
        task_id = uuid.uuid4().hex[:12]
        tasks_dir = self._tasks_dir
        if tasks_dir is None:
            raise RuntimeError("任务目录尚未初始化")
        task = ShellTask(
            id=task_id,
            command=command,
            cwd=cwd,
            timeout_seconds=timeout,
            stream_id=stream_id,
            output_path=tasks_dir / f"{task_id}.log",
            created_at=time.time(),
        )
        self._tasks[task_id] = task
        task.runner = asyncio.create_task(self._run_shell(task))
        self._audit(
            "shell_started",
            "pc_shell",
            task_id=task_id,
            stream_id=stream_id,
            user_id=OWNER_QQ,
            cwd=str(cwd),
            timeout_seconds=timeout,
        )
        return (
            f"终端任务已启动：{task_id}\n"
            f"状态：{task.status}；超时：{timeout}s\n"
            f"查看：/pc_output {task_id}\n"
            f"停止：/pc_stop {task_id}\n"
            f"完整日志：{task.output_path}"
        )

    async def _run_shell(self, task: ShellTask) -> None:
        try:
            creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
            process = await asyncio.create_subprocess_exec(
                "powershell.exe",
                "-NoLogo",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "-",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=str(task.cwd),
                creationflags=creationflags,
            )
            task.process = process
            task.pid = process.pid
            task.started_at = time.time()
            task.status = "running"
            await asyncio.wait_for(self._pump_shell(task), timeout=task.timeout_seconds)
            if task.output_truncated:
                task.status = "output_limit"
            elif task.stop_requested:
                task.status = "stopped"
            elif task.returncode == 0:
                task.status = "succeeded"
            else:
                task.status = "failed"
        except asyncio.TimeoutError:
            task.error = f"超过 {task.timeout_seconds} 秒，已终止任务进程树"
            await self._kill_process_tree(task)
            task.status = "timeout"
        except asyncio.CancelledError:
            task.stop_requested = True
            await self._kill_process_tree(task)
            task.status = "stopped"
            raise
        except Exception as exc:
            task.error = str(exc)
            task.status = "failed"
            self.ctx.logger.error("终端任务 %s 执行失败: %s", task.id, exc)
        finally:
            task.finished_at = time.time()
            self._audit(
                "shell_finished",
                "pc_shell",
                task_id=task.id,
                stream_id=task.stream_id,
                user_id=OWNER_QQ,
                status=task.status,
                returncode=task.returncode,
                error=_preview(task.error, 1000),
                output_path=str(task.output_path),
            )

    async def _pump_shell(self, task: ShellTask) -> None:
        process = task.process
        if process is None or process.stdout is None:
            raise RuntimeError("终端进程管道不可用")
        total = 0
        with task.output_path.open("wb") as output:
            if process.stdin is not None:
                try:
                    process.stdin.write(task.command.encode("utf-8") + b"\r\n")
                    await process.stdin.drain()
                    process.stdin.close()
                except (BrokenPipeError, ConnectionResetError):
                    pass
            while True:
                chunk = await process.stdout.read(16384)
                if not chunk:
                    break
                remaining = MAX_SHELL_OUTPUT_BYTES - total
                if remaining > 0:
                    output.write(chunk[:remaining])
                    total += min(len(chunk), remaining)
                if len(chunk) > remaining or total >= MAX_SHELL_OUTPUT_BYTES:
                    task.output_truncated = True
                    output.write(b"\r\n[output limit reached; process tree terminated]\r\n")
                    output.flush()
                    await self._kill_process_tree(task)
                    break
            task.returncode = await process.wait()

    async def _kill_process_tree(self, task: ShellTask) -> None:
        process = task.process
        if process is None or process.returncode is not None:
            return
        try:
            if os.name == "nt":
                killer = await asyncio.create_subprocess_exec(
                    "taskkill",
                    "/PID",
                    str(process.pid),
                    "/T",
                    "/F",
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                await asyncio.wait_for(killer.wait(), timeout=10)
            else:
                process.kill()
        except Exception:
            if process.returncode is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
        try:
            await asyncio.wait_for(process.wait(), timeout=10)
        except Exception:
            pass

    def _visible_tasks(self, stream_id: str) -> list[ShellTask]:
        return sorted(
            [task for task in self._tasks.values() if task.stream_id == stream_id],
            key=lambda task: task.created_at,
            reverse=True,
        )

    def _task_summary(self, task: ShellTask) -> str:
        now = time.time()
        end = task.finished_at or now
        start = task.started_at or task.created_at
        pieces = [
            f"任务 {task.id}",
            f"状态={task.status}",
            f"PID={task.pid or '-'}",
            f"returncode={task.returncode if task.returncode is not None else '-'}",
            f"耗时={max(0, int(end - start))}s",
            f"cwd={task.cwd}",
            f"命令={_preview(task.command, 240)}",
            f"日志={task.output_path}",
        ]
        if task.error:
            pieces.append(f"错误={_preview(task.error, 300)}")
        return "\n".join(pieces)
