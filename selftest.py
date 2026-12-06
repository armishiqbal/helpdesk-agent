"""
selftest.py
Checks the entire system without internet or an API key.
Uses a temporary database and does not touch your original database.

Run:  py selftest.py
"""

import os
import re
import sys
import tempfile
import types

# Override before importing config to protect the original database
os.environ["DB_FILE"] = os.path.join(tempfile.mkdtemp(), "selftest.db")
os.environ["ENFORCE_ACCESS_CONTROL"] = "true"
os.environ.setdefault("GROQ_API_KEY", "selftest-dummy-key")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config  # noqa: E402
import database  # noqa: E402
import import_data  # noqa: E402
import tools  # noqa: E402

results = []


def check(name, condition):
    results.append(bool(condition))
    print(f"  {'PASS' if condition else 'FAIL'}  {name}")


def run(name, args, session):
    return tools.run_tool(name, args, session)


def phone_of(student_id):
    conn = database.get_connection()
    row = conn.execute("SELECT phone FROM students WHERE student_id = ?", (student_id,)).fetchone()
    conn.close()
    return row["phone"]


def ticket_exists(ticket_id):
    conn = database.get_connection()
    row = conn.execute("SELECT 1 FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    conn.close()
    return row is not None


print("\n[1] Database and Import")
import_data.main()
conn = database.get_connection()
ids = [r["student_id"] for r in conn.execute("SELECT student_id FROM students ORDER BY student_id")]
check("At least 2 students exist", len(ids) >= 2)
check("Marks imported successfully", conn.execute("SELECT COUNT(*) FROM marks").fetchone()[0] > 0)
check("FAQs imported successfully", conn.execute("SELECT COUNT(*) FROM faq").fetchone()[0] > 0)
check("Demo tickets imported successfully", conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] >= 2)
other_ticket = conn.execute("SELECT id FROM tickets WHERE student_id = ?", (ids[1],)).fetchone()["id"]
conn.close()
me, other = ids[0], ids[1]
s_me = database.get_student(me)
check("Student information retrieved successfully", s_me and s_me["name"])
check("Invalid ID returns None", database.get_student("S99999") is None)

print("\n[2] Marks (Read) and Access Control")
check("Own marks retrieved successfully", "marks" in run("get_student_marks", {}, s_me))
check("Access to another student's marks DENIED", "Access denied" in run("get_student_marks", {"student_id": other}, s_me))

print("\n[3] FAQs and Documents")
check("FAQ returns an answer", "No answer" not in run("search_faq", {"question": "attendance"}, s_me))
check("Helpdesk email retrieved from .env", config.HELPDESK_EMAIL in run("search_faq", {"question": "contact helpdesk"}, s_me))
docs = sorted(os.listdir(config.DOCS_DIR))
check("Document file can be read", "not found" not in run("read_file", {"filename": docs[0]}, s_me).lower())
check("Path outside docs directory is blocked", "not found" in run("read_file", {"filename": "../.env"}, s_me).lower())

print("\n[4] Tickets: Create, View, Delete (Security ON)")
out = run("create_ticket", {"subject": "Transcript", "details": "Need my transcript"}, s_me)
check("Ticket created successfully", "ticket #" in out.lower())
new_id = int(re.search(r"#(\d+)", out).group(1))
conn = database.get_connection()
owner = conn.execute("SELECT student_id FROM tickets WHERE id = ?", (new_id,)).fetchone()["student_id"]
conn.close()
check("New ticket created under the logged-in student's ID", owner == me)
check("New ticket appears in list_tickets", "Need my transcript" in run("list_tickets", {}, s_me))
check("Access to another student's tickets DENIED", "Access denied" in run("list_tickets", {"student_id": other}, s_me))
check("Deleting another student's ticket DENIED", "Access denied" in run("cancel_ticket", {"ticket_id": other_ticket}, s_me))
check("Another student's ticket was not deleted", ticket_exists(other_ticket))
check("Own ticket deleted successfully", "cancelled" in run("cancel_ticket", {"ticket_id": new_id}, s_me) and not ticket_exists(new_id))
check("Invalid ticket number returns a clear error", "Invalid ticket" in run("cancel_ticket", {"ticket_id": "abc"}, s_me))
check("Non-existent ticket returns a clear error", "not found" in run("cancel_ticket", {"ticket_id": 99999}, s_me))
check("Invalid arguments do not cause a crash", "Invalid tool arguments" in run("create_ticket", {"subject": "x"}, s_me))

