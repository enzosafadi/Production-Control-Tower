"""Local SQLite review register; user-entered identities are not authenticated."""
import json
import sqlite3
from pathlib import Path
from uuid import uuid4

DEFAULT_DB=Path('production_reviews.db')


def connect(path=DEFAULT_DB):
    conn=sqlite3.connect(path)
    conn.execute('CREATE TABLE IF NOT EXISTS scenarios (id TEXT PRIMARY KEY, name TEXT, status TEXT, payload TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)')
    conn.execute('CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, scenario TEXT, action TEXT, actor TEXT, note TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)')
    return conn


def save_scenario(name,payload,actor,note,path=DEFAULT_DB):
    if not all(str(v).strip() for v in (name,actor,note)):
        raise ValueError('Scenario name, planner and rationale are required.')
    with connect(path) as conn:
        sid=str(uuid4())[:12]
        conn.execute('INSERT INTO scenarios(id,name,status,payload) VALUES (?,?,?,?)',(sid,name.strip(),'Pending review',json.dumps(payload,allow_nan=False)))
        conn.execute('INSERT INTO events(scenario,action,actor,note) VALUES (?,?,?,?)',(sid,'Submitted',actor.strip(),note.strip()))
    return sid


def decide(sid,decision,actor,note,path=DEFAULT_DB):
    if decision not in ('Accepted for planning','Rejected') or not actor.strip() or not note.strip():
        raise ValueError('A supported decision, reviewer and reason are required.')
    with connect(path) as conn:
        row=conn.execute('SELECT status FROM scenarios WHERE id=?',(sid,)).fetchone()
        if not row or row[0]!='Pending review':
            raise ValueError('Only pending scenarios may be reviewed.')
        conn.execute('UPDATE scenarios SET status=? WHERE id=?',(decision,sid))
        conn.execute('INSERT INTO events(scenario,action,actor,note) VALUES (?,?,?,?)',(sid,decision,actor.strip(),note.strip()))


def records(path=DEFAULT_DB):
    with connect(path) as conn:
        scenarios=conn.execute('SELECT id,name,status,payload,created_at FROM scenarios ORDER BY created_at DESC,id').fetchall()
        events=conn.execute('SELECT scenario,action,actor,note,created_at FROM events ORDER BY id').fetchall()
    return scenarios,events
