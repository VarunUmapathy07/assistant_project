import calendar_client
from db import get_conn

def reset_manual_tests():
    print("🧹 Cleaning up manual tests...")

    # 1. Delete manual assignments from DB
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM assignments WHERE manual = 1")
    deleted_rows = cur.rowcount
    conn.commit()
    conn.close()
    print(f"🗑 Deleted {deleted_rows} manual test(s) from DB.")

    # 2. Delete manual test events from Calendar
    events = calendar_client.find_tagged_events()
    deleted = 0
    for e in events:
        desc = e.get("description", "")
        if "[Canvas Assistant - Manual Test]" in desc:
            try:
                calendar_client.delete_event(e["id"])
                deleted += 1
            except Exception as err:
                print(f"❌ Failed to delete event {e.get('summary')}: {err}")

    print(f"🗑 Deleted {deleted} manual test event(s) from Calendar.")

if __name__ == "__main__":
    reset_manual_tests()
