import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "assistant.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def _safe_alter(cur, sql):
    try:
        cur.execute(sql)
    except Exception:
        # column may already exist – ignore
        pass

def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL
        );
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS assignment_groups (
            id INTEGER PRIMARY KEY,
            course_id INTEGER,
            name TEXT,
            group_weight REAL,
            FOREIGN KEY(course_id) REFERENCES courses(id)
        );
    """)

    # NOTE: include 'manual' in the base schema so fresh DBs have it from the start.
    cur.execute("""
        CREATE TABLE IF NOT EXISTS assignments (
            id INTEGER PRIMARY KEY,
            course_id INTEGER,
            assignment_group_id INTEGER,
            name TEXT,
            due_at TEXT,
            points_possible REAL,
            html_url TEXT,
            estimated_hours REAL,
            priority_score REAL,
            recommended_start TEXT,
            submitted_at TEXT,
            submission_state TEXT,
            missing INTEGER DEFAULT 0,
            manual INTEGER DEFAULT 0,
            raw TEXT,
            calendar_event_pushed INTEGER DEFAULT 0,
            calendar_event_id TEXT,
            FOREIGN KEY(course_id) REFERENCES courses(id),
            FOREIGN KEY(assignment_group_id) REFERENCES assignment_groups(id)
        );
    """)

    # --- lightweight "migrations": add columns if missing ---
    _safe_alter(cur, "ALTER TABLE assignments ADD COLUMN calendar_event_pushed INTEGER DEFAULT 0")
    _safe_alter(cur, "ALTER TABLE assignments ADD COLUMN calendar_event_id TEXT")
    _safe_alter(cur, "ALTER TABLE assignments ADD COLUMN manual INTEGER DEFAULT 0")

    conn.commit()
    conn.close()
