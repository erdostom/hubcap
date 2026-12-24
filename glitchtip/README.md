# Patients staging

[GlitchTip project](https://glitchtip.monitoring.sykapp.com/sykpatientsv2/issues?project=2) · [SigNoz dashboard](https://monitoring.sykapp.com/dashboard/01a2a90e-eda5-77d7-afaa-16c833e65bcf)

The patient app's default Kamal target uses `sykpatientsv2-staging` for both the
OpenTelemetry service and GlitchTip project. Set its `GLITCHTIP_DSN` from that
project in the patient's private deployment environment. Named destinations
must have their own project and service.

## Uptime

GlitchTip checks the [Rails health endpoint](https://glitchtip.monitoring.sykapp.com/sykpatientsv2/uptime-monitors/1)
and the [UAT homepage](https://glitchtip.monitoring.sykapp.com/sykpatientsv2/uptime-monitors/2)
every minute. Each must pass TLS verification, return HTTP 200 within ten
seconds, and include the expected text. Two consecutive failures confirm
an outage. The first successful check restores healthy status.

Recreate missing checks after provisioning the staging project with

```sh
ssh root@monitoring.sykapp.com 'docker exec -i glitchtip-web ./manage.py shell' < glitchtip/patients_staging.py
```

Existing URLs in that project are left untouched. Edit their settings in
GlitchTip. Update the expected homepage text if the title changes.

## Email delivery

GlitchTip 6's native email recipient targets team subscribers. The
`patients-staging-mail` accessory reads the staging project's confirmed states
every 20 seconds and sends outage and recovery emails only to `tamas@hey.com`.
It uses the same image and Django models as the worker. It has no inbound ports.
Leave native email alerts off for this project to avoid duplicate notifications.

For the first boot, use `boot` in place of `reboot`. Supply the patient app's
Mailgun credentials when booting this accessory or all accessories. From Hubcap
with the projects checked out side by side, run

```sh
dotenv -f ../syk/sykpatientsv2/.env kamal accessory reboot patients-staging-mail
kamal accessory logs patients-staging-mail
```

Only the SMTP login and password from that file go to this accessory. The SMTP
host, STARTTLS port, sender and destination are in `config/deploy.yml`. GlitchTip
web and worker retain their own email settings. Keep the accessory image in
sync with GlitchTip when upgrading.

The `patients_staging_mail_state` volume remembers the last reported states
across restarts. A fresh volume sends an initial alert for a down monitor only.
SMTP failures retry on the next poll while the state still differs. Changes
that start and end while the notifier is unavailable are visible in GlitchTip
history but may produce no email. Run `python3 -B -m unittest discover -s test`
to exercise these state transitions.
