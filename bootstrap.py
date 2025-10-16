"""
Bootstrap script for Canvas Assistant.
Run this to reset your calendar and repopulate it with schedule, assignments, and weekly plan.
"""

import calendar_client
from assistant import (
    push_canvas_to_calendar,
    push_schedule_to_calendar,
    weekly_plan,
)
import main as main_cli


def bootstrap():
    print("🧹 Step 1: Clearing old [Canvas Assistant] events...")
    events = calendar_client.find_tagged_events()
    if not events:
        print("   ✅ No old events to delete.")
    else:
        for e in events:
            calendar_client.delete_event(e["id"])
        print(f"   ✅ Deleted {len(events)} old events.")

    print("\n📅 Step 2: Pushing class schedule...")
    print(push_schedule_to_calendar(dry=False))

    print("\n📚 Step 3: Syncing Canvas and pushing assignments...")
    print(push_canvas_to_calendar(days_ahead=14, dry=False))

    print("\n📝 Step 4: Generating weekly plan...")
    print(weekly_plan(push_to_calendar=True))

    print("\n🎉 Bootstrap complete! Your Google Calendar is now fresh and up to date.")


if __name__ == "__main__":
    bootstrap()
