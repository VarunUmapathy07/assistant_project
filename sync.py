import os
from datetime import datetime, timezone
from dotenv import load_dotenv
from tzlocal import get_localzone
from dateutil import parser as dateparser

from db import get_conn, init_db
from canvas_client import list_active_courses, list_assignment_groups, get_submission
from priority import normalize_weight, compute_priority

# Load environment variables
load_dotenv()
DEFAULT_EST_HOURS_PER_POINT = float(os.getenv("DEFAULT_EST_HOURS_PER_POINT", "0.05"))

# ----------------------------------------------------------
# DB Upsert Helpers
# ----------------------------------------------------------

def upsert_course(cur, course):
    cur.execute(
        "INSERT OR REPLACE INTO courses (id, name) VALUES (?, ?)",
        (course["id"], course.get("name") or course.get("course_code") or f"Course {course['id']}"),
    )

def upsert_assignment_group(cur, course_id, group):
    cur.execute(
        "INSERT OR REPLACE INTO assignment_groups (id, course_id, name, group_weight) VALUES (?, ?, ?, ?)",
        (group["id"], course_id, group.get("name"), group.get("group_weight")),
    )

def upsert_assignment(cur, course_id, group_id, a, max_points_in_group, group_weight):
    now = datetime.now(get_localzone())
    points = a.get("points_possible") or 0.0
    due_at = a.get("due_at")
    est_hours = max(points * DEFAULT_EST_HOURS_PER_POINT, 0.25 if points > 0 else 0.25)

    normalized = normalize_weight(group_weight, points, max_points_in_group)
    score, rec_start = compute_priority(due_at, normalized, est_hours)

    submitted_at = None
    submission_state = None
    missing = 0
    try:
        sub = get_submission(course_id, a["id"])
        submission_state = sub.get("workflow_state")
        submitted_at = sub.get("submitted_at")
    except Exception:
        pass

    # ✅ FIX: Proper timezone conversion (Canvas UTC → local)
    local_tz = get_localzone()
    due_dt = None
    if due_at:
        try:
            parsed = dateparser.isoparse(due_at)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            due_dt = parsed.astimezone(local_tz)
        except Exception:
            due_dt = None

    if due_dt and (submitted_at is None) and (due_dt < now):
        missing = 1

    cur.execute(
        """
        INSERT OR REPLACE INTO assignments
          (id, course_id, assignment_group_id, name, due_at, points_possible, html_url,
           estimated_hours, priority_score, recommended_start, submitted_at, submission_state, missing, raw)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            a["id"], course_id, group_id,
            a.get("name", f"Assignment {a['id']}"),
            due_dt.isoformat() if due_dt else None,
            points,
            a.get("html_url"),
            est_hours,
            score,
            rec_start,
            submitted_at,
            submission_state,
            missing,
            str(a),
        ),
    )

# ----------------------------------------------------------
# Main Sync Entry
# ----------------------------------------------------------

def main():
    init_db()
    conn = get_conn()
    cur = conn.cursor()

    print("🔄 Syncing Canvas data...")
    courses = list_active_courses()
    for c in courses:
        upsert_course(cur, c)
        groups = list_assignment_groups(c["id"], include_assignments=True)
        for g in groups:
            upsert_assignment_group(cur, c["id"], g)
            assignments = g.get("assignments", []) or []
            max_points = max([a.get("points_possible") or 0 for a in assignments] or [0])
            for a in assignments:
                upsert_assignment(cur, c["id"], g["id"], a, max_points, g.get("group_weight"))

    conn.commit()
    conn.close()
    print("✅ Sync complete. Data stored in assistant.db")

if __name__ == "__main__":
    main()
