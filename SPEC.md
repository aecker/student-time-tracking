# Specification: time tracking for student helpers

Agreed in December 2026. About 100 student helpers and 5 admins. Runs on a laptop
for now, later on a GWDG VM.

## Tech stack
- Django 5.2 LTS, SQLite, server-rendered pages with Bootstrap 5 and a little plain JavaScript
- German and English UI, switchable by each user
- PDFs generated with fpdf2 (pure Python, no system libraries)
- Email through Django's email backend (console for now, SMTP later via `EMAIL_URL`)
- Scheduled jobs as management commands, triggered by cron
- Later: Docker Compose with gunicorn, a cron container and Caddy (automatic HTTPS)

## Users
- Admins are separate accounts and never have contracts. There is one admin role that sees everything; there is no supervisor role.
- Login is email + password. Login identity is the email, so a GWDG SSO backend (OIDC or SAML) can be added later and match users by email.
- Admins create users (email, last name, first name). New accounts get a constant initial password (`INITIAL_PASSWORD`). At first login the user must set their matriculation number (unique) and a new password. Admins can reset a password to the initial password.
- Users can change their matriculation number and password later.
- The first admin is created with `python manage.py createsuperuser`. Admins can create further admins.

## Contracts
- A user can have several contracts, possibly overlapping in time.
- Fields: start date, end date, hours/month, course/job description, cost center (free text), supervisor (free text), salary category.
- Salary categories (name + hourly rate) are managed by admins. The contract references the category; changing a category's rate affects all its contracts.
- Months total: whole months plus partial months pro rata by calendar days (1 Jan – 15 Mar = 2 + 15/31). Hours total = months total × hours/month.
- Admins can edit contracts. The start date can only be changed until hours have been entered. The end date cannot be moved before existing entries.

## Time entries
- Each entry belongs to one contract. If only one contract is active on a date, it is chosen automatically.
- A day can have several blocks. Each block: start, optional pause (start + end), end, comment, "sick" checkbox. Pause and net duration are calculated.
- Sick entries count fully, with the times as entered.
- Entries are only possible within a contract period.

## Constraints (block saving)
Checked per day across all of the user's contracts; the same rules apply to sick entries and to admin edits.
- No work on weekends.
- All times between 08:00 and 20:00.
- No overlapping blocks.
- At most 10 h net per day.
- Breaks (ArbZG §4): more than 6 h of work need at least 30 min of break, more than 9 h need 45 min. Pauses inside blocks and gaps between blocks count, but only periods of at least 15 min. No stretch of work longer than 6 h without such a break.
- Public holidays are ignored.

## Weekly templates
- One template per contract (blocks for Monday to Friday), checked with the same rules together with the templates of the user's other overlapping contracts.
- Every Friday at 16:00, next week's entries are created from the templates (only days within the contract; days where the user already has entries are skipped). This happens once per contract and week. Users can then edit the pre-filled entries.
- Template changes apply to weeks that have not been pre-filled yet.
- All current and future contracts' templates are edited on one page. Each shows the template's weekly total and the contract's weekly average (hours total ÷ contract weeks, rounded to 5 minutes).
- "Match weekly average" changes the end time of the last block until the totals match (shortening or removing blocks from the end if the template is too long). If the rules don't allow that, the remainder goes into new blocks on the following weekdays, starting at the same time, avoiding the user's other contracts' blocks.

## Balance
- Per contract and month: target = hours/month × (contract days in month / days in month).
- Running balance = sum of (worked − target) over completed months only. A month is complete once its last day (or the contract's end) has passed.
- The current month is shown separately as worked / target.
- The balance does not carry over into extension contracts.

## Dashboard (students)
- Contract details, balance, current month, monthly overview.
- List of entries grouped by calendar week, with a lock icon for exported weeks.

## Export and locking
- Admins export ISO calendar-week timesheets: one PDF page per contract and week, even if the week spans two months.
- Header: name, matriculation number, calendar week, month(s), year(s), period, job description, cost center, supervisor, contract period and hours/month. Table of all blocks Monday to Friday and the weekly total. No signature lines.
- Single export per contract, or bulk export of all contracts active in the week as one merged PDF. Bulk export creates version 1 for contracts not yet exported and includes the latest version of the others.
- PDFs are stored; only admins can download them. PDF language is set by `TIMESHEET_PDF_LANGUAGE` (default German).
- An export locks that contract's entries for that week for the student. Admins can still edit; any change to a locked week creates a new PDF version automatically, and older versions are kept.

## Reminders
- Fridays at 16:00, an email to every user with a contract active in the current week, in the user's language.

## Data retention
- A student and all their data (contracts, entries, templates, PDFs) are deleted automatically on the day after 2 years have passed since the end of their last contract. Users without any contract are never deleted automatically.
- Admins see upcoming deletions (next 7 days) in the user list and settings, and get an email 7 days before.
- Admins can turn automatic deletion off globally.

## Deferred
- Real email sending (SMTP configuration)
- Onboarding and password reset by email link
- GWDG SSO
- Deployment on the VM
