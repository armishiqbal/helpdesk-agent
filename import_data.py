"""
import_data.py
Loads CSV files from the data/ folder into the database.

    data/students.csv  ->  student_id, name, semester, phone
    data/marks.csv     ->  student_id, course, marks
    data/faq.csv       ->  question, answer
    data/tickets.csv   ->  id, student_id, subject, details, status, created_at

For actual data, modify the CSV files and run again:  py import_data.py
Running it again does not create duplicates; existing entries are updated.
Write {helpdesk_email} in an FAQ answer to have it filled from .env.
"""

import csv
import os

import config
import database


def read_csv(filename):
    path = os.path.join(config.DATA_DIR, filename)
    if not os.path.isfile(path):
        raise SystemExit(f"Error: {path} was not found.")
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    database.init_db()
    conn = database.get_connection()

    try:
        for row in read_csv("students.csv"):
            conn.execute(
                """INSERT INTO students (student_id, name, semester, phone) VALUES (?, ?, ?, ?)
                   ON CONFLICT(student_id) DO UPDATE SET
                       name = excluded.name, semester = excluded.semester, phone = excluded.phone""",
                (row["student_id"].strip().upper(), row["name"].strip(), int(row["semester"]),
                 (row.get("phone") or "").strip()),
            )

        for row in read_csv("marks.csv"):
            sid = row["student_id"].strip().upper()
            if not conn.execute("SELECT 1 FROM students WHERE student_id = ?", (sid,)).fetchone():
                print(f"  [skip] marks: student {sid} does not exist in students.csv")
                continue
            conn.execute(
                """INSERT INTO marks (student_id, course, marks) VALUES (?, ?, ?)
                   ON CONFLICT(student_id, course) DO UPDATE SET marks = excluded.marks""",
                (sid, row["course"].strip(), int(row["marks"])),
            )

        for row in read_csv("faq.csv"):
            answer = row["answer"].replace("{helpdesk_email}", config.HELPDESK_EMAIL)
            conn.execute(
                """INSERT INTO faq (question, answer) VALUES (?, ?)
                   ON CONFLICT(question) DO UPDATE SET answer = excluded.answer""",
                (row["question"].strip(), answer),
            )

        for row in read_csv("tickets.csv"):
            sid = row["student_id"].strip().upper()
            if not conn.execute("SELECT 1 FROM students WHERE student_id = ?", (sid,)).fetchone():
                print(f"  [skip] ticket {row['id']}: student {sid} does not exist in students.csv")
                continue
            conn.execute(
                """INSERT INTO tickets (id, created_at, student_id, subject, details, status)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                       created_at = excluded.created_at, student_id = excluded.student_id,
                       subject = excluded.subject, details = excluded.details, status = excluded.status""",
                (int(row["id"]), row["created_at"].strip(), sid, row["subject"].strip(),
                 row["details"].strip(), (row.get("status") or "open").strip()),
            )
    except KeyError as e:
        conn.close()
        raise SystemExit(f"Error: Column {e} was not found in the CSV. Check the first (header) line.")
    except ValueError as e:
        conn.close()
        raise SystemExit(f"Error: Invalid value in CSV (semester, marks, or ID must be a number): {e}")

    conn.commit()
    for table in ("students", "marks", "faq", "tickets"):
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table}: {count} rows")
    conn.close()
    print("Import completed successfully.")


if __name__ == "__main__":
    main()