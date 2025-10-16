import argparse
import sys
import json
from assistant import (
    push_canvas_to_calendar,
    push_schedule_to_calendar,
    summary_today,
    list_overdue,
    plan_check,
    find_free_time,
    suggest_tasks,
    plan_free_time,
    weekly_plan,
    add_manual_test,
    add_event,
)


import calendar_client

def reset_all():
    """Delete all [Canvas Assistant] events from Google Calendar."""
    events = calendar_client.find_tagged_events()
    if not events:
        return "✅ No [Canvas Assistant] events found to delete."

    count = 0
    for e in events:
        calendar_client.delete_event(e["id"])
        count += 1
    return f"🧹 Reset complete. Deleted {count} [Canvas Assistant] events."

def main():
    parser = argparse.ArgumentParser(description="Canvas Assistant CLI")
    sub = parser.add_subparsers(dest="command")
   

    # Assignment summaries
    sub.add_parser("today", help="Show assignments due today")
    sub.add_parser("overdue", help="List overdue assignments")

    # Plan checker
    sub.add_parser("plancheck", help="Check transfer/degree plan from plan.json")

    # Free time + planning
    sub.add_parser("freetime", help="Find free time today")
    sub.add_parser("freetime-tomorrow", help="Find free time tomorrow")
    sub.add_parser("suggest", help="Suggest assignments for free time")
    sub.add_parser("planfree", help="Plan free time with study blocks")


    # Weekly plan
    mp = sub.add_parser("myplan", help="Weekly study plan")
    mp.add_argument("--push", action="store_true", help="Also push study plan to Google Calendar")

    # Calendar sync
    pc = sub.add_parser("pushcanvas", help="Push Canvas assignments (due dates only) to Google Calendar")
    pc.add_argument("mode", nargs="?", default="live", choices=["live", "dry"], help="dry = preview only")

    ps = sub.add_parser("pushschedule", help="Push schedule.json classes to Google Calendar")
    ps.add_argument("mode", nargs="?", default="live", choices=["live", "dry"], help="dry = preview only")

    # Manual test/quiz
    at = sub.add_parser("addtest", help="Add a manual test/quiz")
    at.add_argument("title", help="Title of the test/quiz")
    at.add_argument("due", help="Due datetime (e.g. '2025-10-12 09:00')")
    at.add_argument("--est", type=float, default=1.0, help="Estimated review hours")
    ae = sub.add_parser("addevent", help="Add a custom event block")
    ae.add_argument("title", nargs="?", help="Title of the event")
    ae.add_argument("start", nargs="?", help="Start datetime (e.g. '2025-10-12 10:00')")
    ae.add_argument("end", nargs="?", help="End datetime (e.g. '2025-10-12 18:00')")
    ae.add_argument("--desc", default="", help="Description text")

    #Reset Schedule
    sub.add_parser("resetschedule", help="Delete all class schedule data and clear schedule.json")


    #Manual add class
    sub.add_parser("addclass", help="Add a new class to your schedule.json")




    # Reset command
    sub.add_parser("resetall", help="Delete all [Canvas Assistant] events from Google Calendar")

    # Help alias
    sub.add_parser("help", help="Show this help message")

    args = parser.parse_args()

    # Redirect help alias
    if args.command == "help":
        parser.print_help()
        sys.exit(0)

    # Handle commands
    if args.command == "today":
        print(summary_today())

    elif args.command == "overdue":
        print(list_overdue())

    elif args.command == "plancheck":
        print(plan_check())

    elif args.command == "freetime":
        print(find_free_time(day="today"))

    elif args.command == "freetime-tomorrow":
        print(find_free_time(day="tomorrow"))

    elif args.command == "suggest":
        print(suggest_tasks())

    elif args.command == "planfree":
        print(plan_free_time("study"))

    elif args.command == "myplan":
        print(weekly_plan(push_to_calendar=args.push))

    elif args.command == "pushcanvas":
        dry = args.mode == "dry"
        print(push_canvas_to_calendar(dry=dry))

    elif args.command == "pushschedule":
        dry = args.mode == "dry"
        print(push_schedule_to_calendar(dry=dry))

    elif args.command == "addtest":
        print(add_manual_test(args.title, args.due, args.est))

    elif args.command == "addclass":
        name = input("Course name: ")
        days = input("Days (e.g., MWF): ")
        start = input("Start time (HH:MM or 8:30 AM): ")
        end = input("End time (HH:MM or 10:15 AM): ")
        location = input("Location: ")

    # Try to load existing schedule.json
        try:
            with open("schedule.json", "r", encoding="utf-8") as f:
                schedule = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            schedule = {}

    # ✅ Ensure structure exists
        if "semesters" not in schedule or not isinstance(schedule["semesters"], list):
            schedule["semesters"] = []

        if not schedule["semesters"]:
            schedule["semesters"].append({
                "name": "Default Semester",
                "classes": []
            })

    # ✅ Append class safely
        schedule["semesters"][0]["classes"].append({
            "name": name,
            "days": days,
            "start": start,
            "end": end,
            "location": location
        })

    # Save it back
        with open("schedule.json", "w", encoding="utf-8") as f:
            json.dump(schedule, f, indent=2)

        print(f"✅ Added class: {name} ({days} {start}-{end}) @ {location}")

    
    elif args.command == "resetschedule":
        confirm = input("⚠️ Are you sure you want to delete all class events and clear schedule.json? (y/n): ")
        if confirm.lower().startswith("y"):
            import calendar_client
            events = calendar_client.find_tagged_events()
            deleted = 0
            for e in events:
                desc = e.get("description", "")
                if "[Canvas Assistant - Schedule]" in desc:
                    try:
                        calendar_client.delete_event(e["id"])
                        deleted += 1
                    except Exception as err:
                        print(f"❌ Could not delete {e.get('summary')}: {err}")

            # reset local schedule.json
            with open("schedule.json", "w", encoding="utf-8") as f:
                json.dump({"semesters": []}, f, indent=2)
            print(f"🗑️ Deleted {deleted} class events and reset schedule.json.")


    elif args.command == "addevent":
    # If user didn’t pass arguments, prompt interactively
        if not (hasattr(args, "title") and args.title):
            title = input("Event title: ")
            start = input("Start datetime (YYYY-MM-DD HH:MM): ")
            end = input("End datetime (YYYY-MM-DD HH:MM): ")
            desc = input("Description (optional): ")
            print(add_event(title, start, end, desc))
        else:
            print(add_event(args.title, args.start, args.end, args.desc))


    elif args.command == "resetall":
        print(reset_all())


if __name__ == "__main__":
    main()
