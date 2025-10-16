from datetime import datetime, timedelta, timezone
from dateutil import parser as dateparser
from math import ceil

def normalize_weight(group_weight_percent, points_possible, max_points_in_group):
    if group_weight_percent is None:
        return 0.0
    base = float(group_weight_percent) / 100.0
    if max_points_in_group and points_possible:
        return base * (float(points_possible) / float(max_points_in_group))
    return base

def compute_priority(due_at_iso, normalized_weight, estimated_hours):
    now = datetime.now(timezone.utc)  # timezone-aware UTC
    due = dateparser.isoparse(due_at_iso) if due_at_iso else None
    if due and due.tzinfo is None:  # fix naive vs aware
        due = due.replace(tzinfo=timezone.utc)
    if not due:
        # no due date => low urgency
        due = now + timedelta(days=30)

    days_until = (due - now).total_seconds() / 86400.0
    days_until = max(days_until, 0.25)

    score = (normalized_weight * 2.0) + (1.0 / days_until) + (float(estimated_hours or 0) * 0.15)

    start_days = max(1, int(ceil(float(estimated_hours or 0))))
    recommended_start = due - timedelta(days=start_days)
    if recommended_start < now:
        recommended_start = now
    return score, recommended_start.isoformat()