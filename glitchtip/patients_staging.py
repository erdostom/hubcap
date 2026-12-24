"""Run with ./manage.py shell in glitchtip-web to provision the staging checks."""
from django.db import transaction
from apps.projects.models import Project
from apps.uptime.models import Monitor, MonitorType

with transaction.atomic():
    project = Project.objects.select_for_update().get(
        organization__slug="sykpatientsv2", slug="sykpatientsv2-staging", is_deleted=False
    )
    for label, url, body in [
        ("Rails health", "https://jr.alpha.patients.stryker.com/up", "ok"),
        ("UAT homepage", "https://patients-uat.stryker.com/", "Homepage | Stryker"),
    ]:
        monitor, created = Monitor.objects.get_or_create(
            organization=project.organization, project=project, url=url,
            defaults=dict(name=f"Patients staging · {label}", monitor_type=MonitorType.GET,
                          expected_status=200, expected_body=body, interval=60,
                          timeout=10, confirmation_threshold=2),
        )
        print("Created" if created else "Existing", monitor.get_detail_url(), monitor.url,
              monitor.monitor_type, monitor.interval, monitor.confirmation_threshold)
