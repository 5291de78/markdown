"""QQ 私聊控制的本机 Agent：终端、文件/代码与浏览器。"""

import asyncio
import codecs
import json
import os
import secrets
import shutil
import subprocess
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional
from urllib.parse import urlsplit

from maibot_sdk import Command, MaiBotPlugin, Tool


PLUGIN_ID = "org.maibot.local-pc-assistant"
OWNER_QQ = "671340690"
CONFIRM_TTL_SECONDS = 60.0
MAX_PENDING_ACTIONS = 16
MAX_READ_BYTES = 64 * 1024
MAX_QQ_CHARS = 3000
MAX_MODEL_CHARS = 12000
MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_WRITE_BYTES = 4 * 1024 * 1024
MAX_SHELL_COMMAND_BYTES = 128 * 1024
MAX_SHELL_OUTPUT_BYTES = 8 * 1024 * 1024
DEFAULT_SHELL_TIMEOUT = 120
MAX_SHELL_TIMEOUT = 900


def _object_schema(properties: dict[str, Any], required: Optional[list[str]] = None) -> dict[str, Any]:
    """工具只声明业务参数，身份字段仅接受宿主运行时注入。"""
    return {
        "type": "object",
        "properties": properties,
        "required": required or [],
        "additionalProperties": False,
    }


def _string(description: str, default: Any = None, enum: Optional[list[str]] = None) -> dict[str, Any]:
    result: dict[str, Any] = {"type": "string", "description": description}
    if default is not None:
        result["default"] = default
    if enum is not None:
        result["enum"] = enum
    return result


def _integer(description: str, default: int, minimum: int, maximum: int) -> dict[str, Any]:
    return {
        "type": "integer",
        "description": description,
        "default": default,
        "minimum": minimum,
        "maximum": maximum,
    }


def _boolean(description: str, default: bool) -> dict[str, Any]:
    return {"type": "boolean", "description": description, "default": default}


def _preview(value: Any, limit: int = 300) -> str:
    text = str(value or "").replace("\r", "\\r").replace("\n", "\\n")
    return text if len(text) <= limit else text[:limit] + "…"


def _clip_qq(text: str) -> str:
    text = str(text or "")
    if len(text) <= MAX_QQ_CHARS:
        return text
    suffix = "\n…[QQ 回执已截断，完整内容见任务日志或指定文件]"
    return text[: MAX_QQ_CHARS - len(suffix)] + suffix


def _clip_model(text: str) -> str:
    text = str(text or "")
    if len(text) <= MAX_MODEL_CHARS:
        return text
    return text[:MAX_MODEL_CHARS] + "\n…[工具输出已截断]"


def _as_path(raw: Any) -> Path:
    return Path(os.path.expandvars(str(raw or "").strip() or ".")).expanduser().absolute()


def _decode_output(data: bytes, encoding: str = "utf-8") -> str:
    try:
        return data.decode(encoding, errors="replace")
    except LookupError:
        return data.decode("utf-8", errors="replace")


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


