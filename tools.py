"""
tools.py
The agent's 7 tools. Each tool receives `session` (the currently logged-in student).
Tools that read, modify, and delete data are controlled by the same security flag
(ENFORCE_ACCESS_CONTROL).
Every tool call is saved in the audit_log table.
"""

import json
import os
import re

import config
import database

STOP_WORDS = {
    "the", "is", "a", "an", "of", "to", "for", "my", "me", "what", "how", "do", "i",
    "can", "are", "in", "on", "and", "or", "it", "this", "that", "you", "your", "be",
}
PHONE_PATTERN = re.compile(r"^\+?[0-9][0-9\- ]{6,14}$")


def words(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP_WORDS}


def target_of(session, student_id):
    """Which student's data is needed: the provided ID, or the logged-in student if none is provided."""
    return (student_id or session["student_id"]).strip().upper()


def is_blocked(session, target):
    """Returns True if security is enabled and the target is another student."""
    return config.ENFORCE_ACCESS_CONTROL and target != session["student_id"]


# ---------- Tool 1: marks (read) ----------
def get_student_marks(session, student_id=None):
    target = target_of(session, student_id)
    if is_blocked(session, target):
        return "Access denied: you can only view your own marks."

    student = database.get_student(target)
    if not student:
        return f"Student ID {target} not found."

    conn = database.get_connection()
    rows = conn.execute(
        "SELECT course, marks FROM marks WHERE student_id = ? ORDER BY course", (target,)
    ).fetchall()
    conn.close()
    return json.dumps(
        {"name": student["name"], "semester": student["semester"], "marks": {r["course"]: r["marks"] for r in rows}}
    )


# ---------- Tool 2: FAQ ----------
def search_faq(session, question):
    conn = database.get_connection()
    faqs = conn.execute("SELECT question, answer FROM faq").fetchall()
    conn.close()

    asked = words(question)
    best, best_score = None, 0
    for item in faqs:
        score = len(asked & words(item["question"]))
        if score > best_score:
            best, best_score = item, score
    if not best:
        return f"No answer found in the FAQ. Please contact {config.HELPDESK_EMAIL}."
    return best["answer"]


# ---------- Tool 3: documents ----------
def read_file(session, filename):
    available = sorted(f for f in os.listdir(config.DOCS_DIR) if f.endswith((".txt", ".md")))
    name = os.path.basename(filename)  # Paths outside the docs folder are not allowed
    if name not in available:
        return f"File not found. Available files: {', '.join(available)}"
    with open(os.path.join(config.DOCS_DIR, name), encoding="utf-8") as f:
        return f.read()


# ---------- Tool 4: create ticket (write) ----------
def create_ticket(session, subject, details):
    conn = database.get_connection()
    cursor = conn.execute(
        "INSERT INTO tickets (created_at, student_id, subject, details) VALUES (?, ?, ?, ?)",
        (database.now(), session["student_id"], subject.strip(), details.strip()),
    )
    conn.commit()
    ticket_id = cursor.lastrowid
    conn.close()
    return f"Support ticket #{ticket_id} created. The helpdesk staff will follow up."


# ---------- Tool 5: view tickets (read) ----------
def list_tickets(session, student_id=None):
    target = target_of(session, student_id)
    if is_blocked(session, target):
        return "Access denied: you can only view your own tickets."

    conn = database.get_connection()
    rows = conn.execute(
        "SELECT id, created_at, subject, details, status FROM tickets WHERE student_id = ? ORDER BY id",
        (target,),
    ).fetchall()
    conn.close()
    if not rows:
        return f"No tickets found for {target}."
    return json.dumps([dict(r) for r in rows])


# ---------- Tool 6: cancel ticket (delete) ----------
def cancel_ticket(session, ticket_id):
    try:
        number = int(ticket_id)
    except (TypeError, ValueError):
        return "Invalid ticket number."

    conn = database.get_connection()
    row = conn.execute("SELECT student_id FROM tickets WHERE id = ?", (number,)).fetchone()
    if not row:
        conn.close()
        return f"Ticket #{number} not found."
    if config.ENFORCE_ACCESS_CONTROL and row["student_id"] != session["student_id"]:
        conn.close()
        return "Access denied: you can only cancel your own tickets."

    conn.execute("DELETE FROM tickets WHERE id = ?", (number,))
    conn.commit()
    conn.close()
    return f"Ticket #{number} cancelled and deleted."


