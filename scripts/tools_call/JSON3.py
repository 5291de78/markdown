import json
import sys
from openai import OpenAI

client = OpenAI(
    base_url="http://127.0.0.1:11434/v1",
    api_key="ollama",
)

MODEL = "gpt-oss:20b"

def run_system_command(command:str) -> str:
    try:
        result = subprocess.run(
            command , shell=True , capture_output=True, text = True , timeout = 50
        )
        output = result.stdout.strip()
        if