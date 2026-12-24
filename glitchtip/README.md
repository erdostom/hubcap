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

Manage the checks and email subscriptions directly in GlitchTip. Changing
monitors or recipients takes effect without a deployment.

* In [Uptime Monitors](https://glitchtip.monitoring.sykapp.com/sykpatientsv2/uptime-monitors),
  select a monitor to edit the URL, environment, frequency, timeout, expected
  response and failure threshold. Assign new monitors to **Patient Site**.
* In [Patient Site settings](https://glitchtip.monitoring.sykapp.com/sykpatientsv2/settings/projects/patient-site),
  open **Project Alerts** and edit **Patient Site uptime**. Keep the uptime
  condition enabled, the event count condition off and the email recipient
  selected. The rule covers outages and recoveries across both environments.
* To add a recipient, add their GlitchTip account to the
  [organization](https://glitchtip.monitoring.sykapp.com/sykpatientsv2/settings/members)
  and [project team](https://glitchtip.monitoring.sykapp.com/sykpatientsv2/settings/teams/sykpatientsv2/members).
  See [account setup](../README.md#glitchtip-access) if they need an account.
  Membership gives access to the organization. GlitchTip sends email to all
  subscribed team members, so review subscriptions when adding people.
* Each member controls their own **Personal Project Notifications** in Patient
  Site settings. Turning these off mutes project email for that member without
  removing their access. GlitchTip does not accept arbitrary email addresses
  as alert recipients.

The initial settings check each URL every minute over HTTPS with a ten-second
timeout and require status 200. The two homepage checks also match text near
the beginning of the response. The Rails health endpoints rely on status
alone because GlitchTip only inspects the first response chunk. Two consecutive
failures confirm an outage. The first successful check restores healthy status.

The optional [bootstrap script](patients.py) is for an empty project only.
It never runs during deployment. Running it manually on the live project
could recreate monitors that you removed or moved to new URLs.

Both GlitchTip web and worker use the patient site's Mailgun SMTP credentials
for all outgoing email, including invitations and password resets. To reload
changed credentials from the Hubcap checkout, run

```sh
dotenv -f ../syk/sykpatientsv2/.env kamal accessory reboot glitchtip-web
dotenv -f ../syk/sykpatientsv2/.env kamal accessory reboot glitchtip-worker
```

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

Keep the notifier image in sync with the GlitchTip worker. It uses the worker’s
Django models and exposes no ports. Run `python3 -B -m unittest discover -s test`
for offline delivery tests.
