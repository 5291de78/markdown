"""斜杠命令 mixin：确认、取消与终端任务管理。"""

import asyncio
from typing import Any

from maibot_sdk import Command

from .constants import OWNER_QQ, _decode_output, _preview


class CommandMixin:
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