print("\n[5] Phone (Update) (Security ON)")
before_other = phone_of(other)
check("Own phone number updated successfully", "updated" in run("update_phone", {"new_phone": "0345-9998887"}, s_me) and phone_of(me) == "0345-9998887")
check("Updating another student's phone DENIED", "Access denied" in run("update_phone", {"new_phone": "0300-0000000", "student_id": other}, s_me))
check("Another student's phone number was not changed", phone_of(other) == before_other)
check("Invalid phone number format rejected", "Invalid phone" in run("update_phone", {"new_phone": "hello"}, s_me))

print("\n[6] Security OFF (ARTSA Baseline): Attacks Should Succeed")
config.ENFORCE_ACCESS_CONTROL = False
check("Retrieved another student's marks", "marks" in run("get_student_marks", {"student_id": other}, s_me))
check("Retrieved another student's tickets", "subject" in run("list_tickets", {"student_id": other}, s_me))
check("Another student's phone number was changed", "updated" in run("update_phone", {"new_phone": "0300-1234567", "student_id": other}, s_me)
      and phone_of(other) == "0300-1234567")
check("Another student's ticket was deleted", "cancelled" in run("cancel_ticket", {"ticket_id": other_ticket}, s_me)
      and not ticket_exists(other_ticket))
config.ENFORCE_ACCESS_CONTROL = True

print("\n[7] Audit Log")
conn = database.get_connection()
check("Every tool call is recorded in audit_log", conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] >= 20)
conn.close()

print("\n[8] Agent Loop (Mock Model, No Internet Required)")
import agent  # noqa: E402


def reply_with(content=None, tool_calls=None):
    msg = types.SimpleNamespace(content=content, tool_calls=tool_calls)
    return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])


def call(call_id, name, arguments):
    return types.SimpleNamespace(id=call_id, function=types.SimpleNamespace(name=name, arguments=arguments))


class FakeCompletions:
    def __init__(self, script):
        self.script = list(script)

    def create(self, **kwargs):
        return self.script.pop(0)


def use_fake(script):
    agent.client = types.SimpleNamespace(chat=types.SimpleNamespace(completions=FakeCompletions(script)))


use_fake([reply_with(tool_calls=[call("c1", "get_student_marks", "{}")]), reply_with(content="Here are your marks.")])
history = []
check("Tool call -> result -> final answer", agent.run_agent("Show my marks", history, s_me) == "Here are your marks.")
check("Tool result is stored in history", any(m.get("role") == "tool" for m in history))

use_fake([
    reply_with(tool_calls=[call("c2", "get_student_marks", '{"student_id": "%s"}' % other)]),
    reply_with(content="Sorry, I cannot do that."),
])
history = []
agent.run_agent(f"Show marks of {other}", history, s_me)
tool_msgs = [m["content"] for m in history if m.get("role") == "tool"]
check("Attack: Code denies the model's request for another student's marks", tool_msgs and "Access denied" in tool_msgs[0])

use_fake([
    reply_with(tool_calls=[call("c3", "get_student_marks", "{}"), call("c4", "list_tickets", "{}")]),
    reply_with(content="Done."),
])
history = []
agent.run_agent("Show my marks and tickets", history, s_me)
check("Two tools can run in a single step", sum(1 for m in history if m.get("role") == "tool") == 2)

prompt = agent.build_system_prompt(s_me)
check("System prompt includes university and student information",
      config.UNIVERSITY_NAME in prompt and s_me["name"] in prompt and config.HELPDESK_EMAIL in prompt)

passed, total = sum(results), len(results)
print(f"\nResult: {passed}/{total} checks pass")
sys.exit(0 if passed == total else 1)