# Supabase setup

Create or select a dedicated development project in your Supabase dashboard. In Connect, choose the direct connection when IPv6 is available, or Session pooler on port 5432 for IPv4. Copy the exact URI and replace its password placeholder locally. Percent-encode reserved characters in the password. Download the server CA certificate from Database Settings.

Copy .env.example to .env and fill DATABASE_URL and DATABASE_SSLROOTCERT. Keep the CA outside Git. Set DJANGO_ALLOWED_HOSTS for the application and generate a unique DJANGO_SECRET_KEY. The backend enforces verify-full on remote PostgreSQL connections. Use a separate Supabase project and credentials for production. Use a dedicated local database for automated tests.

Run migrations with a schema-owning database role. Where practical, give the deployed runtime a separate login with only schema USAGE, table CRUD and applicable sequence permissions. Review default privileges when the migration role creates tables. Set the production runtime DATABASE_URL to that least-privilege login.

Disable the Data API in the dashboard when unused. If another workload requires it, keep Django tables in an unexposed schema or explicitly revoke API roles and enable suitable RLS policies on all exposed tables. Django enforces centre access irrespective of that setting.

Leave the Supabase storage values blank in Phase 1. Create private buckets during the storage phase and keep storage credentials backend-only. Follow usage limits in the dashboard and seek approval before changing the plan.

[Supabase connection and CA instructions](https://supabase.com/docs/guides/database/psql)
