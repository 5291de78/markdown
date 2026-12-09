import json
import sys
import subprocess
from openai import OpenAI

client = OpenAI(
    base_url="http://127.0.0.1:11434/v1",
    api_key="ollama",
)

MODEL = "gpt-oss:20b"

def run_system_command(command:str) -> str:
    try:
        result = subprocess.run(
            command , shell =True , capture_output = True , text = True , timeout = 10
        )
        output = result.stdout.strip()
        if result.stderr.strip():
            output += "\n[STDERR]\n" + result.stderr.strip()
        print(output if output else "success withoutput")
    except subprocess.TimeoutExpired:
        print( "[TIMEOUT]" )
    except Exception as e:
        print( "[ERROR]" + str(e) )

tools = [
{
"type": "function",
"function": {
"name": "run_system_command",
"description": "在本地操作系统上执⾏⼀条系统命令，并返回其输出结果。",
"parameters": {
"type": "object",
"properties": {
"command": {
"type": "string",
"description": "要执⾏的系统命令，例如 'ls -la' 或 'dir'",
},
},
"required": ["command"],
},
},
}
]

response = client.chat.completions.create(
    model=MODEL,
    messages=messages,
    tools=tools,
)
# 关键：把⼯具清单传进去
message = response.choices[0].message
if message.tool_calls:
# 模型想调⽤⼯具
else:
# 模型直接回答

messages = []

messages.append({
    "role": "assistant",
    "content": message.content,
    "tool_calls": [
        {
            "id": tc.id,
            "type": "function",
            "function": {
                "name": tc.function.name,
                "arguments": tc.function.arguments,  # 原样保留字符串
            },
        }
        for tc in message.tool_calls
    ],
})

for tc in message.tool_calls:
    arguments = json.loads(tc.function.arguments)
    # 字符串  dict
    command = arguments.get("command", "")
    result = run_system_command(command)
    messages.append({
        "role": "tool",
        "tool_call_id": tc.id,
        "content": result,
        })
    
final_response = client.chat.completions.create(
    model=MODEL,
    messages=messages,
    tools=tools,
)