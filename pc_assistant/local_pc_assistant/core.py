"""插件核心：生命周期与共享基础设施。"""

import asyncio
import json
import os
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

from maibot_sdk import MaiBotPlugin

from .constants import (
    CONFIRM_TTL_SECONDS,
    MAX_PENDING_ACTIONS,
    OWNER_QQ,
    _clip_qq,
    _preview,
)
from .models import PendingAction, ShellTask


class PluginCore(MaiBotPlugin):
    """生命周期与基础设施：所有 mixin 共享的状态都在 __init__ 中建立。"""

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
