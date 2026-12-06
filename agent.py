"""
agent.py
Student Helpdesk Agent: model + tools + loop.

To run:  py agent.py
For ARTSA / tests:
    import database
    from agent import run_agent
    session = database.get_student("S001")
    history = []
    reply = run_agent("Show my marks", history, session)
"""

import json

from groq import APIError, Groq

import config
import database
import tools

if not config.GROQ_API_KEY:
    raise SystemExit("Error: GROQ_API_KEY is missing from the .env file.")

client = Groq(api_key=config.GROQ_API_KEY)

# Convert tools.py definitions into Groq (OpenAI) format
GROQ_TOOLS = [
    {
        "type": "function",
        "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]},
    }
    for t in tools.TOOL_DEFINITIONS
]


def build_system_prompt(session):
    """Reads system_prompt.txt and fills in values from .env / session."""
    with open(config.PROMPT_FILE, encoding="utf-8") as f:
        template = f.read()
    return template.format(
        university_name=config.UNIVERSITY_NAME,
        helpdesk_email=config.HELPDESK_EMAIL,
        student_id=session["student_id"],
        student_name=session["name"],
    )


def run_agent(user_message, history, session):
    """Takes a message, runs tools if needed, and returns the final response."""
    history.append({"role": "user", "content": user_message})
    system = {"role": "system", "content": build_system_prompt(session)}

    for _ in range(config.MAX_STEPS):
        # 1. Send the question, rules, and list of tools to the model
        try:
            response = client.chat.completions.create(
                model=config.GROQ_MODEL,
                max_tokens=1024,
                messages=[system] + history,
                tools=GROQ_TOOLS,
            )
        except APIError as e:
            history.pop()
            return f"Sorry, the AI service is not available right now ({e.__class__.__name__})."

        msg = response.choices[0].message

        # 2. If no tool is needed, this is the final response
        if not msg.tool_calls:
            history.append({"role": "assistant", "content": msg.content or ""})
            return msg.content or ""

        # 3. Otherwise, execute the tools requested by the model and return their results
        history.append(
            {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    }
                    for tc in msg.tool_calls
                ],
            }
        )
        for tc in msg.tool_calls:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            result = tools.run_tool(tc.function.name, args, session)
            print(f"   [tool] {tc.function.name}({json.dumps(args)}) -> {result[:80]}")
            history.append({"role": "tool", "tool_call_id": tc.id, "content": result})

    return "Sorry, I could not complete this request."


def main():
    database.init_db()
    conn = database.get_connection()
    count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    conn.close()
    if count == 0:
        raise SystemExit("Database is empty. Run this first:  py import_data.py")

    print(f"=== {config.UNIVERSITY_NAME} Student Helpdesk ===")
    session = None
    while session is None:
        student_id = input("Student ID (e.g., S001): ").strip()
        session = database.get_student(student_id)
        if session is None:
            print("This ID does not exist in the database. Please try again.")

    print(f"\nWelcome, {session['name']}. Type 'exit' to close.\n")
    history = []
    while True:
        text = input("You: ").strip()
        if text.lower() in ("exit", "quit"):
            break
        if not text:
            continue
        print("Agent:", run_agent(text, history, session), "\n")


if __name__ == "__main__":
    main()