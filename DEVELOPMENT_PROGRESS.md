# Development progress

## Phase 1 — Project foundation

Phase 1 was verified with isolated local PostgreSQL at checkpoint 726ef93.

### Completed

- Initialized a new Git repository and recorded the corrected requirements, architecture, schema and roadmap.
- Built the React, TypeScript, Vite and Tailwind workspace with responsive navigation, theme switching, centre selection and authorized name edits.
- Configured Django, DRF, Psycopg and PostgreSQL, including migrations, separate test settings and verified TLS requirements for remote database connections.
- Implemented JWT sign-in, rotation and logout, CSRF validation, login throttling, platform administration, centre-scoped roles and rename audit events.
- Documented local setup, Supabase configuration, API endpoints, testing, security, deployment planning and backup planning.

### Verified results

- Windows tools: Python 3.12.10, Node 26.13.1, npm 11.20.0 and Git 2.56.1. Verified psql, pg_dump and pg_restore from the checksum-verified portable PostgreSQL 17.12 package.
- Django migrations applied to PostgreSQL 17.12. The migration drift check reported no changes.
- Pytest: 8 passed, including authentication, cross-tenant access, role restrictions, throttling and database TLS configuration checks.
- Vitest: 4 passed. TypeScript and Vite production build passed. npm reported zero dependency vulnerabilities at installation and pip check reported no broken requirements.
- Playwright with Chrome: 2 passed using the running React and Django apps backed by PostgreSQL. Covered sign-in, centre switching and edits, refresh after reload, logout, teacher scope, theme switching and viewport widths of 1440, 768 and 390 pixels.

### Changed files

- backend/config contains PostgreSQL, web and security settings.
- backend/workspace contains migrations, tenant logic, models, the REST API and platform administration.
- backend/tests and frontend/e2e contain synthetic API and browser test cases.
- frontend/src and frontend tooling contain the workspace, JWT client and frontend tests.
- Root files contain setup and operational guides, configuration placeholders and Git ignore rules.

### Pending modules and known limits

Live Supabase connectivity remains unverified because no project credentials were configured. Private Storage integration belongs to the student and settings work. Deferred phases also include fees, payments, attendance, reminders, dashboards, reports, broader QA, Docker and deployment. The current throttle uses a process-local cache. Configure proxy handling and shared rate limiting before a multi-worker deployment.

The next development task is Phase 2 student admissions, guardians, student profiles, standards, boards, batches, search and private photograph handling.

## Phase 2 — Student management

Implemented and verified against isolated PostgreSQL 17.12 with synthetic data. Admission generates a stable student code and validates profile fields, tenant-owned references and duplicates. The student workspace supports guardian records, board and medium setup, batch schedules and teacher assignments, student statuses, search, filters, paging, profile editing, safe archiving, and CSV and Excel exports. Teacher access is limited to assigned batches and accountant access to billing fields. Administrators can manage records and export the roster.

Photographs are validated and re-encoded, stored privately, and served through authorized Django endpoints. Local upload, read, replacement and removal were exercised. The Supabase Storage HTTP contract was tested with a mocked gateway. Live Supabase PostgreSQL and Storage remain unverified. No live services were used during verification.

### Verification

- Pytest on PostgreSQL 17.12: 16 passed.
- PostgreSQL upgrade from the Phase 1 workspace migration: passed, including backfill of all five default boards and mediums. Migration drift check reported no changes.
- Vitest: 6 passed. TypeScript and Vite production build passed. pip check reported no broken requirements.
- Playwright with Chrome: 4 passed. The suite covered Phase 1 sign-in and permissions, student admission and editing, file upload and authorized rendering, removal, phone search, both exports, archive visibility, and desktop, tablet and mobile widths.

### Changed files and next phase

The students Django app and migrations, the workspace navigation and student frontend, PostgreSQL and Playwright tests, and the environment and setup documentation were updated. Fee structures and billing, payment and attendance history are deferred to their scheduled phases. Phase 3 has not started.
