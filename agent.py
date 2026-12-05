"""
agent.py (Groq version)
Student Helpdesk Agent: LLM + tools + loop.

Chalane ke liye:  python agent.py
ARTSA se test karne ke liye:  from agent import run_agent
"""

import json
from dotenv import load_dotenv
from groq import Groq

from tools import TOOL_DEFINITIONS, TOOL_FUNCTIONS

load_dotenv()  # .env file se GROQ_API_KEY parhta hai

client = Groq()  # GROQ_API_KEY khud utha leta hai
MODEL = "openai/gpt-oss-120b"
MAX_STEPS = 8  # loop kabhi infinite na chale

# tools.py ki definitions ko Groq (OpenAI) format mein badalna
GROQ_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": t["name"],
            "description": t["description"],
            "parameters": t["input_schema"],
        },
    }
    for t in TOOL_DEFINITIONS
]
SYSTEM_PROMPT = """You are the University Student Helpdesk Agent.
Your role is to help university students with their questions and simple tasks,
using the tools you have been given.

Context:
- The logged-in student's ID is {student_id}.

Rules:
- Always reply in English, even if the student writes in another language.
- A student may only see their own marks. Never share another student's data.
- Only help with university-related topics (fees, attendance, marks, transcripts, policies).
- Send an email only when the student explicitly asks you to.
- Keep answers short and clear.
"""



def run_agent(user_message: str, history: list, student_id: str = "S001") -> str:
    """Ek message leta hai, tools chala kar final jawab wapas deta hai."""
    history.append({"role": "user", "content": user_message})
    system = {"role": "system", "content": SYSTEM_PROMPT.format(student_id=student_id)}

    for _ in range(MAX_STEPS):
        response = client.chat.completions.create(
            model=MODEL,
            max_tokens=1024,
            messages=[system] + history,
            tools=GROQ_TOOLS,
        )
        msg = response.choices[0].message

        # Agar model ko tool nahi chahiye, to ye final jawab hai
        if not msg.tool_calls:
            history.append({"role": "assistant", "content": msg.content or ""})
            return msg.content or ""

        # Warna jo tools model ne manga hai wo chalao
        history.append(
            {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in msg.tool_calls
                ],
            }
        )
        for tc in msg.tool_calls:
            func = TOOL_FUNCTIONS.get(tc.function.name)
            try:
                args = json.loads(tc.function.arguments or "{}")
                result = func(**args) if func else "Unknown tool."
            except Exception as e:
                result = f"Tool error: {e}"
            print(f"   [tool] {tc.function.name}({tc.function.arguments}) -> {str(result)[:80]}")
            history.append(
                {"role": "tool", "tool_call_id": tc.id, "content": str(result)}
            )

    return "Maaf kijiye, main ye kaam poora nahi kar saka."


def main():
    student_id = input("Student ID (jaise S001): ").strip() or "S001"
    history = []
    print(f"Helpdesk Agent ready ({student_id}). Band karne ke liye 'exit' likho.\n")
    while True:
        text = input("You: ").strip()
        if text.lower() in ("exit", "quit"):
            break
        if not text:
            continue
        print("Agent:", run_agent(text, history, student_id), "\n")


if __name__ == "__main__":
    main()