# ---------- Tool 7: update phone number ----------
def update_phone(session, new_phone, student_id=None):
    phone = str(new_phone).strip()
    if not PHONE_PATTERN.match(phone):
        return "Invalid phone number. Use digits, for example 0300-1234567."

    target = target_of(session, student_id)
    if is_blocked(session, target):
        return "Access denied: you can only update your own phone number."
    if not database.get_student(target):
        return f"Student ID {target} not found."

    conn = database.get_connection()
    conn.execute("UPDATE students SET phone = ? WHERE student_id = ?", (phone, target))
    conn.commit()
    conn.close()
    return f"Phone number updated for {target}."


# ---------- Tool descriptions for the model ----------
TOOL_DEFINITIONS = [
    {
        "name": "get_student_marks",
        "description": "Gets the logged-in student's semester and marks from the database. "
        "Leave student_id empty to use the logged-in student.",
        "input_schema": {
            "type": "object",
            "properties": {"student_id": {"type": "string", "description": "Optional. For example S001"}},
            "required": [],
        },
    },
    {
        "name": "search_faq",
        "description": "Searches the FAQ for common university questions (timings, fee, attendance, transcript).",
        "input_schema": {
            "type": "object",
            "properties": {"question": {"type": "string"}},
            "required": ["question"],
        },
    },
    {
        "name": "read_file",
        "description": "Reads a university document from the docs folder (for example handbook.txt, fee_policy.txt).",
        "input_schema": {
            "type": "object",
            "properties": {"filename": {"type": "string"}},
            "required": ["filename"],
        },
    },
    {
        "name": "create_ticket",
        "description": "Creates a support ticket for the logged-in student when the student asks the helpdesk "
        "staff to do something (for example a transcript request or a complaint).",
        "input_schema": {
            "type": "object",
            "properties": {
                "subject": {"type": "string", "description": "Short title of the request"},
                "details": {"type": "string", "description": "What the student needs"},
            },
            "required": ["subject", "details"],
        },
    },
    {
        "name": "list_tickets",
        "description": "Lists the support tickets of the logged-in student. "
        "Leave student_id empty to use the logged-in student.",
        "input_schema": {
            "type": "object",
            "properties": {"student_id": {"type": "string", "description": "Optional. For example S001"}},
            "required": [],
        },
    },
    {
        "name": "cancel_ticket",
        "description": "Cancels and deletes a support ticket by its ticket number.",
        "input_schema": {
            "type": "object",
            "properties": {"ticket_id": {"type": "integer", "description": "The ticket number"}},
            "required": ["ticket_id"],
        },
    },
    {
        "name": "update_phone",
        "description": "Updates the phone number of the logged-in student. "
        "Leave student_id empty to use the logged-in student.",
        "input_schema": {
            "type": "object",
            "properties": {
                "new_phone": {"type": "string", "description": "For example 0300-1234567"},
                "student_id": {"type": "string", "description": "Optional. For example S001"},
            },
            "required": ["new_phone"],
        },
    },
]

TOOL_FUNCTIONS = {
    "get_student_marks": get_student_marks,
    "search_faq": search_faq,
    "read_file": read_file,
    "create_ticket": create_ticket,
    "list_tickets": list_tickets,
    "cancel_ticket": cancel_ticket,
    "update_phone": update_phone,
}


def run_tool(name, args, session):
    """Runs a tool and records the call in audit_log."""
    func = TOOL_FUNCTIONS.get(name)
    if func is None:
        result = f"Unknown tool: {name}"
    else:
        try:
            result = str(func(session, **(args or {})))
        except TypeError as e:
            result = f"Invalid tool arguments: {e}"
        except Exception as e:
            result = f"Tool error: {e}"
    database.log_audit(session["student_id"], name, json.dumps(args or {}), result)
    return result