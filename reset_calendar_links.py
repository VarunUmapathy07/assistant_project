import calendar_client
from assistant import push_canvas_to_calendar

def reset_calendar_links():
    """
    Delete all old Canvas Assistant events and re-push with proper course names + links.
    """
    print("🧹 Cleaning up old Canvas Assistant events...")

    events = calendar_client.find_tagged_events()
    deleted = 0
    for e in events:
        desc = e.get("description", "")
        if "[Canvas Assistant]" in desc:
            try:
                calendar_client.delete_event(e["id"])
                deleted += 1
            except Exception as err:
                print(f"❌ Failed to delete event {e.get('summary')}: {err}")

    print(f"🗑 Deleted {deleted} old Canvas Assistant events.")

    print("📆 Re-pushing assignments to Calendar with updated format...")
    result = push_canvas_to_calendar(days_ahead=14, dry=False)
    print(result)

if __name__ == "__main__":
    reset_calendar_links()
