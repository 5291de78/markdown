import json
import subprocess

from openai import OpenAI

# ---------- 1. 连接本地 Ollama 的 OpenAI 兼容接口 ----------
# Ollama 在 http://localhost:11434/v1 暴露了标准的 OpenAI Chat Completions 接口。
# api_key 随便填一个非空字符串即可（本地 Ollama 不校验它）。
client = OpenAI(
    base_url="http://localhost:11434/v1",
    api_key="ollama",
)

MODEL = "gpt-oss:20b"


# ---------- 2. 定义工具函数 ----------
def run_system_command(command: str) -> str:
    """
    在本地操作系统上执行一条系统命令，并返回其输出结果。
    支持 Windows 的 cmd 命令和 macOS/Linux 的 shell 命令。

    Args:
        command: 要执行的系统命令，例如 "dir" 或 "ls -la"。

    Returns:
        命令的标准输出（stdout）和标准错误（stderr）的拼接结果。
    """
    try:
        # shell=True 在 Windows 下默认走 cmd，在 macOS/Linux 下默认走 sh。
        # 不要强制 encoding="utf-8"，否则中文 Windows 上 dir 的 GBK 输出会乱码。
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30,
            errors="replace",
        )

        output = result.stdout.strip()
        if result.stderr.strip():
            output += "\n[STDERR]\n" + result.stderr.strip()

        return output if output else "(命令执行成功，但无输出)"

    except subprocess.TimeoutExpired:
        return "错误：命令执行超时（30秒）。"
    except Exception as e:
        return f"错误：执行命令时发生异常：{str(e)}"


# ---------- 3. 用 JSON Schema 描述工具（OpenAI 标准格式） ----------
# OpenAI 协议里，tools 是一组 JSON Schema，不能直接传 Python 函数。
tools = [
    {
        "type": "function",
        "function": {
            "name": "run_system_command",
            "description": "在本地操作系统上执行一条系统命令，并返回其输出结果。",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "要执行的系统命令，例如 'ls -la'（macOS/Linux）或 'dir'（Windows）。",
                    },
                },
                "required": ["command"],
            },
        },
    }
]

# 系统提示词：告诉模型它的角色，以及可用工具的存在
system_prompt = r"""你是一个可以执行本地系统命令的助手。
当用户需要查看文件列表、目录内容或执行其他系统操作时，请调用 `run_system_command` 工具。
查看目录内容的命令是 `dir`，
当用户想玩五子棋时，请调用`run_system_command`工具
运行五子棋程序的指令是'"C:\Users\wangq\Desktop\C-Cpp-2026-main\C-Cpp-2026-main\gomoku-app\build\gomoku.exe"'
。"""

messages = [
    {"role": "system", "content": system_prompt},
    {"role": "user", "content": "我想玩五子棋。"},
]

print(f"👤 用户: {messages[-1]['content']}\n")

# ---------- 4. 第一次调用：让模型决定是否调用工具 ----------
response = client.chat.completions.create(
    model=MODEL,
    messages=messages,
    tools=tools,
)

message = response.choices[0].message

if message.tool_calls:
    print("🤖 模型决定调用工具...\n")

    # 先把 assistant 的 tool_calls 消息追加回历史（OpenAI 协议要求保留 id 与 arguments 原样）
    messages.append(
        {
            "role": "assistant",
            "content": message.content,
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,  # 保留原始 JSON 字符串
                    },
                }
                for tc in message.tool_calls
            ],
        }
    )

    for tc in message.tool_calls:
        func_name = tc.function.name
        # 关键区别：OpenAI 协议里 arguments 是 JSON 字符串，必须 json.loads 解析成 dict
        arguments = json.loads(tc.function.arguments)

        print(f"   🔧 工具名称: {func_name}")
        print(f"   📋 模型生成的参数: {arguments}\n")

        if func_name == "run_system_command":
            command_to_run = arguments.get("command", "")
            print(f"   💻 即将执行系统命令: `{command_to_run}`\n")

            tool_result = run_system_command(command_to_run)

            print(f"   📄 命令输出（截取前500字符）:\n{'-' * 40}")
            print(tool_result[:500])
            print(f"{'-' * 40}\n")

            # 回传工具结果：OpenAI 协议用 tool_call_id 关联，而不是 tool_name
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": tool_result,
                }
            )

    # ---------- 5. 第二次调用：基于工具的真实结果生成最终回答 ----------
    final_response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        tools=tools,
    )

    print("🤖 模型的最终回答:\n")
    print(final_response.choices[0].message.content)

else:
    print("🤖 模型直接回答（未调用工具）:\n")
    print(message.content)
