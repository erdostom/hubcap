"""Run with ./manage.py shell to provision the Patient Site environments and probes."""
from django.db import transaction
from apps.projects.models import Project
from apps.environments.models import Environment, EnvironmentProject
from apps.uptime.models import Monitor, MonitorType

# /up renders the Rails layout. GlitchTip can inspect only the first response
# chunk, so check status there and match early content on the homepages.
checks = {
    "staging": [
        ("Rails health", "https://jr.alpha.patients.stryker.com/up", ""),
        ("UAT homepage", "https://patients-uat.stryker.com/", "Homepage | Stryker"),
    ],
    "production": [
        ("Rails health", "https://patients.stryker.com/up", ""),
        ("Homepage", "https://patients.stryker.com/", "Patient Information Index"),
    ],
}

with transaction.atomic():
    project = Project.undeleted_objects.select_for_update().get(
        organization__slug="sykpatientsv2", slug="patient-site"
    )
    for name, targets in checks.items():
        env, _ = Environment.objects.get_or_create(organization=project.organization, name=name)
        EnvironmentProject.objects.get_or_create(project=project, environment=env)
        for label, url, body in targets:
            monitor, created = Monitor.objects.get_or_create(
                organization=project.organization, project=project, url=url,
                defaults=dict(name=f"Patients · {name.title()} · {label}", environment=env,
                              monitor_type=MonitorType.GET, expected_status=200, expected_body=body,
                              interval=60, timeout=10, confirmation_threshold=2),
            )
            if not created and monitor.environment_id != env.pk:
                monitor.environment = env
                monitor.save(update_fields=["environment"])
            print("Created" if created else "Existing", monitor.get_detail_url(), name, monitor.url)
