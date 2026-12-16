# local_pc_assistant

MaiBot 插件 `org.maibot.local-pc-assistant`：所有者 QQ 私聊控制本机的文件、终端（PowerShell）与浏览器。本包由单文件拆分而来，逻辑与原文一字不差。

## 每个文件装什么

- `constants.py`：全部常量（`OWNER_QQ`、`MAX_*` 等）与模块级辅助函数（`_as_path`、`_preview` 等）。
- `models.py`：`PendingAction`、`ShellTask` 两个数据类。
- `core.py`：`PluginCore`，生命周期（`on_load`/`on_unload`/`on_config_update`）与基础设施（鉴权、审计、回执、确认请求）；共享状态在 `__init__` 建立。
- `file_tools.py`：`FileToolsMixin`，5 个文件工具（`pc_list_dir`/`pc_read_file`/`pc_write_file`/`pc_patch_file`/`pc_delete`）。
- `shell_tools.py`：`ShellToolsMixin`，7 个终端方法（`pc_shell` 及后台任务执行/清理）。
- `browser_tools.py`：`BrowserToolsMixin`，4 个浏览器方法（`pc_browser` 及 Playwright 上下文管理）。
- `commands.py`：`CommandMixin`，6 个斜杠命令（`/pc_confirm` 等）。
- `plugin.py`：`LocalPCAssistantPlugin` 用多继承把上面所有类拼起来，外加 `create_plugin()`。

## mixin 如何拼成最终类

`plugin.py` 中 `LocalPCAssistantPlugin(PluginCore, FileToolsMixin, ShellToolsMixin, BrowserToolsMixin, CommandMixin)`。mixin 不写 `__init__`，只通过 `self` 使用 `PluginCore.__init__` 建立的状态（`self._pending`、`self._tasks`、`self._browser_lock` 等）。

## 建议阅读顺序

1. `constants.py` → `models.py`（地基）
2. `core.py`（鉴权/审计/确认流）
3. `file_tools.py` → `shell_tools.py` → `browser_tools.py`（三类工具）
4. `commands.py`（确认码如何驱动工具）
5. `plugin.py`（5 行收尾）
