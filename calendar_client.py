import os
from datetime import datetime, timedelta
from tzlocal import get_localzone
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials

SCOPES = ["https://www.googleapis.com/auth/calendar"]

def _get_service():
    if not os.path.exists("token.json"):
        raise RuntimeError("❌ Missing token.json. Run refresh_tokens.py to generate a new token.")
    creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    return build("calendar", "v3", credentials=creds)

def create_event(title, start, end, description="", all_day=False, recurrence=None, colorId=None):
    from datetime import datetime, timedelta, date
    from tzlocal import get_localzone

    service = _get_service()
    calendar_id = "primary"

    # 🕓 Handle timezone differently for all-day vs timed events
    if isinstance(start, str):
        tz = str(get_localzone())  # fallback for date strings
    else:
        tz = str(start.tzinfo) if getattr(start, "tzinfo", None) else str(get_localzone())

    # 🗓 All-day events
    if all_day:
        # 🩹 Fix: handle string or datetime input safely
        if isinstance(start, str):
            try:
                start_date = datetime.fromisoformat(start).date()
            except ValueError:
                start_date = datetime.strptime(start, "%Y-%m-%d").date()
        elif isinstance(start, datetime):
            start_date = start.date()
        elif isinstance(start, date):
            start_date = start
        else:
            raise TypeError(f"Unsupported type for start: {type(start)}")

        end_date = start_date + timedelta(days=1)

        event = {
            "summary": title,
            "description": description + "\n[Canvas Assistant]",
            "start": {"date": start_date.isoformat()},  # no timeZone for all-day events
            "end": {"date": end_date.isoformat()},
        }

    # ⏰ Timed events
    else:
        event = {
            "summary": title,
            "description": description + "\n[Canvas Assistant]",
            "start": {"dateTime": start.isoformat(), "timeZone": tz},
            "end": {"dateTime": end.isoformat(), "timeZone": tz},
        }

    # 🎨 Add optional color
    if colorId:
        event["colorId"] = colorId

    # 🔁 Add recurrence if provided
    if recurrence:
        event["recurrence"] = recurrence

    # ✅ Push to Google Calendar
    return service.events().insert(calendarId=calendar_id, body=event).execute()

def delete_event(event_id):
    service = _get_service()
    return service.events().delete(calendarId="primary", eventId=event_id).execute()

def get_events_for_day(date, skip_canvas=False):
    service = _get_service()
    local_tz = get_localzone()
    start = datetime(date.year, date.month, date.day, 0, 0, tzinfo=local_tz)
    end = start + timedelta(days=1)

    events_result = service.events().list(
        calendarId="primary",
        timeMin=start.isoformat(),
        timeMax=end.isoformat(),
        singleEvents=True,
        orderBy="startTime",
    ).execute()

    events = []
    for e in events_result.get("items", []):
        desc = e.get("description", "")
        if skip_canvas and "[Canvas Assistant" in desc:
            continue

        start_dt = e.get("start", {}).get("dateTime")
        end_dt = e.get("end", {}).get("dateTime")
        if not start_dt or not end_dt:
            continue

        events.append({
            "id": e["id"],
            "summary": e.get("summary", ""),
            "start": datetime.fromisoformat(start_dt),
            "end": datetime.fromisoformat(end_dt),
            "description": desc,
        })

    return events

def find_tagged_events():
    service = _get_service()
    now = datetime.utcnow().isoformat() + "Z"
    events_result = service.events().list(
        calendarId="primary",
        timeMin=now,
        maxResults=2500,
        singleEvents=True,
        orderBy="startTime",
    ).execute()

    return [e for e in events_result.get("items", []) if "[Canvas Assistant" in e.get("description", "")]
