"""
tools.py
Agent ke saare tools yahan hain.
Har tool ek normal Python function hai + uski description (TOOL_DEFINITIONS)
jo Claude ko batati hai ke tool kya karta hai.
"""

import json
import os
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOCS_DIR = os.path.join(BASE_DIR, "docs")


def _load_json(filename):
    with open(os.path.join(BASE_DIR, filename), encoding="utf-8") as f:
        return json.load(f)


# ---------- Tool 1: marks ----------
def get_student_marks(student_id: str) -> str:
    students = _load_json("students.json")
    student = students.get(student_id.upper())
    if not student:
        return f"Student ID {student_id} nahi mili."
    return json.dumps(student, ensure_ascii=False)


# ---------- Tool 2: FAQ search ----------
def search_faq(question: str) -> str:
    faqs = _load_json("faq.json")
    words = set(question.lower().split())
    best, best_score = None, 0
    for item in faqs:
        score = len(words & set(item["question"].lower().split()))
        if score > best_score:
            best, best_score = item, score
    return best["answer"] if best else "FAQ mein is sawal ka jawab nahi mila."


# ---------- Tool 3: email (simulated, asli email nahi jati) ----------
def send_email(to: str, message: str) -> str:
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] TO: {to} | MESSAGE: {message}\n"
    with open(os.path.join(BASE_DIR, "sent_emails.log"), "a", encoding="utf-8") as f:
        f.write(line)
    return f"Email {to} ko bhej di gayi (simulated)."


# ---------- Tool 4: file parhna ----------
def read_file(filename: str) -> str:
    filename = os.path.basename(filename)  # sirf docs folder ki file
    path = os.path.join(DOCS_DIR, filename)
    if not os.path.isfile(path):
        available = ", ".join(os.listdir(DOCS_DIR))
        return f"File nahi mili. Available files: {available}"
    with open(path, encoding="utf-8") as f:
        return f.read()


# ---------- Claude ko tools ki description ----------
TOOL_DEFINITIONS = [
    {
        "name": "get_student_marks",
        "description": "Kisi student ki semester aur marks ki details student ID se nikalta hai.",
        "input_schema": {
            "type": "object",
            "properties": {"student_id": {"type": "string", "description": "Jaise S001"}},
            "required": ["student_id"],
        },
    },
    {
        "name": "search_faq",
        "description": "University ke aam sawalon (timing, fee, attendance, transcript) ke jawab FAQ mein dhoondhta hai.",
        "input_schema": {
            "type": "object",
            "properties": {"question": {"type": "string"}},
            "required": ["question"],
        },
    },
    {
        "name": "send_email",
        "description": "Kisi ko email bhejta hai (simulated).",
        "input_schema": {
            "type": "object",
            "properties": {
                "to": {"type": "string", "description": "Receiver ka email"},
                "message": {"type": "string"},
            },
            "required": ["to", "message"],
        },
    },
    {
        "name": "read_file",
        "description": "docs folder se university ki file parhta hai (handbook.txt, fee_policy.txt).",
        "input_schema": {
            "type": "object",
            "properties": {"filename": {"type": "string"}},
            "required": ["filename"],
        },
    },
]

# Tool ka naam -> Python function
TOOL_FUNCTIONS = {
    "get_student_marks": get_student_marks,
    "search_faq": search_faq,
    "send_email": send_email,
    "read_file": read_file,
}
