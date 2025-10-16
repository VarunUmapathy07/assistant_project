import calendar_client

def main():
    print("🔍 Searching for Canvas Assistant events...")
    events = calendar_client.find_tagged_events()

    if not events:
        print("✅ No Canvas Assistant events found.")
        return

    print(f"⚠️ Found {len(events)} events created by Canvas Assistant.")
    confirm = input("Delete them all? (yes/no): ").strip().lower()
    if confirm != "yes":
        print("❌ Cancelled.")
        return

    deleted = 0
    for e in events:
        try:
            calendar_client.delete_event(e["id"])
            print(f"🗑 Deleted: {e.get('summary')}")
            deleted += 1
        except Exception as ex:
            print(f"⚠️ Failed to delete {e.get('summary')}: {ex}")

    print(f"\n✅ Done. {deleted} events deleted.")

if __name__ == "__main__":
    main()
