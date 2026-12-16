import asyncio
import json
import logging
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

PLUGIN_DIR = Path(__file__).resolve().parents[1]
if str(PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(PLUGIN_DIR))

import plugin as pc_plugin


class FakeAPI:
    def __init__(self):
        self.calls = []

    async def call(self, api_name, **kwargs):
        self.calls.append((api_name, kwargs))
        return {"status": "ok", "retcode": 0, "data": {"message_id": 1}}


class FakeContext:
    def __init__(self, root):
        self.paths = SimpleNamespace(data_dir=root / "context", runtime_dir=root / "runtime")
        self.api = FakeAPI()
        self.logger = logging.getLogger("local-pc-assistant-test")


class LocalPCAssistantTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="local-pc-assistant-test-")
        self.root = Path(self.temp.name)
        self.context = FakeContext(self.root)
        self.plugin = pc_plugin.create_plugin()
        self.plugin._set_context(self.context)
        await self.plugin.on_load()

    async def asyncTearDown(self):
        await self.plugin.on_unload()
        self.temp.cleanup()

    def auth(self, **changes):
        result = {
            "platform": "qq",
            "user_id": pc_plugin.OWNER_QQ,
            "stream_id": "private-owner-stream",
        }
        result.update(changes)
        return result

    async def confirm(self, response):
        match = re.search(r"/pc_confirm\s+([A-Za-z0-9_-]+)", response["content"])
        self.assertIsNotNone(match, response)
        token = match.group(1)
        return await self.plugin.cmd_pc_confirm(
            **self.auth(), matched_groups={"token": token}
        )

    async def test_tool_scopes_and_identity_fields(self):
        for name in (
            "pc_list_dir",
            "pc_read_file",
            "pc_write_file",
            "pc_patch_file",
            "pc_delete",
            "pc_shell",
            "pc_browser",
        ):
            info = getattr(getattr(pc_plugin.LocalPCAssistantPlugin, name), "__maibot_component_info__")
            self.assertEqual(info.chat_scope, "private")
            self.assertEqual(info.platforms, ["qq"])
            schema = info.parameters_raw
            self.assertFalse(schema["additionalProperties"])
            self.assertTrue({"user_id", "group_id", "stream_id", "chat_id"}.isdisjoint(schema["properties"]))
        manifest = json.loads((PLUGIN_DIR / "_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], pc_plugin.PLUGIN_ID)

    async def test_rejects_non_owner_group_platform_and_missing_stream(self):
        bad_contexts = (
            self.auth(user_id="12345"),
            self.auth(group_id="98765"),
            self.auth(platform="web"),
            self.auth(stream_id="", chat_id=""),
        )
        for context in bad_contexts:
            result = await self.plugin.pc_shell("New-Item -Path should-not-exist.txt", **context)
            self.assertIn("已拒绝", result["content"])
        self.assertEqual(self.plugin._pending, {})
        audit = (self.plugin._data_dir / "audit.jsonl").read_text(encoding="utf-8")
        self.assertIn("access_denied", audit)

    async def test_list_and_read_file(self):
        target = self.root / "读我.txt"
        target.write_text("第一行\nsecond line", encoding="utf-8")
        listed = await self.plugin.pc_list_dir(str(self.root), **self.auth())
        self.assertIn("读我.txt", listed["content"])
        read = await self.plugin.pc_read_file(str(target), **self.auth())
        self.assertIn("第一行", read["content"])
        self.assertIn("has_more=false", read["content"])
        partial = await self.plugin.pc_read_file(str(target), offset=2, max_bytes=3, **self.auth())
        self.assertIn("next_offset=5", partial["content"])
        rejected = await self.plugin.pc_read_file(str(target), max_bytes=65537, **self.auth())
        self.assertIn("1..65536", rejected["content"])

    async def test_write_requires_one_time_confirmation(self):
        target = self.root / "new" / "code.py"
        response = await self.plugin.pc_write_file(str(target), "print('ok')\n", **self.auth())
        self.assertFalse(target.exists())
        self.assertIn("操作尚未执行", response["content"])
        success, _, _ = await self.confirm(response)
        self.assertTrue(success)
        self.assertEqual(target.read_text(encoding="utf-8"), "print('ok')\n")
        token = re.search(r"/pc_confirm\s+([A-Za-z0-9_-]+)", response["content"]).group(1)
        again, message, _ = await self.plugin.cmd_pc_confirm(
            **self.auth(), matched_groups={"token": token}
        )
        self.assertFalse(again)
        self.assertIn("无效", message)

    async def test_overwrite_is_explicit_and_patch_is_atomic_per_confirmation(self):
        target = self.root / "sample.txt"
        target.write_text("alpha beta", encoding="utf-8")
        refused = await self.plugin.pc_write_file(str(target), "bad", **self.auth())
        self.assertIn("目标已存在", refused["content"])
        self.assertEqual(target.read_text(encoding="utf-8"), "alpha beta")

        response = await self.plugin.pc_patch_file(
            str(target), "beta", "gamma", **self.auth()
        )
        self.assertEqual(target.read_text(encoding="utf-8"), "alpha beta")
        success, _, _ = await self.confirm(response)
        self.assertTrue(success)
        self.assertEqual(target.read_text(encoding="utf-8"), "alpha gamma")

        ambiguous = await self.plugin.pc_patch_file(
            str(target), "a", "x", replace_all=False, **self.auth()
        )
        success, message, _ = await self.confirm(ambiguous)
        self.assertFalse(success)
        self.assertIn("处匹配", message)
        self.assertEqual(target.read_text(encoding="utf-8"), "alpha gamma")

    async def test_delete_cancel_and_expiry_do_not_execute(self):
        first = self.root / "first.txt"
        first.write_text("keep", encoding="utf-8")
        response = await self.plugin.pc_delete(str(first), **self.auth())
        token = re.search(r"/pc_confirm\s+([A-Za-z0-9_-]+)", response["content"]).group(1)
        await self.plugin.cmd_pc_cancel(**self.auth(), matched_groups={"token": token})
        self.assertTrue(first.exists())

        response = await self.plugin.pc_delete(str(first), **self.auth())
        token = re.search(r"/pc_confirm\s+([A-Za-z0-9_-]+)", response["content"]).group(1)
        self.plugin._pending[token].expires_at = 0
        success, _, _ = await self.plugin.cmd_pc_confirm(
            **self.auth(), matched_groups={"token": token}
        )
        self.assertFalse(success)
        self.assertTrue(first.exists())

        response = await self.plugin.pc_delete(str(first), **self.auth())
        success, _, _ = await self.confirm(response)
        self.assertTrue(success)
        self.assertFalse(first.exists())

    async def test_shell_runs_after_confirmation_and_output_command(self):
        response = await self.plugin.pc_shell(
            "Write-Output 'pc-shell-ok'", cwd=str(self.root), timeout_seconds=20, **self.auth()
        )
        self.assertEqual(self.plugin._tasks, {})
        success, _, _ = await self.confirm(response)
        self.assertTrue(success)
        task = next(iter(self.plugin._tasks.values()))
        await asyncio.wait_for(task.runner, timeout=20)
        self.assertEqual(task.status, "succeeded", task.error)
        self.assertEqual(task.returncode, 0)
        self.assertIn("pc-shell-ok", task.output_path.read_bytes().decode("utf-8", errors="replace"))
        success, message, _ = await self.plugin.cmd_pc_output(
            **self.auth(), matched_groups={"task_id": task.id, "offset": None}
        )
        self.assertTrue(success)
        self.assertIn("pc-shell-ok", message)

    async def test_shell_timeout_kills_owned_task(self):
        response = await self.plugin.pc_shell(
            "Start-Sleep -Seconds 30", cwd=str(self.root), timeout_seconds=1, **self.auth()
        )
        await self.confirm(response)
        task = next(iter(self.plugin._tasks.values()))
        await asyncio.wait_for(task.runner, timeout=15)
        self.assertEqual(task.status, "timeout")
        self.assertIn("已终止任务进程树", task.error)

    async def test_shell_output_cap_terminates_task(self):
        original = pc_plugin.MAX_SHELL_OUTPUT_BYTES
        pc_plugin.MAX_SHELL_OUTPUT_BYTES = 512
        try:
            response = await self.plugin.pc_shell(
                "[Console]::Write('x' * 8192)", cwd=str(self.root), timeout_seconds=20, **self.auth()
            )
            await self.confirm(response)
            task = next(iter(self.plugin._tasks.values()))
            await asyncio.wait_for(task.runner, timeout=20)
            self.assertEqual(task.status, "output_limit")
            self.assertTrue(task.output_truncated)
            self.assertLess(task.output_path.stat().st_size, 1024)
        finally:
            pc_plugin.MAX_SHELL_OUTPUT_BYTES = original

    async def test_pc_stop_only_owned_task(self):
        response = await self.plugin.pc_shell(
            "Start-Sleep -Seconds 30", cwd=str(self.root), timeout_seconds=60, **self.auth()
        )
        await self.confirm(response)
        task = next(iter(self.plugin._tasks.values()))
        for _ in range(100):
            if task.process is not None:
                break
            await asyncio.sleep(0.02)
        self.assertIsNotNone(task.process)
        success, message, _ = await self.plugin.cmd_pc_stop(
            **self.auth(), matched_groups={"task_id": task.id}
        )
        self.assertTrue(success)
        self.assertEqual(task.status, "stopped")
        self.assertIn("stopped", message)

    async def test_browser_mutations_require_confirmation(self):
        calls = []

        async def fake_browser(**kwargs):
            calls.append(kwargs)
            return "browser-ok"

        self.plugin._execute_browser_action = fake_browser
        opened = await self.plugin.pc_browser("open", url="about:blank", **self.auth())
        self.assertEqual(opened["content"], "browser-ok")
        self.assertEqual(len(calls), 1)
        response = await self.plugin.pc_browser(
            "evaluate", script="document.title", **self.auth()
        )
        self.assertEqual(len(calls), 1)
        self.assertIn("操作尚未执行", response["content"])
        success, _, _ = await self.confirm(response)
        self.assertTrue(success)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[-1]["action"], "evaluate")

    async def test_qq_receipt_is_capped(self):
        success, message, _ = await self.plugin._command_reply(
            self.auth(), "x" * 5000
        )
        self.assertTrue(success)
        self.assertLessEqual(len(message), 3000)
        api_name, call = self.context.api.calls[-1]
        self.assertEqual(api_name, "adapter.napcat.message.send_private_msg")
        self.assertEqual(call["params"]["user_id"], int(pc_plugin.OWNER_QQ))
        self.assertLessEqual(len(call["params"]["message"]), 3000)


    @unittest.skipUnless(os.environ.get("PC_BROWSER_SMOKE") == "1", "仅在显式请求时打开本机浏览器")
    async def test_real_browser_smoke(self):
        page = self.root / "browser-smoke.html"
        page.write_text(
            "<!doctype html><meta charset='utf-8'><title>Agent Smoke</title>"
            "<h1>本机 Agent 浏览器测试</h1><input id='name'>"
            "<button id='go' onclick=\"document.querySelector('#status').textContent="
            "'你好，'+document.querySelector('#name').value\">提交</button>"
            "<p id='status'>未点击</p>",
            encoding="utf-8",
        )
        opened = await self.plugin.pc_browser("open", url=page.as_uri(), **self.auth())
        self.assertIn("本机 Agent 浏览器测试", opened["content"])
        self.assertIn("chrome", self.plugin._browser_engine)

        response = await self.plugin.pc_browser(
            "fill", selector="#name", text="麦麦", **self.auth()
        )
        success, _, _ = await self.confirm(response)
        self.assertTrue(success)
        response = await self.plugin.pc_browser("click", selector="#go", **self.auth())
        success, _, _ = await self.confirm(response)
        self.assertTrue(success)
        text = await self.plugin.pc_browser("text", selector="#status", **self.auth())
        self.assertIn("你好，麦麦", text["content"])

        response = await self.plugin.pc_browser(
            "evaluate", script="() => document.title", **self.auth()
        )
        success, _, _ = await self.confirm(response)
        self.assertTrue(success)
        screenshot = await self.plugin.pc_browser(
            "screenshot", path=str(self.root / "browser-smoke.png"), **self.auth()
        )
        self.assertIn("截图已保存", screenshot["content"])
        self.assertTrue((self.root / "browser-smoke.png").is_file())
        closed = await self.plugin.pc_browser("close", **self.auth())
        self.assertIn("已关闭", closed["content"])
        self.assertIsNone(self.plugin._browser_context)


if __name__ == "__main__":
    unittest.main()
