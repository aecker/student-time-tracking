# Time tracking for student helpers

Django app for recording and exporting the working hours of student helpers.
The agreed requirements are in [SPEC.md](SPEC.md).

## Local development (macOS)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env          # then set SECRET_KEY; DEBUG=True for local use
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser   # first admin account
.venv/bin/python manage.py runserver
```

Open http://localhost:8000.

For demo data run `.venv/bin/python manage.py seed_demo --reset`. It creates an
admin, two salary categories and six student helpers with past working hours,
exported weeks (one with a corrected version 2), a user who has not logged in
yet and one who is due for automatic deletion. It prints the demo logins and
refuses to run with `DEBUG=False`. `--reset` first deletes all `@example.org`
users and their data.

### Letting colleagues try it from your laptop

```bash
scripts/share.sh
```

This runs the app with gunicorn on port 8000 for all network interfaces, with
debug pages off, and prints the address colleagues on the same network can use
(`http://<your-ip>:8000`). macOS may ask whether Python may accept incoming
connections: allow it. Stop with Ctrl+C.

Colleagues outside your network can reach it through a temporary tunnel
(in a second terminal, needs `brew install cloudflared`):

```bash
cloudflared tunnel --url http://localhost:8000
```

It prints a `https://….trycloudflare.com` address that works from anywhere
while both commands run. Anyone with that address can open the app, and the
demo passwords are in this repository, so only use it with demo data and change
the admin password first.

Tests: `.venv/bin/python -m pytest`

### Translations

Texts are in English in the code; German lives in `locale/de/LC_MESSAGES/django.po`.
After changing texts:

```bash
.venv/bin/python manage.py makemessages -l de --ignore=.venv
# edit django.po, then:
.venv/bin/python manage.py compilemessages -l de --ignore=.venv
```

The compiled `django.mo` is committed, so the server does not need gettext.

### Scheduled jobs

| Command | When | What |
|---|---|---|
| `manage.py weekly_friday` | Fridays 16:00 | Reminder emails for the current week, pre-fill next week from templates |
| `manage.py purge_expired` | daily 02:00 | Notify admins 7 days ahead, delete users 2 years after their last contract (unless disabled in Settings) |

Both accept `--today YYYY-MM-DD` for testing. Locally, run them by hand. In
production the `cron` container runs them (see `deploy/crontab`).

## Production (GWDG VM, Docker)

1. Install Docker with the compose plugin. Point a DNS name at the VM, with ports 80 and 443 open.
2. Copy the repository to the VM and create `.env` from `.env.example`:
   - `DEBUG=False`, a long random `SECRET_KEY`
   - `ALLOWED_HOSTS=timesheets.example.org`, `CSRF_TRUSTED_ORIGINS=https://timesheets.example.org`
   - `SITE_URL=https://timesheets.example.org`, `DOMAIN=timesheets.example.org`
   - `INITIAL_PASSWORD=...`
   - `EMAIL_URL=smtp+tls://...` and `DEFAULT_FROM_EMAIL=...` once a mail relay is available
3. `docker compose up -d --build`
4. `docker compose exec app python manage.py createsuperuser`

Caddy gets and renews the HTTPS certificate automatically. All data lives in
`./data` (SQLite database and exported PDFs). The cron container writes a daily
backup to `./backups` and keeps 30 days; copy that folder off the VM regularly.

Updating: `git pull && docker compose up -d --build` (migrations run on start).

## Project layout

```
config/       settings, URLs
accounts/     users, login, first-login setup, admin user management
contracts/    contracts, salary categories, months/hours calculations
timesheets/   time entries, working-time rules (rules.py), balance, weekly templates, pre-filling
exports/      PDF timesheets (fpdf2), export versions and locking
core/         settings switch, data retention, emails, scheduled commands
deploy/       Caddyfile, crontab, backup script
```

## Moving to GWDG SSO later

Users are identified by email and authentication goes through
`AUTHENTICATION_BACKENDS` in `config/settings.py`. Adding SSO means adding an
OIDC backend (for example `mozilla-django-oidc`) or a SAML backend that looks up
users by email, plus a login button. The data model does not need to change.
