# Architecture

React and Tailwind render the workspace. Vite proxies Django endpoints during local development. Use a same-origin reverse proxy in deployment. Django REST Framework owns data access and authorization. Psycopg connects Django ORM to PostgreSQL. Use the Supabase session pooler when IPv4 is necessary, with hostname and certificate verification. Local PostgreSQL is the offline development option.

Django manages user identities. The browser keeps short-lived JWT access tokens in memory and rotating refresh tokens in HttpOnly cookies. Django validates CSRF for cookie-authenticated operations. Current membership is resolved on each centre-scoped request. Platform administration is restricted to Django superusers.

Phase 2 will add private photo access through Django. Phase 3 will use exact decimal calculations, charge snapshots, unique billing keys, row locks for allocations and reversing ledger entries. Subsequent phases follow the roadmap in PROJECT_REQUIREMENTS.md.
