"""Deliver GlitchTip status changes to configured addresses without granting team access."""
import json
import os
from pathlib import Path
import smtplib
import time
from email.utils import parseaddr

STATE = Path("/code/uploads/uptime-mail.json")


def recipients(value):
    addresses = list(dict.fromkeys(address.strip() for address in value.split(",")))
    for address in addresses:
        if (not address or any(c.isspace() for c in address)
                or parseaddr(address)[1] != address or address.count("@") != 1):
            raise ValueError("UPTIME_EMAIL must contain comma-separated email addresses")
    return addresses


def notify(monitors, state_path, send, recipient):
    states = json.loads(state_path.read_text()) if state_path.exists() else {}
    for monitor in monitors:
        key = f"{recipient}:{monitor.pk}"
        up = monitor.cached_is_up
        if up is None or states.get(key) == up:
            continue
        # Start quietly when healthy. Only commit an alert after SMTP accepts it.
        if not up or key in states:
            try:
                send(monitor, up, recipient)
            except (smtplib.SMTPException, OSError) as error:
                print(f"Monitor {monitor.pk}: {type(error).__name__}, will retry", flush=True)
                continue
        states[key] = up
        temp = state_path.with_suffix(".tmp")
        temp.write_text(json.dumps(states))
        temp.replace(state_path)


def main():
    import django
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "glitchtip.settings")
    django.setup()
    from django.conf import settings
    from django.db import close_old_connections
    from django.core.mail import send_mail
    from apps.uptime.models import Monitor

    if not (settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD and settings.EMAIL_USE_TLS):
        raise RuntimeError("Mailgun credentials and STARTTLS are required")
    addresses = recipients(os.environ["UPTIME_EMAIL"])
    project = os.environ["UPTIME_PROJECT"]
    organization = os.environ["UPTIME_ORG"]

    def deliver(monitor, up, recipient):
        status = "back up" if up else "down"
        check = (monitor.checks.filter(organization=monitor.organization, is_change=True)
                 .order_by("-id").first())
        reason = check.get_reason_display() if check and not up and check.reason else ""
        body = (f"{monitor.url} is {status}.\n{reason}\n"
                f"Status changed at {monitor.cached_last_change}.\n{monitor.get_detail_url()}")
        if send_mail(f"[Hubcap] {monitor.name} is {status}", body, None, [recipient]) != 1:
            raise smtplib.SMTPException("SMTP did not accept the uptime notification")
        print(f"Monitor {monitor.pk} is {status}, SMTP accepted notification", flush=True)

    while True:
        close_old_connections()
        monitors = Monitor.objects.select_related("project__organization", "organization").filter(
            organization__slug=organization, project__slug=project, project__is_deleted=False
        )
        for address in addresses:
            notify(monitors, STATE, deliver, address)
        time.sleep(20)


if __name__ == "__main__":
    main()
