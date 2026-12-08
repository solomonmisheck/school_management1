# School Management System

A web app for a Kenyan CBC school (PP1 to Grade 12). Admins, teachers, the bursar, parents and learners each sign in and see only what their role allows.

Built with Django 5 and PostgreSQL (SQLite for local development). Background jobs run on Celery with Redis. Report cards are rendered to PDF with WeasyPrint.

## Roles

| Role | Can do |
| --- | --- |
| Admin | Everything, including fees: school setup, users, learners, classes, timetable, publishing report cards and announcements. |
| Bursar | All fee work: fee structure, invoices, payments (M-Pesa, bank, cash, cheque), receipts, statements, voids and balance reminders. |
| Deputy head teacher | Views every class, learner, attendance register and report card. Views fees for the whole school, read-only. Also teaches and runs their own class like a teacher, and posts whole-school announcements. |
| Teacher | Attendance for their own class, gradebooks for the learning areas they teach, report card comments and class announcements. Views fees for learners in their own classes, read-only. |
| Parent | Their own children's attendance, published report cards, timetable, fee statement and receipts. |
| Student | Their own attendance, published results and timetable. |

## Kenyan setup

- The academic year runs from January to November, with three terms. Default term dates are 5 Jan–2 Apr, 27 Apr–31 Jul and 24 Aug–30 Oct. Change them each year under **School setup → Academic years** to match the Ministry of Education calendar.
- Grade levels are PP1, PP2 and Grades 1 to 12, grouped into CBC stages.
- Performance levels:
  - PP1 to Grade 6 use the 4-level scale: EE 75%+, ME 50%+, AE 25%+, BE below 25%.
  - Grade 7 to Grade 12 use the 8-level scale: EE1 90%+, EE2 75%+, ME1 58%+, ME2 41%+, AE1 31%+, AE2 21%+, BE1 11%+, BE2 below 11%.
  - The cut-offs are editable under **School setup → Grade bands**.
- Fees are in KES. Payments carry the M-Pesa code or bank reference, and a code can't be recorded twice.

## Run it locally

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo        # sample school; prints the demo logins
.venv/bin/python manage.py runserver
```

Open http://127.0.0.1:8000. For a real school, skip `seed_demo`. Instead, run `manage.py setup_school --year 2027` and then `manage.py createsuperuser`.

Without `REDIS_URL`, background jobs run inline. Without `EMAIL_HOST`, emails are printed to the console.

## Tests

```bash
.venv/bin/pytest
```

## Deploy

1. Copy `.env.example` to `.env` and fill it in.
2. Run `docker compose up -d --build`. This starts PostgreSQL, Redis, the web app, a Celery worker and Nginx.
3. Run `docker compose exec web python manage.py setup_school --year 2027`.
4. Run `docker compose exec web python manage.py createsuperuser`.
5. Put HTTPS in front of Nginx before going live.
6. Back up the `pgdata` volume daily, for example with `pg_dump` from cron.

## Where things are

- `apps/accounts`: users, roles and the access rules in `permissions.py`.
- `apps/school`: academic years, terms, grade levels, classes, learners and enrolments. Also holds the `setup_school` and `seed_demo` commands.
- `apps/attendance`: daily register and absence emails.
- `apps/grades`: assessments, scores, CBC grade bands and report cards.
- `apps/fees`: fee structure, invoices, payments and statements. Admin and bursar can edit; deputy and teachers can only view.
- `apps/timetable`: bell schedule and lessons, with teacher and room clash checks.
- `apps/announcements`: school-wide and class notices.
- `apps/dashboard`: one dashboard per role.
