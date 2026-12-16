"""最终插件类：把核心与全部 mixin 拼成 LocalPCAssistantPlugin。"""

from .browser_tools import BrowserToolsMixin
from .commands import CommandMixin
from .core import PluginCore
from .file_tools import FileToolsMixin
from .shell_tools import ShellToolsMixin


class LocalPCAssistantPlugin(PluginCore, FileToolsMixin, ShellToolsMixin, BrowserToolsMixin, CommandMixin):
    """所有者私聊专属的本机操作插件。"""


def create_plugin() -> LocalPCAssistantPlugin:
    return LocalPCAssistantPlugin()
