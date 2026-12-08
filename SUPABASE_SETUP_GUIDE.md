# Supabase setup

Create or select a dedicated development project in your Supabase dashboard. In Connect, choose the direct connection when IPv6 is available, or Session pooler on port 5432 for IPv4. Copy the exact URI and replace its password placeholder locally. Percent-encode reserved characters in the password. Download the server CA certificate from Database Settings.

Copy .env.example to .env and fill DATABASE_URL and DATABASE_SSLROOTCERT. Keep the CA outside Git. Set DJANGO_ALLOWED_HOSTS for the application and generate a unique DJANGO_SECRET_KEY. The backend enforces verify-full on remote PostgreSQL connections. Use a separate Supabase project and credentials for production. Use a dedicated local database for automated tests.

Run migrations with a schema-owning database role. Where practical, give the deployed runtime a separate login with only schema USAGE, table CRUD and applicable sequence permissions. Review default privileges when the migration role creates tables. Set the production runtime DATABASE_URL to that least-privilege login.

Disable the Data API in the dashboard when unused. If another workload requires it, keep Django tables in an unexposed schema or explicitly revoke API roles and enable suitable RLS policies on all exposed tables. Django enforces centre access irrespective of that setting.

## Private student photographs

In the development project, create a private Storage bucket named student-photos. Keep public access disabled. Restrict uploads to image/jpeg and at most 5 MB. Set SUPABASE_URL to the project URL, SUPABASE_STUDENT_PHOTO_BUCKET to the bucket name and SUPABASE_STORAGE_SERVICE_KEY to a backend-only Supabase secret key or legacy service-role key. Keep these in the backend environment. The browser uses the authenticated Django photo route and receives no Storage credential or object URL.

Without Supabase configuration, development uses private files under .local/student-photos. Tests force local storage. Production requires the Supabase adapter. Changing storage backends does not migrate existing files. Copy objects under the same keys before switching a database that already has photographs.

After replacement or removal, failed object deletions stay in a PostgreSQL queue. Run python backend/manage.py cleanup_student_photos with the same database and storage settings to retry. Verify upload, authorized download, replacement and removal using synthetic data in the dedicated development project before rollout.

[Supabase connection and CA instructions](https://supabase.com/docs/guides/database/psql)
