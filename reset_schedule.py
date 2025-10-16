import calendar_client

def reset_schedule():
    print("🧹 Cleaning up schedule events...")
    events = calendar_client.find_tagged_events()
    deleted = 0
    for e in events:
        desc = e.get("description", "")
        if "[Canvas Assistant - Schedule]" in desc:
            try:
                calendar_client.delete_event(e["id"])
                deleted += 1
            except Exception as err:
                print(f"❌ Failed to delete event {e.get('summary')}: {err}")
    print(f"🗑 Deleted {deleted} schedule event(s).")

if __name__ == "__main__":
    reset_schedule()
