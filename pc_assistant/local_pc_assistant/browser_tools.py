"""浏览器工具 mixin：持久化 Chrome/Edge 的启动与动作执行。"""

import json
import time
import uuid
from typing import Any
from urllib.parse import urlsplit

from maibot_sdk import Tool

from .constants import (
    OWNER_QQ,
    _as_path,
    _boolean,
    _clip_model,
    _integer,
    _object_schema,
    _preview,
    _string,
)


class BrowserToolsMixin:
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
