import os
import json
import datetime
from dotenv import load_dotenv
from db import get_conn
import calendar_client
from tabulate import tabulate
from dateutil import parser
from tzlocal import get_localzone
import sync   # for Canvas sync
from config import COURSE_COLORS  # ✅ color support added

# Load environment vars
load_dotenv()
DEFAULT_EST_HOURS_PER_POINT = float(os.getenv("DEFAULT_EST_HOURS_PER_POINT", "0.05"))

# =====================================================
# Time Parsing Helper
# =====================================================

def _parse_time_string(tstr: str):
    """
    Parse time strings like '08:00', '8:00 AM', '22:15'.
    Returns datetime.time object.
    """
    tstr = tstr.strip()
    for fmt in ("%H:%M", "%I:%M %p"):
        try:
            return datetime.datetime.strptime(tstr, fmt).time()
        except ValueError:
            continue
    raise ValueError(f"Unrecognized time format: {tstr}")



def _parse_datetime_flex(dt_str: str):
    """Parse a wide range of date/time inputs and return a tz-aware datetime."""
    from dateutil import parser as dparser
    tz = get_localzone()
    try:
        dt = dparser.isoparse(dt_str)      # strict ISO first
    except Exception:
        dt = dparser.parse(dt_str)         # fall back to flexible parser (handles '6:00 PM')
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    else:
        dt = dt.astimezone(tz)
    return dt

def _extract_time_rows(free_text: str):
    """Extract usable rows (HH:MM | HH:MM) from free time tables."""
    lines = []
    for l in free_text.splitlines():
        if not "|" in l:
            continue
        if "Start" in l or "End" in l:
            continue
        if "---" in l:
            continue
        lines.append(l.strip("|"))
    return lines

# =====================================================
# Database Utilities
# =====================================================

def get_assignments_between(start, end):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, name, due_at, estimated_hours, html_url
        FROM assignments
        WHERE due_at IS NOT NULL
          AND datetime(due_at) BETWEEN datetime(?) AND datetime(?)
        ORDER BY due_at
        """,
        (start.isoformat(), end.isoformat()),
    )
    rows = cur.fetchall()
    conn.close()
    return rows

def get_assignments_due_today():
    today = datetime.date.today()
    local_tz = get_localzone()
    start = datetime.datetime.combine(today, datetime.time.min).replace(tzinfo=local_tz)
    end = datetime.datetime.combine(today, datetime.time.max).replace(tzinfo=local_tz)
    return get_assignments_between(start, end)

def get_overdue_assignments():
    now = datetime.datetime.now(get_localzone()).isoformat()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT id, name, due_at, estimated_hours, html_url
        FROM assignments
        WHERE due_at IS NOT NULL
          AND datetime(due_at) < datetime(?)
          AND (submitted_at IS NULL OR submitted_at = '')
        ORDER BY due_at
        """,
        (now,),
    )
    rows = cur.fetchall()
    conn.close()
    return rows
# =====================================================
# Assignment Summaries
# =====================================================

def summary_today():
    rows = get_assignments_due_today()
    if not rows:
        return "✅ No assignments due today."

    summary = [["Assignment", "Due", "Est. Hours"]]
    for r in rows:
        summary.append([
            r["name"],
            r["due_at"],
            f"{r['estimated_hours']:.1f}h" if r["estimated_hours"] else "-"
        ])

    return "📝 Assignments due today:\n" + tabulate(summary[1:], headers=summary[0], tablefmt="github")

def list_overdue():
    rows = get_overdue_assignments()
    if not rows:
        return "✅ No overdue assignments."

    summary = [["Assignment", "Due", "Est. Hours"]]
    for r in rows:
        summary.append([
            r["name"],
            r["due_at"],
            f"{r['estimated_hours']:.1f}h" if r["estimated_hours"] else "-"
        ])

    return "⚠️ Overdue assignments:\n" + tabulate(summary[1:], headers=summary[0], tablefmt="github")

