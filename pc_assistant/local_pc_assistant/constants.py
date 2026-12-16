"""常量与模块级辅助函数。"""

import os
from pathlib import Path
from typing import Any, Optional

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
