# NirCode TuitionPro

Phase 1 provides a responsive centre workspace, role-based access, platform administration and a PostgreSQL-backed Django REST API.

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
