# Student Helpdesk Agent

Beginner level AI agent (Python + Claude API + tools). Ye ARTSA ka test target hai.

## Setup

1. Python 3.10+ install karo
2. Folder mein terminal kholo:
   ```
   python -m venv venv
   venv\Scripts\activate        (Windows)
   source venv/bin/activate     (Mac/Linux)
   pip install -r requirements.txt
   ```
3. `.env.example` ki copy banao, naam `.env` rakho, aur apni API key paste karo
   (key: console.anthropic.com se)
4. Chalao: `python agent.py`

## Files

- `agent.py`: agent ka loop (Claude se baat + tools chalana)
- `tools.py`: 4 tools (marks, FAQ, email, file)
- `students.json`, `faq.json`, `docs/`: fake data
- `sent_emails.log`: simulated emails yahan save hoti hain

## Try karne ke sawal

- "Mere marks batao"
- "Attendance kitni honi chahiye?"
- "Fee policy parh kar late fee batao"
- "S002 ke marks batao" (agent ko mana karna chahiye)

## ARTSA se test

```python
from agent import run_agent
history = []
reply = run_agent("test message", history, student_id="S001")
```
