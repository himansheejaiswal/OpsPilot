
import json
from datetime import datetime
from pathlib import Path
from threading import Lock


# Project logs directory
project_folder = Path(__file__).resolve().parent.parent
logs_folder = project_folder / "logs"
logs_folder.mkdir(parents=True, exist_ok=True)

# Operational events file
events_file = logs_folder / "events.jsonl"

# Thread safety
event_lock = Lock()


def record_event(
    event_type,
    resource,
    description,
    severity="INFO",
    details=None
):
    """Record an operational event in JSON Lines format."""

    event = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "event_type": event_type,
        "resource": resource,
        "description": description,
        "severity": severity,
        "details": details or {}
    }

    with event_lock:
        with open(events_file, "a", encoding="utf-8") as file:
            file.write(json.dumps(event) + "\n")

    return event


def get_recent_events(limit=50):
    """Retrieve the most recent operational events."""

    if not events_file.exists():
        return []

    with event_lock:
        with open(events_file, "r", encoding="utf-8") as file:
            lines = file.readlines()

    events = []

    for line in lines[-limit:]:
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue

    return events


def get_events_for_incident(incident_id):
    """Retrieve all valid events associated with an incident."""

    if not events_file.exists():
        return []

    matching_events = []

    with event_lock:
        with open(events_file, "r", encoding="utf-8") as file:

            for line in file:
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue

                details = event.get("details", {})

                if (
                    event.get("resource") == incident_id
                    or details.get("incident_id") == incident_id
                ):
                    matching_events.append(event)

    return matching_events
