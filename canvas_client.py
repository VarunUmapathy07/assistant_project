import os
import requests
from urllib.parse import urljoin
from dotenv import load_dotenv

load_dotenv()

BASE = os.getenv("CANVAS_BASE_URL", "").rstrip("/")
TOKEN = os.getenv("CANVAS_TOKEN")

HEADERS = {"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}

def _check_env():
    if not BASE or not TOKEN:
        raise RuntimeError("Set CANVAS_BASE_URL and CANVAS_TOKEN in your .env")

def _get(path, params=None):
    _check_env()
    url = urljoin(BASE, path)
    resp = requests.get(url, headers=HEADERS, params=params, timeout=30)
    resp.raise_for_status()
    return resp

def _get_json(path, params=None):
    return _get(path, params).json()

def _get_paginated(path, params=None):
    """Follow Canvas Link headers to retrieve all pages."""
    results = []
    url = path
    params = params or {}
    while True:
        resp = _get(url, params=params)
        results.extend(resp.json())
        link = resp.headers.get("Link", "")
        next_url = None
        if link:
            parts = link.split(",")
            for p in parts:
                sec = p.strip().split(";")
                if len(sec) == 2 and 'rel="next"' in sec[1]:
                    next_url = sec[0].strip().lstrip("<").rstrip(">")
        if not next_url:
            break
        if next_url.startswith(BASE):
            url = next_url[len(BASE):]
        else:
            url = next_url
        params = None
    return results

def list_active_courses(enrollment_state="active"):
    return _get_paginated("/api/v1/courses", params={"enrollment_state": enrollment_state})

def list_assignment_groups(course_id, include_assignments=True):
    params = {}
    if include_assignments:
        params["include[]"] = "assignments"
    return _get_paginated(f"/api/v1/courses/{course_id}/assignment_groups", params=params)

def get_submission(course_id, assignment_id):
    """Get current user’s submission for an assignment."""
    return _get_json(f"/api/v1/courses/{course_id}/assignments/{assignment_id}/submissions/self")