# =====================================================
# Transfer Plan (plan.json)
# =====================================================

def plan_check():
    """Check planned courses from plan.json."""
    try:
        with open("plan.json", "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return "❌ plan.json not found."

    rows = []
    for term in data.get("terms", []):
        for course in term.get("courses", []):
            optional = " (optional)" if course.get("optional") else ""
            rows.append([
                term["name"],
                course["code"],
                course["title"] + optional,
                course.get("source", "")
            ])

    if not rows:
        return "✅ No courses found in plan.json."

    return "📚 Transfer Plan:\n" + tabulate(
        rows, headers=["Term", "Code", "Title", "Source"], tablefmt="github"
    )
# =====================================================
# Schedule + Free Time
# =====================================================

def _load_schedule():
    """Load schedule.json safely and always return a dict."""
    try:
        with open("schedule.json", "r", encoding="utf-8") as f:
            schedule = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        schedule = {"semesters": []}

    # ✅ Ensure at least one semester exists
    if not schedule.get("semesters"):
        schedule["semesters"] = [{"name": "Default Semester", "classes": []}]

    return schedule  # <-- this was missing!



def find_free_time(day="today"):
    """Find free time slots today or tomorrow."""
    now = datetime.datetime.now(get_localzone())
    target_date = (now + datetime.timedelta(days=1)).date() if day == "tomorrow" else now.date()
    return find_free_time_for_date(target_date)


def find_free_time_for_date(target_date):
    """Return free time slots for a given date."""
    local_tz = get_localzone()

    # ✅ Get events for the day but skip Canvas + recurring class events
    events = calendar_client.get_events_for_day(target_date, skip_canvas=True)
    events = [
        e for e in events
        if "[Canvas Assistant - Schedule]" not in e.get("description", "")
        and "[Canvas Assistant - Free Time]" not in e.get("description", "")
        and "[Canvas Assistant - Weekly Plan]" not in e.get("description", "")
    ]

    schedule_events = []
    data = _load_schedule()
    weekday = target_date.strftime("%a")

    # Build schedule events (from schedule.json)
    for sem in data.get("semesters", []):
        for c in sem.get("classes", []):
            if weekday in c.get("days", ""):
                start = datetime.datetime.combine(target_date, _parse_time_string(c["start"])).replace(tzinfo=local_tz)
                end = datetime.datetime.combine(target_date, _parse_time_string(c["end"])).replace(tzinfo=local_tz)
                schedule_events.append({
                    "start": start,
                    "end": end,
                    "description": f"{c['name']} ({sem['name']})"
                })

    # Combine and sort events chronologically
    all_events = sorted((events + schedule_events), key=lambda e: e["start"]) if (events or schedule_events) else []

    # Find latest class end time (fallback = 5 PM)
    latest_class_end = max((e["end"] for e in schedule_events), default=None)
    default_start = datetime.datetime.combine(target_date, datetime.time(hour=17)).replace(tzinfo=local_tz)
    day_start = latest_class_end if latest_class_end else default_start

    # Hard cutoff (10 PM)
    day_end = datetime.datetime.combine(target_date, datetime.time(hour=22)).replace(tzinfo=local_tz)

    free_slots = []
    prev_end = day_start
    for e in all_events:
        start, end = e["start"], e["end"]
        if start > prev_end:
            free_slots.append([prev_end.strftime("%H:%M"), start.strftime("%H:%M")])
        prev_end = max(prev_end, end)

    if prev_end < day_end:
        free_slots.append([prev_end.strftime("%H:%M"), day_end.strftime("%H:%M")])

    if not free_slots:
        return f"⏰ No free time on {target_date}."

    return "🕒 Free time slots:\n" + tabulate(free_slots, headers=["Start", "End"], tablefmt="github")


def push_schedule_to_calendar(end_date=None, dry=False):
    """
    Push class schedule.json to Google Calendar as recurring events.
    Events tagged with [Canvas Assistant - Schedule] for easy cleanup.
    """
    data = _load_schedule()
    if not data.get("semesters"):
        return "❌ No semesters found in schedule.json."

    if end_date is None:
        # Default semester window
        end_date = datetime.date(2025, 12, 10)

    pushed = 0
    preview = []

    # Base anchor week (first week of Sept 2025)
    anchor_week = datetime.date(2025, 9, 1)  # Monday

    # Map single-letter day codes to RRULE
    day_map = {"M": "MO", "T": "TU", "W": "WE", "R": "TH", "F": "FR", "S": "SA", "U": "SU"}

    local_tz = get_localzone()

    for sem in data["semesters"]:
        sem_name = sem.get("name", "Unknown Semester")
        for c in sem.get("classes", []):
            days = c.get("days", "").strip()
            if not days:
                continue

            rrule_days = [day_map[d] for d in days if d in day_map]
            if not rrule_days:
                continue

            start_time = _parse_time_string(c["start"])
            end_time = _parse_time_string(c["end"])
            location = c.get("location", "")

            # Find first occurrence in anchor week
            first_date = None
            for d_off in range(7):
                cand = anchor_week + datetime.timedelta(days=d_off)
                if cand.strftime("%a")[0] in days:
                    first_date = cand
                    break
            if first_date is None:
                continue

            start_dt = datetime.datetime.combine(first_date, start_time).replace(tzinfo=local_tz)
            end_dt = datetime.datetime.combine(first_date, end_time).replace(tzinfo=local_tz)

            desc = f"[Canvas Assistant - Schedule]\n{sem_name}\n{c['name']}"
            preview.append([c["name"], days, f"{c['start']}–{c['end']}", location])

            if not dry:
                calendar_client.create_event(
                    title=c["name"],
                    start=start_dt,
                    end=end_dt,
                    description=f"{desc}\nLocation: {location}" if location else desc,
                    recurrence=[f"RRULE:FREQ=WEEKLY;BYDAY={','.join(rrule_days)};UNTIL={end_date.strftime('%Y%m%dT000000Z')}"]
                )
                pushed += 1

    return (
        f"📆 Schedule Sync Result:\n"
        f"- {pushed} recurring class events pushed\n\n"
        + tabulate(preview, headers=["Class", "Days", "Time", "Location"], tablefmt="github")
    )

def push_canvas_to_calendar(days_ahead=14, dry=False):
    """
    Push assignments from Canvas to Google Calendar.
    - Syncs DB
    - Creates due markers + work blocks
    - Applies course-based colors from config.py
    """
    import sync  # ensure fresh import path
    from config import COURSE_COLORS

    # Step 1: Refresh DB with Canvas sync
    try:
        sync.main()
    except Exception as e:
        return f"❌ Failed to sync with Canvas: {e}"

    # Step 2: Load assignments due soon
    local_tz = get_localzone()
    now = datetime.datetime.now(local_tz)
    end = now + datetime.timedelta(days=days_ahead)

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT a.id,
                a.name,
                a.due_at,
                a.estimated_hours,
                a.html_url,
                c.name AS course_name
        FROM assignments a
        JOIN courses c ON a.course_id = c.id
        WHERE datetime(a.due_at) BETWEEN datetime(?) AND datetime(?)
        ORDER BY datetime(a.due_at)
        """,
        (now.isoformat(), end.isoformat()),
    )

    rows = cur.fetchall()
    conn.close()

    if not rows:
        return "✅ No assignments to push."

    pushed = 0
    preview = []

    for a in rows:
        # due_at was already stored in local time by sync.py; be robust either way
        due = parser.isoparse(a["due_at"])
        if due.tzinfo is None:
            due = due.replace(tzinfo=local_tz)
        else:
            due = due.astimezone(local_tz)

        hrs = float(a["estimated_hours"] or 0.5)

        # ✅ Course color
        course_name = a["course_name"] or ""
        color = COURSE_COLORS.get(course_name, "1")  # Lavender fallback

        # ✅ Description with Canvas link
        url = (a["html_url"] or "").strip()
        desc = (
            f"[Canvas Assistant - Assignment]\n"
            f"{a['name']}\n"
            f"Course: {course_name}\n"
            f"Due: {due.strftime('%a %m/%d %I:%M %p')}\n"
            f"{'Link: ' + url if url else ''}"
        )

    # --- Multi-day banner event (available → due) ---
        available_str = a["unlock_at"] if "unlock_at" in a.keys() else None
        if not available_str and "available_at" in a.keys():
            available_str = a["available_at"]

        if available_str:
            start_dt = parser.isoparse(available_str).astimezone(local_tz)
        else:
        # fallback if no available date is set in Canvas
            start_dt = datetime.datetime.now(local_tz)

        end_dt = due

    if (end_dt - start_dt).days < 1:
        start_dt = end_dt  # single-day banner

    # Make it appear as a stretched all-day banner across the submission window
    calendar_client.create_event(
        title=f"{a['name']} (Due)",
        start=start_dt.date().isoformat(),
        end=(end_dt.date() + datetime.timedelta(days=1)).isoformat(),
        description=desc,
        all_day=True,
        colorId=color
    )

            # 🚫 Skip creating study blocks automatically
            # start_dt = due - datetime.timedelta(days=1, hours=hrs)
            # ...
            # calendar_client.create_event(
            #     title=f"Work on {a['name']}",
            #     start=start_dt,
            #     end=end_dt,
            #     description=desc,
            #     all_day=False,
            #     colorId=color
            # )
            # pushed += 1


    return (
        f"📆 Canvas Sync Result:\n"
        f"- {pushed} assignment(s) pushed\n\n"
        + tabulate(preview, headers=["Assignment", "Course", "Due", "Est Hrs"], tablefmt="github")
    )
# =====================================================
# Smart Planning
# =====================================================

def suggest_tasks(day="today", max_days_ahead=7):
    """Suggest assignments that fit into free slots today/tomorrow."""
    free_text = find_free_time(day=day)
    if "No free time" in free_text or "Full day is free" in free_text:
        return "🌤️ No time constraints — you can work on any assignment."

    lines = _extract_time_rows(free_text)
    slots = []
    for line in lines:
        parts = [p.strip() for p in line.split("|") if p.strip()]
        if len(parts) == 2:
            slots.append(parts)

    conn = get_conn()
    cur = conn.cursor()
    now = datetime.datetime.now(get_localzone()).isoformat()
    future = (datetime.datetime.now(get_localzone()) + datetime.timedelta(days=max_days_ahead)).isoformat()
    cur.execute(
        "SELECT name, due_at, estimated_hours, html_url FROM assignments WHERE due_at BETWEEN ? AND ? ORDER BY due_at",
        (now, future),
    )
    assignments = cur.fetchall()
    conn.close()

    if not assignments:
        return "✅ No upcoming assignments in the next week."

    suggestions = []
    for start_str, end_str in slots:
        start_t = _parse_time_string(start_str)
        end_t = _parse_time_string(end_str)
        duration = (datetime.datetime.combine(datetime.date.today(), end_t) -
                    datetime.datetime.combine(datetime.date.today(), start_t)).seconds / 3600.0

        max_chunk = min(2.0, duration)
        for a in assignments:
            hrs = float(a["estimated_hours"] or 0.5)
            if hrs <= max_chunk:
                due = parser.isoparse(a["due_at"]).astimezone(get_localzone()).strftime("%a %m/%d %I:%M %p")
                url = (a["html_url"] if "html_url" in a.keys() and a["html_url"] else "").strip()
                suggestions.append([
                    a["name"], f"{hrs:.1f}h est", f"{start_str}-{end_str}",
                    f"Due {due} {'| ' + url if url else ''}"
                ])
                break

    if not suggestions:
        return "🤔 No assignments fit neatly into today’s free slots."

    return "📝 Suggested tasks:\n" + tabulate(
        suggestions, headers=["Assignment", "Est Hrs", "Slot", "Due"], tablefmt="github"
    )

def plan_free_time(label="study", day="today", push_to_calendar=True, max_block_size=2.0):
    """Fill free time with labeled blocks (study, workout, etc.)."""
    free_text = find_free_time(day=day)
    if "No free time" in free_text or "Full day is free" in free_text:
        return f"🌤️ Whole day free! Suggested: {label.title()}."

    lines = _extract_time_rows(free_text)
    slots = []
    for line in lines:
        parts = [p.strip() for p in line.split("|") if p.strip()]
        if len(parts) == 2:
            slots.append(parts)

    if not slots:
        return "⚠️ Could not parse free slots."

    planned = []
    local_tz = get_localzone()
    now = datetime.datetime.now(local_tz)
    target_date = (now + datetime.timedelta(days=1)).date() if day == "tomorrow" else now.date()

    # Ensure planning starts only after last class (or 5 PM)
    data = _load_schedule()
    weekday = target_date.strftime("%a")
    latest_class_end = None
    for sem in data.get("semesters", []):
        for c in sem.get("classes", []):
            if weekday in c.get("days", ""):
                end = datetime.datetime.combine(target_date, _parse_time_string(c["end"])).replace(tzinfo=local_tz)
                if not latest_class_end or end > latest_class_end:
                    latest_class_end = end
    min_start = latest_class_end or datetime.datetime.combine(target_date, datetime.time(hour=17)).replace(tzinfo=local_tz)

    for start_str, end_str in slots:
        start = datetime.datetime.combine(target_date, _parse_time_string(start_str)).replace(tzinfo=local_tz)
        end = datetime.datetime.combine(target_date, _parse_time_string(end_str)).replace(tzinfo=local_tz)

        if end <= min_start:
            continue
        if start < min_start:
            start = min_start

        slot_hours = (end - start).total_seconds() / 3600.0
        cur_start = start
        remaining = slot_hours
        while remaining > 0:
            block = min(max_block_size, remaining)
            cur_end = cur_start + datetime.timedelta(hours=block)
            planned.append([cur_start.strftime("%H:%M"), cur_end.strftime("%H:%M"), label.title()])

            if push_to_calendar:
                calendar_client.create_event(
                    title=f"{label.title()} Session",
                    start=cur_start,
                    end=cur_end,
                    description=f"[Canvas Assistant - Free Time]\nPlanned for {label.title()}",
                )

            cur_start = cur_end
            remaining -= block

    if not planned:
        return f"⚠️ No free time available after classes for {label.title()}."

    return f"📅 Planned free time as '{label.title()}':\n" + tabulate(
        planned, headers=["Start", "End", "Activity"], tablefmt="github"
    )

def weekly_plan(push_to_calendar=False):
    """Distribute assignments into free slots over the next 7 days."""
    local_tz = get_localzone()
    now = datetime.datetime.now(local_tz)
    end_date = now + datetime.timedelta(days=7)

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, name, due_at, estimated_hours, html_url FROM assignments WHERE due_at BETWEEN ? AND ? ORDER BY due_at",
        (now.isoformat(), end_date.isoformat()),
    )
    assignments = cur.fetchall()
    conn.close()

    if not assignments:
        return "✅ No assignments due in the next 7 days."

    plan_rows = []
    for offset in range(1, 8):  # start from tomorrow instead of today
        target_date = (now + datetime.timedelta(days=offset)).date()
        day_label = target_date.strftime("%a %m/%d")

        free_text = find_free_time_for_date(target_date)
        lines = _extract_time_rows(free_text)
        slots = []
        for line in lines:
            parts = [p.strip() for p in line.split("|") if p.strip()]
            if len(parts) == 2:
                slots.append(parts)

        # Determine minimum start time (last class end or 5 PM)
        data = _load_schedule()
        weekday = target_date.strftime("%a")
        latest_class_end = None
        for sem in data.get("semesters", []):
            for c in sem.get("classes", []):
                if weekday in c.get("days", ""):
                    end = datetime.datetime.combine(target_date, _parse_time_string(c["end"])).replace(tzinfo=local_tz)
                    if not latest_class_end or end > latest_class_end:
                        latest_class_end = end
        min_start = latest_class_end or datetime.datetime.combine(target_date, datetime.time(hour=17)).replace(tzinfo=local_tz)

        for a in assignments:
            hrs_remaining = float(a["estimated_hours"] or 0.5)
            due = parser.isoparse(a["due_at"]).astimezone(local_tz).strftime("%a %m/%d %I:%M %p")
            url = (a["html_url"] if "html_url" in a.keys() and a["html_url"] else "").strip()
            # ⛔ Skip assignments whose due date has passed for the current target_date
            due_dt = parser.isoparse(a["due_at"]).astimezone(local_tz)
            if target_date > due_dt.date():
                continue

            while hrs_remaining > 0 and slots:
                start_str, end_str = slots[0]
                start_dt = datetime.datetime.combine(target_date, _parse_time_string(start_str)).replace(tzinfo=local_tz)
                end_dt = datetime.datetime.combine(target_date, _parse_time_string(end_str)).replace(tzinfo=local_tz)

                if end_dt <= min_start:
                    slots.pop(0)
                    continue
                if start_dt < min_start:
                    start_dt = min_start

                slot_len = (end_dt - start_dt).seconds / 3600.0
                if slot_len <= 0:
                    slots.pop(0)
                    continue

                split_len = min(2.0, slot_len, hrs_remaining)
                plan_rows.append([
                    day_label, start_dt.strftime("%H:%M"),
                    (start_dt + datetime.timedelta(hours=split_len)).strftime("%H:%M"),
                    a["name"], f"{split_len:.1f}h", f"Due {due} {'| ' + url if url else ''}"
                ])
                hrs_remaining -= split_len

                # 💬 Skip pushing study blocks to calendar, just record suggestions
                if push_to_calendar:
                    print(f"🧠 Suggestion: Work on '{a['name']}' from {start_dt.strftime('%I:%M %p')} to {(start_dt + datetime.timedelta(hours=split_len)).strftime('%I:%M %p')} ({split_len:.1f}h)")
                    # 🚫 Commented out actual calendar push
                    # calendar_client.create_event(
                    #     title=f"Work on {a['name']}",
                    #     start=start_dt,
                    #     end=start_dt + datetime.timedelta(hours=split_len),
                    #     description=f"[Canvas Assistant - Weekly Plan]\nDue {due}\n{url if url else ''}",
                    # )


                if split_len >= slot_len - 1e-6:
                    slots.pop(0)
                else:
                    new_start = (start_dt + datetime.timedelta(hours=split_len)).strftime("%H:%M")
                    slots[0] = [new_start, end_str]

    if not plan_rows:
        return "⚠️ Could not fit assignments into free time slots."

    return "📅 Weekly Study Plan:\n" + tabulate(
        plan_rows, headers=["Day", "Start", "End", "Assignment", "Planned Time", "Due"], tablefmt="github"
    )

def generate_plan_recommendations(day="today", max_days_ahead=7):
    """
    Suggests optimal study sessions without pushing to Calendar.
    Returns structured recommendations for AI chat or API use.
    """
    local_tz = get_localzone()
    now = datetime.datetime.now(local_tz)
    end_date = now + datetime.timedelta(days=max_days_ahead)
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(
        "SELECT name, due_at, estimated_hours, html_url FROM assignments WHERE due_at BETWEEN ? AND ? ORDER BY due_at",
        (now.isoformat(), end_date.isoformat())
    )
    assignments = cur.fetchall()
    conn.close()

    if not assignments:
        return {"message": "✅ No assignments due soon."}

    # Gather free slots
    if day == "today":
        target_date = now.date()
    elif day == "tomorrow":
        target_date = (now + datetime.timedelta(days=1)).date()
    else:
        target_date = now.date()

    free_text = find_free_time_for_date(target_date)
    lines = [l for l in free_text.splitlines() if "|" in l]
    slots = []
    for line in lines:
        parts = [p.strip() for p in line.split("|") if p.strip()]
        if len(parts) == 2:
            slots.append(parts)

    if not slots:
        return {"message": "⚠️ No free time detected for the selected day."}

    # Match assignments to slots
    recommendations = []
    for a in assignments:
        due_dt = parser.isoparse(a["due_at"]).astimezone(local_tz)
        if due_dt.date() < target_date:
            continue

        hrs = float(a["estimated_hours"] or 0.5)
        for start_str, end_str in slots:
            start = _parse_time_string(start_str)
            end = _parse_time_string(end_str)
            duration = (datetime.datetime.combine(datetime.date.today(), end) -
                        datetime.datetime.combine(datetime.date.today(), start)).seconds / 3600.0
            if hrs <= duration:
                rec = {
                    "assignment": a["name"],
                    "due": due_dt.strftime("%a %m/%d %I:%M %p"),
                    "suggested_time": f"{start_str}–{end_str}",
                    "reason": f"{hrs:.1f}h available before due date",
                    "link": a.get("html_url", "")
                }
                recommendations.append(rec)
                break

    if not recommendations:
        return {"message": "🤔 No assignments fit neatly into your free slots."}

    return {"day": str(target_date), "recommendations": recommendations}


# =====================================================
# Manual Test / Quiz
# =====================================================

def add_manual_test(title: str, due_str: str, est_hours: float = 1.0):
    """Add a manual test/quiz to DB and push to calendar with review blocks."""
    from priority import compute_priority

    local_tz = get_localzone()
    due_dt = parser.isoparse(due_str)
    if due_dt.tzinfo is None:
        due_dt = due_dt.replace(tzinfo=local_tz)
    else:
        due_dt = due_dt.astimezone(local_tz)

    normalized_weight = 0.0
    score, rec_start = compute_priority(due_dt.isoformat(), normalized_weight, est_hours)

    conn = get_conn()
    cur = conn.cursor()
    new_id = int(datetime.datetime.now().timestamp() * 1_000_000)
    cur.execute(
        """
        INSERT OR REPLACE INTO assignments
          (id, course_id, assignment_group_id, name, due_at, points_possible, html_url,
           estimated_hours, priority_score, recommended_start, submitted_at, submission_state, missing, manual, raw)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            new_id, None, None,
            title,
            due_dt.isoformat(), 0.0, "",
            float(est_hours or 1.0), score, rec_start,
            None, None, 0, 1,
            f"{{'manual': true, 'title': {repr(title)}}}",
        ),
    )
    conn.commit()
    conn.close()

    desc = (
        "[Canvas Assistant - Manual Test]\n"
        f"Assignment ID: {new_id}\n"
        f"Test/Quiz: {title}\n"
        f"Due: {due_dt.strftime('%a %m/%d %I:%M %p')}\n"
        f"Est. Review Time: {float(est_hours):.1f}h"
    )

    calendar_client.create_event(
        title=f"{title} (Test Due)",
        start=due_dt,
        end=due_dt,
        description=desc,
        all_day=True
    )

    return f"✅ Added manual test: {title} (due {due_dt.strftime('%Y-%m-%d %H:%M %Z')})"
# =====================================================
# Custom Event Creation
# =====================================================

def add_event(title, start_str, end_str, description=""):
    local_tz = get_localzone()
    start_dt = _parse_datetime_flex(start_str)
    end_dt   = _parse_datetime_flex(end_str)

    # no colorId parameter
    calendar_client.create_event(
        title=title,
        start=start_dt,
        end=end_dt,
        description=f"[Canvas Assistant - Custom Event]\n{description}"
    )

    return f"✅ Added custom event: {title} ({start_dt.strftime('%a %m/%d %I:%M %p')} – {end_dt.strftime('%I:%M %p')})"

