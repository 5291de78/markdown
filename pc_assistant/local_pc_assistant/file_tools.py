"""文件工具 mixin：列目录、读、写、补丁、删除。"""

import asyncio
import codecs
import json
import os
import shutil
from datetime import datetime, timezone
from typing import Any

from maibot_sdk import Tool

from .constants import (
    MAX_FILE_BYTES,
    MAX_READ_BYTES,
    MAX_WRITE_BYTES,
    OWNER_QQ,
    _as_path,
    _boolean,
    _decode_output,
    _integer,
    _object_schema,
    _preview,
    _string,
)


class FileToolsMixin:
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
