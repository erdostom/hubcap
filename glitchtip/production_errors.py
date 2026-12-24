"""Notify Discord about production errors in the shared Patient Site project."""
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

STATE = Path("/code/uploads/patient-errors.json")
ORG = "sykpatientsv2"
COOLDOWN = 3600
OVERLAP = 300


def notify(events, state, save, send, now):
    # One issue can have events in both environments. Never use the shared
    # issue title, last event, or issue-level tags to decide what to post.
    sent = state.setdefault("sent", {})
    for event in events:
        if event.tags.get("environment") != "production" or event.data.get("environment", "production") != "production":
            continue
        key = str(event.issue_id)
        if key in sent and event.received.timestamp() < sent[key] + COOLDOWN:
            continue
        send(event)
        sent[key] = time.time()
        save(state)
    state["since"] = now - OVERLAP
    state["sent"] = {k: v for k, v in sent.items() if v + COOLDOWN > state["since"]}
    save(state)


def payload(event, domain):
    # Keep request details and exception messages behind GlitchTip login.
    kind = (event.data.get("metadata") or {}).get("type")
    if not isinstance(kind, str) or not re.fullmatch(r"[\w.:]{1,100}", kind):
        kind = "Error"
    url = f"{domain}/{ORG}/issues/{event.issue_id}?environment=production"
    return {"content": f"**Patient Site · Production** — {kind} · [Issue #{event.issue_id}]({url})",
            "allowed_mentions": {"parse": []}}


def main():
    import django
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "glitchtip.settings")
    django.setup()
    from django.db import close_old_connections
    from apps.issue_events.constants import EventStatus, LogLevel
    from apps.issue_events.models import IssueEvent
    from apps.projects.models import Project
    from glitchtip.partition_manager import UUID7Helper

    project = Project.undeleted_objects.get(organization__slug=ORG, slug="patient-site")
    webhook = os.environ["PATIENTS_DISCORD_WEBHOOK"]
    domain = os.environ["GLITCHTIP_DOMAIN"].rstrip("/")

    def send(event):
        request = urllib.request.Request(webhook, data=json.dumps(payload(event, domain)).encode(),
                                         headers={"Content-Type": "application/json", "User-Agent": "Hubcap/1.0"})
        with urllib.request.urlopen(request, timeout=10) as response:
            print(f"Production issue {event.issue_id}, Discord HTTP {response.status}", flush=True)

    def save(state):
        temp = STATE.with_suffix(".tmp")
        temp.write_text(json.dumps(state))
        temp.replace(STATE)

    while True:
        close_old_connections()
        now = time.time()
        state = json.loads(STATE.read_text()) if STATE.exists() else {"since": now - OVERLAP}
        since = datetime.fromtimestamp(state["since"], tz=timezone.utc)
        events = IssueEvent.objects.filter(
            organization_id=project.organization_id, issue__project_id=project.pk,
            issue__is_deleted=False, issue__project__is_deleted=False,
            issue__index__status=EventStatus.UNRESOLVED, level__in=[LogLevel.ERROR, LogLevel.FATAL],
            tags__environment="production", id__gte=UUID7Helper._uuid7_for_timestamp(since, min_random=True),
        ).only("id", "organization_id", "issue_id", "tags", "data").order_by("id")
        try:
            notify(events.iterator(chunk_size=100), state, save, send, now)
        except OSError as error:
            # Do not include the secret URL in logs. Retry from the saved checkpoint.
            print(f"Delivery failed ({type(error).__name__}, {getattr(error, 'code', '')}), retrying", flush=True)
        time.sleep(30)


if __name__ == "__main__":
    main()