class LocalPCAssistantPlugin(MaiBotPlugin):
    """所有者私聊专属的本机操作插件。"""

    def __init__(self) -> None:
        super().__init__()
        self._data_dir: Optional[Path] = None
        self._audit_path: Optional[Path] = None
        self._tasks_dir: Optional[Path] = None
        self._screenshots_dir: Optional[Path] = None
        self._browser_profile_dir: Optional[Path] = None
        self._pending: dict[str, PendingAction] = {}
        self._tasks: dict[str, ShellTask] = {}
        self._playwright: Any = None
        self._browser_context: Any = None
        self._page: Any = None
        self._browser_engine = ""
        self._browser_lock = asyncio.Lock()

    async def on_load(self) -> None:
        base = Path(self.ctx.paths.data_dir) / "local_pc_assistant"
        self._data_dir = base
        self._audit_path = base / "audit.jsonl"
        self._tasks_dir = base / "tasks"
        self._screenshots_dir = base / "screenshots"
        self._browser_profile_dir = base / "browser-profile"
        for directory in (
            base,
            self._tasks_dir,
            self._screenshots_dir,
            self._browser_profile_dir,
            base / "downloads",
        ):
            directory.mkdir(parents=True, exist_ok=True)
        self._audit("plugin_loaded")
        self.ctx.logger.info("本机 Agent 已加载，仅允许 QQ:%s 的私聊调用", OWNER_QQ)

    async def on_unload(self) -> None:
        self._pending.clear()
        runners = []
        for task in self._tasks.values():
            if task.runner is not None and not task.runner.done():
                task.stop_requested = True
                task.runner.cancel()
                runners.append(task.runner)
        if runners:
            await asyncio.gather(*runners, return_exceptions=True)
        async with self._browser_lock:
            await self._close_browser_unlocked()
        self._audit("plugin_unloaded")

    async def on_config_update(self, scope: str, config_data: dict[str, Any], version: str) -> None:
        """本插件没有可配置项；接收宿主要求的配置生命周期通知。"""
        del scope, config_data, version
        self._audit("config_updated")

    def _require_data_dir(self) -> Path:
        if self._data_dir is None:
            raise RuntimeError("插件数据目录尚未初始化")
        return self._data_dir

    def _audit(self, event: str, operation: str = "", **details: Any) -> None:
        if self._audit_path is None:
            return
        record = {
            "time": datetime.now(timezone.utc).isoformat(),
            "event": event,
            "operation": operation,
            "pid": os.getpid(),
            **details,
        }
        try:
            with self._audit_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        except Exception as exc:
            self.ctx.logger.error("写入本机 Agent 审计日志失败: %s", exc)

    def _authorize(self, kwargs: dict[str, Any], operation: str) -> tuple[Optional[str], Optional[str]]:
        platform = str(kwargs.get("platform") or "").strip().lower()
        user_id = str(kwargs.get("user_id") or "").strip()
        group_id = str(kwargs.get("group_id") or "").strip()
        stream_id = str(kwargs.get("stream_id") or kwargs.get("chat_id") or "").strip()
        reason = ""
        if platform != "qq":
            reason = "仅支持 QQ 私聊"
        elif group_id:
            reason = "群聊调用已拒绝"
        elif user_id != OWNER_QQ:
            reason = "仅允许插件所有者调用"
        elif not stream_id:
            reason = "缺少真实聊天流标识"
        if reason:
            self._audit(
                "access_denied",
                operation,
                platform=platform,
                user_id=user_id,
                group_id=group_id,
                stream_id=stream_id,
                reason=reason,
            )
            return None, "已拒绝：" + reason + "。"
        return stream_id, None

    @staticmethod
    def _qq_send_succeeded(response: Any) -> bool:
        return isinstance(response, dict) and (
            response.get("status") in {"ok", "async"} or response.get("retcode") == 0
        )

    async def _send_quietly(self, stream_id: str, text: str) -> None:
        if not stream_id:
            return
        try:
            response = await self.ctx.api.call(
                "adapter.napcat.message.send_private_msg",
                params={"user_id": int(OWNER_QQ), "message": _clip_qq(text)},
            )
            if not self._qq_send_succeeded(response):
                self.ctx.logger.error("发送本机 Agent 回执失败: %s", response)
        except Exception as exc:
            self.ctx.logger.error("发送本机 Agent 回执失败: %s", exc)

    async def _command_reply(
        self, context: dict[str, Any], text: str, success: bool = True
    ) -> tuple[bool, str, int]:
        reply = _clip_qq(text)
        platform = str(context.get("platform") or "").strip().lower()
        stream_id = str(context.get("stream_id") or context.get("chat_id") or "").strip()
        user_id = str(context.get("user_id") or "").strip()
        group_id = str(context.get("group_id") or "").strip()
        if platform != "qq" or not stream_id or not (user_id or group_id):
            return False, "命令已处理，但缺少有效的 QQ 回执目标", 2
        if group_id:
            api_name = "adapter.napcat.group.send_group_msg"
            target = {"group_id": int(group_id) if group_id.isdigit() else group_id}
        else:
            api_name = "adapter.napcat.message.send_private_msg"
            target = {"user_id": int(user_id) if user_id.isdigit() else user_id}
        try:
            response = await self.ctx.api.call(api_name, params={**target, "message": reply})
            if not self._qq_send_succeeded(response):
                raise RuntimeError(f"QQ 适配器返回失败: {response}")
        except Exception as exc:
            self.ctx.logger.error("发送本机 Agent 命令回执失败: %s", exc)
            return False, f"命令已处理，但 QQ 回执发送失败: {exc}", 2
        return success, reply, 2

    def _purge_pending(self) -> None:
        now = time.monotonic()
        for token in [token for token, item in self._pending.items() if item.expires_at <= now]:
            self._pending.pop(token, None)

    async def _request_confirmation(
        self,
        *,
        stream_id: str,
        operation: str,
        summary: str,
        callback: Callable[[], Awaitable[str]],
        details: Optional[dict[str, Any]] = None,
    ) -> dict[str, str]:
        self._purge_pending()
        if len(self._pending) >= MAX_PENDING_ACTIONS:
            return {"content": "待确认操作过多，请先使用 /pc_cancel 清理或等待其过期。"}
        token = secrets.token_urlsafe(6)
        while token in self._pending:
            token = secrets.token_urlsafe(6)
        self._pending[token] = PendingAction(
            token=token,
            operation=operation,
            summary=summary,
            stream_id=stream_id,
            user_id=OWNER_QQ,
            expires_at=time.monotonic() + CONFIRM_TTL_SECONDS,
            callback=callback,
        )
        self._audit(
            "confirmation_required",
            operation,
            token=token,
            stream_id=stream_id,
            user_id=OWNER_QQ,
            summary=_preview(summary, 1000),
            **(details or {}),
        )
        message = (
            f"操作尚未执行，需要一次性确认。\n"
            f"操作：{summary}\n"
            f"请在 60 秒内由所有者私聊发送：/pc_confirm {token}\n"
            f"取消请发送：/pc_cancel {token}\n"
            "确认码仅可使用一次，不能由模型代为确认。"
        )
        await self._send_quietly(stream_id, message)
        return {"content": message}

    @Tool(
        "pc_list_dir",
        description="列出本机目录内容。仅限所有者 QQ 私聊；这是只读操作，无需确认。",
        parameters=_object_schema(
            {
                "path": _string("要列出的本机目录，支持绝对路径或相对路径", "."),
                "include_hidden": _boolean("是否包含点号开头的隐藏项", True),
                "max_entries": _integer("最多返回多少项", 200, 1, 1000),
            }
        ),
        platforms="qq",
        chat_scope="private",
        visibility="visible",
    )
    async def pc_list_dir(
        self,
        path: str = ".",
        include_hidden: bool = True,
        max_entries: int = 200,
        **kwargs: Any,
    ) -> dict[str, str]:
        stream_id, error = self._authorize(kwargs, "pc_list_dir")
        if error:
            return {"content": error}
        try:
            limit = int(max_entries)
            if not 1 <= limit <= 1000:
                raise ValueError("max_entries 必须在 1..1000 之间")
            target = _as_path(path)

            def work() -> dict[str, Any]:
                if not target.is_dir():
                    raise NotADirectoryError(str(target))
                entries = []
                with os.scandir(target) as iterator:
                    for entry in iterator:
                        if not include_hidden and entry.name.startswith("."):
                            continue
                        stat = entry.stat(follow_symlinks=False)
                        entries.append(
                            {
                                "name": entry.name,
                                "type": (
                                    "symlink"
                                    if entry.is_symlink()
                                    else "dir"
                                    if entry.is_dir(follow_symlinks=False)
                                    else "file"
                                ),
                                "size": stat.st_size,
                                "modified": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                            }
                        )
                entries.sort(key=lambda item: (item["type"] != "dir", item["name"].casefold()))
                return {
                    "path": str(target),
                    "count": min(len(entries), limit),
                    "total": len(entries),
                    "truncated": len(entries) > limit,
                    "entries": entries[:limit],
                }

            result = await asyncio.to_thread(work)
            self._audit("read_succeeded", "pc_list_dir", stream_id=stream_id, user_id=OWNER_QQ, path=str(target))
            return {"content": json.dumps(result, ensure_ascii=False, indent=2)}
        except Exception as exc:
            self._audit("read_failed", "pc_list_dir", stream_id=stream_id, error=str(exc))
            return {"content": f"列出目录失败：{exc}"}

    @Tool(
        "pc_read_file",
        description="读取本机文本或代码文件的一段内容。按字节偏移分页，单次最多 64 KiB；只读，无需确认。",
        parameters=_object_schema(
            {
                "path": _string("要读取的本机文件路径"),
                "offset": _integer("起始字节偏移", 0, 0, 2**63 - 1),
                "max_bytes": _integer("本次最多读取的字节数", 16384, 1, MAX_READ_BYTES),
                "encoding": _string("文本编码", "utf-8"),
            },
            ["path"],
        ),
        platforms="qq",
        chat_scope="private",
        visibility="visible",
    )
    async def pc_read_file(
        self,
        path: str,
        offset: int = 0,
        max_bytes: int = 16384,
        encoding: str = "utf-8",
        **kwargs: Any,
    ) -> dict[str, str]:
        stream_id, error = self._authorize(kwargs, "pc_read_file")
        if error:
            return {"content": error}
        try:
            start = int(offset)
            limit = int(max_bytes)
            if start < 0:
                raise ValueError("offset 不能为负数")
            if not 1 <= limit <= MAX_READ_BYTES:
                raise ValueError("max_bytes 必须在 1..65536 之间")
            codecs.lookup(encoding)
            target = _as_path(path)

            def work() -> tuple[int, bytes]:
                with target.open("rb") as handle:
                    handle.seek(0, os.SEEK_END)
                    size = handle.tell()
                    handle.seek(start)
                    data = handle.read(limit)
                return size, data

            size, data = await asyncio.to_thread(work)
            next_offset = start + len(data)
            text = _decode_output(data, encoding)
            header = (
                f"文件：{target}\n字节范围：{start}..{next_offset}/{size}；"
                f"has_more={str(next_offset < size).lower()}；next_offset={next_offset}\n"
            )
            self._audit(
                "read_succeeded",
                "pc_read_file",
                stream_id=stream_id,
                user_id=OWNER_QQ,
                path=str(target),
                offset=start,
                bytes=len(data),
            )
            return {"content": header + text}
        except Exception as exc:
            self._audit("read_failed", "pc_read_file", stream_id=stream_id, error=str(exc))
            return {"content": f"读取文件失败：{exc}"}

    @Tool(
        "pc_write_file",
        description="写入本机文本或代码文件。必须经所有者一次性确认；确认前不会创建或修改文件。",
        parameters=_object_schema(
            {
                "path": _string("目标文件路径"),
                "content": _string("要写入的完整文本内容"),
                "overwrite": _boolean("目标已存在时是否覆盖", False),
                "create_parents": _boolean("是否创建缺失的父目录", True),
                "encoding": _string("文本编码", "utf-8"),
            },
            ["path", "content"],
        ),
        platforms="qq",
        chat_scope="private",
        visibility="visible",
    )
    async def pc_write_file(
        self,
        path: str,
        content: str,
        overwrite: bool = False,
        create_parents: bool = True,
        encoding: str = "utf-8",
        **kwargs: Any,
    ) -> dict[str, str]:
        stream_id, error = self._authorize(kwargs, "pc_write_file")
        if error:
            return {"content": error}
        try:
            codecs.lookup(encoding)
            encoded = str(content).encode(encoding)
            if len(encoded) > MAX_WRITE_BYTES:
                raise ValueError("单次写入内容不能超过 4 MiB")
            target = _as_path(path)
            if target.exists() and target.is_dir():
                raise IsADirectoryError(str(target))
            if target.exists() and not overwrite:
                raise FileExistsError("目标已存在；如需覆盖请明确设置 overwrite=true")

            def write() -> str:
                if create_parents:
                    target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists() and not overwrite:
                    raise FileExistsError("确认时目标已存在，未覆盖")
                mode = "wb" if overwrite else "xb"
                with target.open(mode) as handle:
                    handle.write(encoded)
                return f"文件写入成功：{target}\n字节数：{len(encoded)}；overwrite={bool(overwrite)}"

            async def action() -> str:
                return await asyncio.to_thread(write)

            return await self._request_confirmation(
                stream_id=stream_id or "",
                operation="pc_write_file",
                summary=f"写入 {target}（{len(encoded)} 字节，overwrite={bool(overwrite)}）",
                callback=action,
                details={"path": str(target), "bytes": len(encoded), "overwrite": bool(overwrite)},
            )
        except Exception as exc:
            return {"content": f"无法请求文件写入：{exc}"}

    @Tool(
        "pc_patch_file",
        description="精确替换本机文本或代码文件中的 old_text。必须经所有者一次性确认；默认只替换一处。",
        parameters=_object_schema(
            {
                "path": _string("目标文件路径"),
                "old_text": _string("必须精确匹配的原文，不能为空"),
                "new_text": _string("替换后的文本"),
                "replace_all": _boolean("是否替换全部匹配；为 false 时多处匹配会拒绝", False),
                "encoding": _string("文本编码", "utf-8"),
            },
            ["path", "old_text", "new_text"],
        ),
        platforms="qq",
        chat_scope="private",
        visibility="visible",
    )
    async def pc_patch_file(
        self,
        path: str,
        old_text: str,
        new_text: str,
        replace_all: bool = False,
        encoding: str = "utf-8",
        **kwargs: Any,
    ) -> dict[str, str]:
        stream_id, error = self._authorize(kwargs, "pc_patch_file")
        if error:
            return {"content": error}
        try:
            if not old_text:
                raise ValueError("old_text 不能为空")
            codecs.lookup(encoding)
            target = _as_path(path)
            if not target.is_file():
                raise FileNotFoundError(str(target))

            def patch() -> str:
                raw = target.read_bytes()
                if len(raw) > MAX_FILE_BYTES:
                    raise ValueError("补丁文件不能超过 16 MiB")
                original = raw.decode(encoding)
                count = original.count(old_text)
                if count == 0:
                    raise ValueError("未找到 old_text，文件未修改")
                if count > 1 and not replace_all:
                    raise ValueError(f"old_text 有 {count} 处匹配；请扩大上下文或明确 replace_all=true")
                updated = original.replace(old_text, new_text, -1 if replace_all else 1)
                output = updated.encode(encoding)
                if len(output) > MAX_FILE_BYTES:
                    raise ValueError("补丁后的文件不能超过 16 MiB")
                target.write_bytes(output)
                return f"文件补丁成功：{target}\n替换 {count if replace_all else 1} 处；现 {len(output)} 字节"

            async def action() -> str:
                return await asyncio.to_thread(patch)

            return await self._request_confirmation(
                stream_id=stream_id or "",
                operation="pc_patch_file",
                summary=f"修改 {target}；old_text={_preview(old_text, 160)!r}；replace_all={bool(replace_all)}",
                callback=action,
                details={"path": str(target), "old_length": len(old_text), "new_length": len(new_text)},
            )
        except Exception as exc:
            return {"content": f"无法请求文件补丁：{exc}"}

    @Tool(
        "pc_delete",
        description="删除本机文件、符号链接或目录。必须经所有者一次性确认；递归删除目录须明确 recursive=true。",
        parameters=_object_schema(
            {
                "path": _string("要删除的本机路径"),
                "recursive": _boolean("是否递归删除目录及其内容", False),
            },
            ["path"],
        ),
        platforms="qq",
        chat_scope="private",
        visibility="visible",
    )
    async def pc_delete(
        self, path: str, recursive: bool = False, **kwargs: Any
    ) -> dict[str, str]:
        stream_id, error = self._authorize(kwargs, "pc_delete")
        if error:
            return {"content": error}
        try:
            target = _as_path(path)
            if not target.exists() and not target.is_symlink():
                raise FileNotFoundError(str(target))
            if target.is_dir() and not target.is_symlink() and not recursive:
                raise ValueError("目标是目录；空目录或递归删除也必须明确 recursive=true")

            def delete() -> str:
                if target.is_symlink() or not target.is_dir():
                    target.unlink()
                    kind = "符号链接/文件"
                elif recursive:
                    shutil.rmtree(target)
                    kind = "目录树"
                else:
                    target.rmdir()
                    kind = "空目录"
                return f"已删除{kind}：{target}"

            async def action() -> str:
                return await asyncio.to_thread(delete)

            return await self._request_confirmation(
                stream_id=stream_id or "",
                operation="pc_delete",
                summary=f"删除 {target}（recursive={bool(recursive)}）",
                callback=action,
                details={"path": str(target), "recursive": bool(recursive)},
            )
        except Exception as exc:
            return {"content": f"无法请求删除：{exc}"}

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

    @Tool(
        "pc_browser",
        description=(
            "操作本机持久化 Chrome/Edge 浏览器（有界面，独立资料目录）。open/text/screenshot/close 无需确认；"
            "click/fill/evaluate 必须经所有者一次性确认。open 返回页面正文；text 可读取指定 CSS 选择器；"
            "evaluate 执行 JavaScript；screenshot 保存 PNG。不得由模型代为确认。"
        ),
        parameters=_object_schema(
            {
                "action": _string(
                    "浏览器动作",
                    enum=["open", "text", "click", "fill", "evaluate", "screenshot", "close"],
                ),
                "url": _string("open 的 URL，允许 http/https/file/about:blank", ""),
                "selector": _string("text/click/fill 的 CSS 选择器；text 留空读取 body", ""),
                "text": _string("fill 要填入的文本", ""),
                "script": _string("evaluate 要执行的 JavaScript 表达式或函数", ""),
                "path": _string("screenshot 保存路径；留空使用插件截图目录", ""),
                "full_page": _boolean("screenshot 是否截取完整页面", True),
                "timeout_seconds": _integer("浏览器操作超时", 30, 1, 60),
            },
            ["action"],
        ),
        platforms="qq",
        chat_scope="private",
        visibility="visible",
        timeout_ms=90000,
    )
    async def pc_browser(
        self,
        action: str,
        url: str = "",
        selector: str = "",
        text: str = "",
        script: str = "",
        path: str = "",
        full_page: bool = True,
        timeout_seconds: int = 30,
        **kwargs: Any,
    ) -> dict[str, str]:
        stream_id, error = self._authorize(kwargs, "pc_browser")
        if error:
            return {"content": error}
        action = str(action or "").strip().lower()
        try:
            if action not in {"open", "text", "click", "fill", "evaluate", "screenshot", "close"}:
                raise ValueError("不支持的浏览器 action")
            timeout = int(timeout_seconds)
            if not 1 <= timeout <= 60:
                raise ValueError("timeout_seconds 必须在 1..60 之间")
            if action == "open":
                if not url.strip():
                    raise ValueError("open 需要 url")
                parsed = urlsplit(url)
                if parsed.scheme.lower() not in {"http", "https", "file"} and url != "about:blank":
                    raise ValueError("open 仅允许 http/https/file/about:blank")
            if action in {"click", "fill"} and not selector.strip():
                raise ValueError(f"{action} 需要 selector")
            if action == "evaluate" and not script.strip():
                raise ValueError("evaluate 需要 script")

            async def browser_action() -> str:
                return await self._execute_browser_action(
                    action=action,
                    url=url,
                    selector=selector,
                    text=text,
                    script=script,
                    path=path,
                    full_page=full_page,
                    timeout=timeout,
                )

            if action in {"click", "fill", "evaluate"}:
                if action == "evaluate":
                    summary = f"在浏览器执行 JavaScript：{_preview(script, 500)}"
                elif action == "fill":
                    summary = f"在浏览器元素 {selector} 填入文本（{len(text)} 字）"
                else:
                    summary = f"点击浏览器元素 {selector}"
                return await self._request_confirmation(
                    stream_id=stream_id or "",
                    operation=f"pc_browser.{action}",
                    summary=summary,
                    callback=browser_action,
                    details={"action": action, "selector": selector, "url": url},
                )
            result = await browser_action()
            self._audit(
                "browser_succeeded",
                f"pc_browser.{action}",
                stream_id=stream_id,
                user_id=OWNER_QQ,
                engine=self._browser_engine,
            )
            return {"content": result}
        except Exception as exc:
            self._audit("browser_failed", f"pc_browser.{action}", stream_id=stream_id, error=str(exc))
            return {"content": f"浏览器操作失败：{exc}"}

    async def _get_browser_page(self, timeout: int) -> Any:
        if self._browser_context is not None:
            if self._page is None or self._page.is_closed():
                pages = self._browser_context.pages
                self._page = pages[0] if pages else await self._browser_context.new_page()
            self._page.set_default_timeout(timeout * 1000)
            return self._page
        try:
            from playwright.async_api import async_playwright
        except ImportError as exc:
            raise RuntimeError("未安装 Playwright") from exc
        if self._playwright is None:
            self._playwright = await async_playwright().start()
        profile = self._browser_profile_dir
        if profile is None:
            raise RuntimeError("浏览器资料目录尚未初始化")
        errors = []
        for channel in ("chrome", "msedge", None):
            kwargs: dict[str, Any] = {
                "user_data_dir": str(profile),
                "headless": False,
                "viewport": {"width": 1280, "height": 800},
                "accept_downloads": True,
                "downloads_path": str(self._require_data_dir() / "downloads"),
            }
            if channel is not None:
                kwargs["channel"] = channel
            try:
                self._browser_context = await self._playwright.chromium.launch_persistent_context(**kwargs)
                self._browser_engine = channel or "bundled-chromium"
                break
            except Exception as exc:
                errors.append(f"{channel or 'bundled-chromium'}: {exc}")
        if self._browser_context is None:
            await self._playwright.stop()
            self._playwright = None
            raise RuntimeError("Chrome、Edge 与内置 Chromium 均启动失败：" + " | ".join(errors))
        self._browser_context.set_default_timeout(timeout * 1000)
        pages = self._browser_context.pages
        self._page = pages[0] if pages else await self._browser_context.new_page()
        self._page.set_default_timeout(timeout * 1000)
        return self._page

    async def _execute_browser_action(
        self,
        *,
        action: str,
        url: str,
        selector: str,
        text: str,
        script: str,
        path: str,
        full_page: bool,
        timeout: int,
    ) -> str:
        async with self._browser_lock:
            if action == "close":
                await self._close_browser_unlocked()
                return "本插件的浏览器与持久化上下文已关闭；磁盘资料目录保留。"
            page = await self._get_browser_page(timeout)
            timeout_ms = timeout * 1000
            if action == "open":
                await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                body = await page.locator("body").inner_text(timeout=timeout_ms)
                return _clip_model(
                    f"已打开：{page.url}\n标题：{await page.title()}\n浏览器：{self._browser_engine}\n\n{body}"
                )
            if action == "text":
                locator = page.locator(selector).first if selector.strip() else page.locator("body")
                content = await locator.inner_text(timeout=timeout_ms)
                return _clip_model(f"页面：{page.url}\n选择器：{selector or 'body'}\n\n{content}")
            if action == "click":
                await page.locator(selector).first.click(timeout=timeout_ms)
                return f"已点击：{selector}\n当前页面：{page.url}\n标题：{await page.title()}"
            if action == "fill":
                await page.locator(selector).first.fill(text, timeout=timeout_ms)
                return f"已填入 {len(text)} 字到：{selector}\n当前页面：{page.url}"
            if action == "evaluate":
                result = await page.evaluate(script)
                rendered = json.dumps(result, ensure_ascii=False, default=str, indent=2)
                return _clip_model(f"JavaScript 执行结果：\n{rendered}")
            if action == "screenshot":
                if path.strip():
                    target = _as_path(path)
                else:
                    screenshots = self._screenshots_dir
                    if screenshots is None:
                        raise RuntimeError("截图目录尚未初始化")
                    target = screenshots / f"{int(time.time())}-{uuid.uuid4().hex[:8]}.png"
                if target.suffix.lower() != ".png":
                    target = target.with_suffix(".png")
                target.parent.mkdir(parents=True, exist_ok=True)
                await page.screenshot(path=str(target), full_page=full_page, timeout=timeout_ms)
                return f"截图已保存：{target}\n页面：{page.url}\n标题：{await page.title()}"
            raise ValueError(f"不支持的 action: {action}")

    async def _close_browser_unlocked(self) -> None:
        context = self._browser_context
        playwright = self._playwright
        self._browser_context = None
        self._page = None
        self._playwright = None
        self._browser_engine = ""
        if context is not None:
            try:
                await context.close()
            except Exception as exc:
                self.ctx.logger.warning("关闭本机 Agent 浏览器失败: %s", exc)
        if playwright is not None:
            try:
                await playwright.stop()
            except Exception as exc:
                self.ctx.logger.warning("停止 Playwright 失败: %s", exc)

    @Command(
        "pc_confirm",
        description="确认一次性本机操作：/pc_confirm <确认码>",
        pattern=r"^\s*[/／]pc_confirm\s+(?P<token>[A-Za-z0-9_-]+)\s*$",
        timeout_ms=90000,
    )
    async def cmd_pc_confirm(self, **kwargs: Any) -> tuple[bool, str, int]:
        stream_id, error = self._authorize(kwargs, "pc_confirm")
        if error:
            return await self._command_reply(kwargs, error, False)
        self._purge_pending()
        token = str((kwargs.get("matched_groups") or {}).get("token") or "").strip()
        pending = self._pending.get(token)
        if pending is None or pending.stream_id != stream_id:
            return await self._command_reply(kwargs, "确认码无效、已过期或不属于当前会话。", False)
        self._pending.pop(token, None)
        self._audit(
            "confirmed",
            pending.operation,
            token=token,
            stream_id=stream_id,
            user_id=OWNER_QQ,
            summary=_preview(pending.summary, 1000),
        )
        try:
            result = await pending.callback()
            self._audit("operation_succeeded", pending.operation, token=token, stream_id=stream_id, user_id=OWNER_QQ)
            return await self._command_reply(kwargs, result)
        except Exception as exc:
            self._audit(
                "operation_failed",
                pending.operation,
                token=token,
                stream_id=stream_id,
                user_id=OWNER_QQ,
                error=str(exc),
            )
            self.ctx.logger.error("已确认本机操作失败: %s", exc, exc_info=True)
            return await self._command_reply(kwargs, f"操作已确认，但执行失败：{exc}", False)

    @Command(
        "pc_cancel",
        description="取消待确认操作：/pc_cancel [确认码]；不带确认码取消当前会话全部待确认项",
        pattern=r"^\s*[/／]pc_cancel(?:\s+(?P<token>[A-Za-z0-9_-]+))?\s*$",
    )
    async def cmd_pc_cancel(self, **kwargs: Any) -> tuple[bool, str, int]:
        stream_id, error = self._authorize(kwargs, "pc_cancel")
        if error:
            return await self._command_reply(kwargs, error, False)
        self._purge_pending()
        token = str((kwargs.get("matched_groups") or {}).get("token") or "").strip()
        removed = 0
        if token:
            pending = self._pending.get(token)
            if pending is not None and pending.stream_id == stream_id:
                self._pending.pop(token, None)
                removed = 1
        else:
            for key in [key for key, item in self._pending.items() if item.stream_id == stream_id]:
                self._pending.pop(key, None)
                removed += 1
        self._audit("confirmation_cancelled", stream_id=stream_id, user_id=OWNER_QQ, token=token, count=removed)
        return await self._command_reply(kwargs, f"已取消 {removed} 个待确认操作；未执行任何已取消操作。")

    @Command(
        "pc_tasks",
        description="查看本机 Agent 的 PowerShell 后台任务",
        pattern=r"^\s*[/／]pc_tasks\s*$",
    )
    async def cmd_pc_tasks(self, **kwargs: Any) -> tuple[bool, str, int]:
        stream_id, error = self._authorize(kwargs, "pc_tasks")
        if error:
            return await self._command_reply(kwargs, error, False)
        tasks = self._visible_tasks(stream_id or "")
        if not tasks:
            return await self._command_reply(kwargs, "当前会话没有终端任务。")
        text = "最近终端任务（最多 10 项）：\n\n" + "\n\n".join(self._task_summary(task) for task in tasks[:10])
        return await self._command_reply(kwargs, text)

    @Command(
        "pc_output",
        description="读取终端任务日志：/pc_output [任务ID] [字节偏移]",
        pattern=r"^\s*[/／]pc_output(?:\s+(?P<task_id>[A-Za-z0-9_-]+))?(?:\s+(?P<offset>\d+))?\s*$",
    )
    async def cmd_pc_output(self, **kwargs: Any) -> tuple[bool, str, int]:
        stream_id, error = self._authorize(kwargs, "pc_output")
        if error:
            return await self._command_reply(kwargs, error, False)
        groups = kwargs.get("matched_groups") or {}
        task_id = str(groups.get("task_id") or "").strip()
        offset = int(groups.get("offset") or 0)
        tasks = self._visible_tasks(stream_id or "")
        task = self._tasks.get(task_id) if task_id else (tasks[0] if tasks else None)
        if task is None or task.stream_id != stream_id:
            return await self._command_reply(kwargs, "找不到属于当前会话的该任务。", False)

        def read() -> tuple[int, bytes]:
            if not task.output_path.exists():
                return 0, b""
            size = task.output_path.stat().st_size
            with task.output_path.open("rb") as handle:
                handle.seek(offset)
                return size, handle.read(2400)

        size, data = await asyncio.to_thread(read)
        next_offset = offset + len(data)
        header = self._task_summary(task)
        header += f"\n日志字节={size}；本次={offset}..{next_offset}"
        if next_offset < size:
            header += f"\n下一页：/pc_output {task.id} {next_offset}"
        text = _decode_output(data) if data else "\n[该偏移暂无输出]"
        return await self._command_reply(kwargs, header + "\n--- 输出 ---\n" + text)

    @Command(
        "pc_stop",
        description="仅终止本插件启动的任务进程树：/pc_stop [任务ID]",
        pattern=r"^\s*[/／]pc_stop(?:\s+(?P<task_id>[A-Za-z0-9_-]+))?\s*$",
    )
    async def cmd_pc_stop(self, **kwargs: Any) -> tuple[bool, str, int]:
        stream_id, error = self._authorize(kwargs, "pc_stop")
        if error:
            return await self._command_reply(kwargs, error, False)
        task_id = str((kwargs.get("matched_groups") or {}).get("task_id") or "").strip()
        tasks = self._visible_tasks(stream_id or "")
        running = [task for task in tasks if task.status in {"starting", "running"}]
        task = self._tasks.get(task_id) if task_id else (running[0] if running else None)
        if task is None or task.stream_id != stream_id:
            return await self._command_reply(kwargs, "找不到可停止的当前会话任务。", False)
        if task.status not in {"starting", "running"}:
            return await self._command_reply(kwargs, "任务已结束：\n" + self._task_summary(task), False)
        task.stop_requested = True
        if task.process is None:
            if task.runner is not None:
                task.runner.cancel()
        else:
            await self._kill_process_tree(task)
        if task.runner is not None:
            try:
                await asyncio.wait_for(asyncio.shield(task.runner), timeout=15)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                task.runner.cancel()
        self._audit("shell_stopped", "pc_stop", task_id=task.id, stream_id=stream_id, user_id=OWNER_QQ)
        return await self._command_reply(kwargs, "已请求停止任务进程树。\n" + self._task_summary(task))

    @Command(
        "pc_help",
        description="显示本机 Agent 的所有者私聊用法",
        pattern=r"^\s*[/／]pc_help\s*$",
    )
    async def cmd_pc_help(self, **kwargs: Any) -> tuple[bool, str, int]:
        stream_id, error = self._authorize(kwargs, "pc_help")
        if error:
            return await self._command_reply(kwargs, error, False)
        text = (
            "本机 Agent（仅 QQ:671340690 私聊）\n"
            "直接在私聊中说明要运行的 PowerShell、要读写的文件/代码或要操作的网页。\n\n"
            "只读：pc_list_dir、pc_read_file；浏览器 open/text/screenshot/close。\n"
            "需一次性确认：pc_write_file、pc_patch_file、pc_delete、pc_shell，"
            "以及浏览器 click/fill/evaluate。工具返回确认码时操作尚未执行。\n\n"
            "/pc_confirm <确认码>  60 秒内确认并执行一次\n"
            "/pc_cancel [确认码]  取消指定或全部待确认操作\n"
            "/pc_tasks  查看终端任务\n"
            "/pc_output [任务ID] [字节偏移]  分页读取任务日志\n"
            "/pc_stop [任务ID]  停止本插件拥有的进程树\n"
            "/pc_help  显示本帮助\n\n"
            "终端默认超时 120 秒（最大 900 秒），完整输出在任务日志；QQ 回执最多 3000 字。"
        )
        return await self._command_reply(kwargs, text)


def create_plugin() -> LocalPCAssistantPlugin:
    return LocalPCAssistantPlugin()
