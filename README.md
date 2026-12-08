# NirCode TuitionPro

TuitionPro provides a responsive centre workspace and student directory backed by PostgreSQL and Django REST.

## Windows setup

Install Python 3.12, a supported Node release such as Node 24 LTS, Git and PostgreSQL tools. Add PostgreSQL's bin directory to PATH for Psycopg and database commands.

From the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\backend\requirements.txt
Copy-Item .env.example .env
notepad.exe .env
```

For cloud development, configure .env privately using the [Supabase setup guide](SUPABASE_SETUP_GUIDE.md). For local development, use a new PostgreSQL database and dedicated role. Example commands assume the local administrator is postgres:

```powershell
createuser -h 127.0.0.1 -U postgres --pwprompt tuitionpro_dev
createdb -h 127.0.0.1 -U postgres --owner=tuitionpro_dev tuitionpro_dev
```

Set DATABASE_URL to the matching local PostgreSQL URI in .env. Set DJANGO_DEBUG=true for local runserver static files. Set DJANGO_SECRET_KEY to a locally generated value to preserve sessions across restarts. Use localhost for the browser and keep the CORS allowlist empty for the same-origin proxy.

### Backend

```powershell
.\.venv\Scripts\python.exe .\backend\manage.py migrate
.\.venv\Scripts\python.exe .\backend\manage.py createsuperuser
.\.venv\Scripts\python.exe .\backend\manage.py runserver 127.0.0.1:8000
```

### Frontend

```powershell
Set-Location .\frontend
npm.cmd ci
npm.cmd run dev
```

Open [TuitionPro](http://localhost:5173) or [platform administration](http://localhost:5173/admin/). Use the superuser to create tuition centres, staff accounts and memberships. Platform administration uses its own Django session. See [the testing guide](TESTING_GUIDE.md) for isolated test setup.

## Student administration

Open Students, then create a batch with tuition days and timings in Academic setup. Assign a teacher to make that batch visible in their directory. Use Admit student to register a profile and add an optional photograph from the saved profile. The directory provides filters, paging and CSV or Excel export. Archived students remain accessible through Archived only.

See the Supabase setup guide for configuring the private photo bucket. Local photographs live under the ignored .local/student-photos directory and are served through the same authenticated API.

## Fees and payments

Administrators and accountants can open Fees and payments to generate monthly bills, look up a student ledger, record payments and export pending fees. Administrators also manage fee structures, adjust unpaid bills, and reverse payments with a reason.

Apply the billing migrations to your local development database before opening this module. Run automated tests only against the dedicated local PostgreSQL test database. Before a future Supabase rollout, keep the new Django tables outside Data API client access, as with the existing V2 tables.

## Accounts and centre settings

Centre administrators can manage contact details, the private logo, default academic year and enabled payment methods in Settings. They can create teacher and accountant accounts and revoke centre access. Staff can change their password from the sidebar. After a password change, sign in with the new password.
