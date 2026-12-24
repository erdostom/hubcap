# Patient Site

[GlitchTip issues](https://glitchtip.monitoring.sykapp.com/sykpatientsv2/issues?project=2) · [Uptime](https://glitchtip.monitoring.sykapp.com/sykpatientsv2/uptime-monitors) · [SigNoz alerts](https://monitoring.sykapp.com/alerts)

Both Rails deployments use the same `GLITCHTIP_DSN` for project `patient-site`
in organization `sykpatientsv2`. The app sets the GlitchTip environment from
`APP_ENV`. Filter issues by environment to distinguish deployments.

| Kamal target | Environment | SigNoz service | Uptime checks |
| --- | --- | --- | --- |
| Default | staging | `sykpatientsv2-staging` | Alpha Rails health and UAT homepage |
| `-d prod` | production | `sykpatientsv2-prod` | Production Rails health and homepage |

## Uptime

GlitchTip checks each URL every minute. Each check requires valid TLS and
HTTP 200 within ten seconds. Both homepages also check for text early in the
page title. Only the first response chunk is available for matching, so the
health checks rely on the status code. Two consecutive failures confirm an
outage. The first successful check restores healthy status.

To create missing checks and associate them with the right environments
after creating the project, run

```sh
ssh root@monitoring.sykapp.com 'docker exec -i glitchtip-web ./manage.py shell' < glitchtip/patients.py
```

Edit existing monitors in GlitchTip. Update expected text if a page title changes.

## Add uptime recipients

Set `UPTIME_EMAIL` under `patients-mail` in [config/deploy.yml](../config/deploy.yml)
to a comma-separated list, for example `"tamas@hey.com,ops@example.org"`.
Each address gets its own down and recovery messages for both environments.
Recipients do not need GlitchTip accounts. From the Hubcap checkout, run

```sh
dotenv -f ../syk/sykpatientsv2/.env kamal accessory reboot patients-mail
kamal accessory logs patients-mail
```

Use `boot` on first install. Only the Mailgun SMTP login and password from
the patient app go to this accessory. GlitchTip web and worker retain their
own email settings. Leave native team email off to avoid duplicate alerts.

The notifier polls every 20 seconds and saves state per address and monitor
in `patients_mail_state`. New addresses receive an initial email only if a
monitor is down. SMTP failures retry while the state differs. An outage that
begins and ends during notifier downtime can appear only in GlitchTip history.

## Production Discord alerts

Edit both trace rules directly under [SigNoz Alerts](https://monitoring.sykapp.com/alerts).
They use `patients-production-discord` and exclude `/up`. The initial settings are

* HTTP 5xx rate above 2% with at least three errors in five minutes.
* p95 above two seconds with at least 20 requests in ten minutes. Query A
  measures latency. Query B returns counts only for sufficiently busy windows.
  The formula `A * B / B` keeps latency only where B has a value.

GlitchTip 6 native alerts cover the whole project. Keep native Discord alerts
off for this project. The `patients-errors` accessory checks unresolved error
and fatal events every 30 seconds and requires a production environment tag.
It sends a GlitchTip issue link and exception type, with a one-hour cooldown
per issue. Delivery failures retry from the checkpoint in `patients_error_state`.

On the Hubcap host, provision `/root/.kamal/apps/hubcap/env/patients-discord.env`
as a root-only file (mode 0600) with one `PATIENTS_DISCORD_WEBHOOK` assignment
to the plain Discord webhook URL. Docker reads this file on the host. For
rotation, update the file, run `kamal accessory reboot patients-errors` and
update the SigNoz Slack notification channel to the new URL with `/slack` appended.

Keep both accessory images in sync with the GlitchTip worker. They use its
Django models and expose no ports. Run `python3 -B -m unittest discover -s test`
for offline delivery tests.
