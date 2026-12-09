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

### Live Supabase preflight

- The saved DATABASE_URL still has an unescaped password delimiter. A read-only check encoded it in memory and verified Django could reach the Supabase Session pooler using SSL verify-full. SELECT 1 succeeded. The private environment file was left as supplied.
- The inventory found 76 unexpected non-managed relations across public and ntp_test, including existing academic and account tables and an ntp_test migration table. The target was not empty. Stopped before applying migrations or changing database records. A live migration plan and live verification of Phase 1 and Phase 2 tables, authentication and tenant isolation were not completed. The local PostgreSQL verification above still applies.
- The configured Storage URL was not a matching Supabase project API origin. Skipped the authenticated storage request. The private student-photos bucket and whether the target is the intended development project remain unverified.
- Resume only with a confirmed development target, corrected connection settings and a verified migration plan. Phase 3 has not started.

### NirCode-TuitionPro-V2 preflight

- The project-root private configuration still points to a previously configured Supabase database project. Its saved database URI contains an unescaped delimiter, and the Storage URL is not a valid matching Supabase project API origin.
- Stopped before connecting to a database or sending the Storage key. SSL, SELECT 1, the table inventory, migrations and the private student-photos bucket could not be verified for V2. No migrations or remote writes were attempted. Phase 3 remains on hold.

### NirCode-TuitionPro-V2 live verification

- The database and Storage API project references matched. Django connected to the Supabase Session pooler with SSL verify-full and SELECT 1 returned 1. The saved DATABASE_URL still contains an unescaped password delimiter. The check encoded it in memory; the private file was not changed.
- The preflight found 46 Supabase-managed relations and no application relations. Reviewed and committed 33 existing Phase 1 and Phase 2 forward migrations. Verified 20 Django tables and no pending migrations.
- Supabase would grant API roles default access to new public tables. Within the migration transaction, revoked those grants on the newly created Django tables and sequences and verified that anon, authenticated and service_role have no effective access to them. Existing Supabase-managed objects and their privileges were left intact.
- Authenticated Storage listing succeeded. Created student-photos because it was missing, then verified its private bucket metadata. No student photographs were uploaded.
- No existing records were deleted, no database was reset, and Phase 3 has not started.

## Phase 3 — Fees and payments

Implemented tenant-scoped fee rules, audit revisions, billing runs, immutable charge snapshots, adjustments, payment receipts and allocations, reversals, pending balances and filtered CSV and Excel exports. The workspace exposes the fee setup, monthly billing, pending fees and student ledgers to the appropriate roles. Staff can reach fee and payment history from student profiles.

### Verification

- Isolated PostgreSQL 17.12 only. Both Phase 3 migrations applied locally and the migration drift check reported no changes.
- Pytest: 21 passed, covering default prices, scheduled overrides, one-time fees, duplicate billing, historical snapshots, partial and advance payments, concessions, previous balances, reversals, concurrent retries, exports and tenant permission checks.
- Vitest: 8 passed. TypeScript and the Vite production build passed.
- Playwright with Chrome: 5 passed, including monthly billing, partial payment and reversal through the responsive workspace and regression coverage for Phases 1 and 2.
- The private V2 database and Storage project references match, and the CA path exists. The saved DATABASE_URL still has an unescaped password delimiter. The private file and live Supabase database were left unchanged. No Phase 3 migration or automated test ran against V2.

### Changed files and next phase

Added backend/billing, migrations, billing tests and frontend billing views. Updated the existing student profile navigation, export helper and reference documentation. The next phase is attendance. Phase 4 has not started.

## Phase 4 — Attendance management

Added batch sessions and tuition timings, individual and bulk marks, mark-all-present for unmarked students, four statuses, optional remarks, versioned corrections with audit history, student attendance history, a centre workspace summary, and filtered CSV and Excel reports. Administrators have centre-level authority. Teachers are limited to assigned batches and authorized students. Accountants have no attendance access.

Attendance percentage counts present and late in the numerator and present, late and absent in the denominator. Leave, unmarked sessions and non-instructional dates are excluded. A zero denominator has no percentage. The internal attendance notification context prepares Phase 5 integration. No messages were sent.

### Verification

- PostgreSQL 17.12 isolated locally with synthetic records. Phase 4 migrated from a Phase 3 billing schema and preserved the seeded fee rules. Migration drift check passed.
- Pytest: 25 passed, including concurrent marks, uniqueness, bulk and individual marks, role and tenant boundaries, corrections, percentage and exports, plus previous-phase regressions.
- Vitest: 10 passed. TypeScript and Vite production build passed.
- Playwright with Chrome: 6 passed, including mark, correct and monthly export on the attendance interface and regression coverage for authentication, student profiles and payment reversal.
- Restored .env.example to placeholders, checked Git exclusion of .env, and preserved the prior modified template in a Git-ignored local copy. The private .env was left unchanged. Its saved database URI still needs any literal at-sign in the password percent-encoded as %40. No automated tests or migrations reached Supabase V2.

### Changed files and next phase

Added backend/attendance, its PostgreSQL migration and tests, attendance workspace and API, browser coverage, and attendance navigation in the centre workspace and student profiles. Updated the API and schema documentation. Phase 5 parent notifications have not started.

## Phase 5 — Parent notifications and reminders

Implemented role-scoped fee, payment, attendance and announcement drafts, individual and bulk preparation, English and Tamil templates, guardian mobile validation, duplicate warnings, preview, copy, manual WhatsApp links and searchable notification history. The server uses current ledger and attendance data, checks that the reviewed recipient and source are still valid, and keeps preparation, opening, staff-reported sending and confirmed delivery separate. Optional official provider contracts are unregistered. No real messages were sent.

### Verification

- PostgreSQL 17.12 isolated locally. Both Phase 5 migrations applied from the Phase 4 schema and backfilled six templates for a pre-existing centre. Migration drift check passed.
- Pytest: 38 passed. Coverage includes actual balances and payments, Tamil and English rendering, attendance, phone formatting, URL encoding, tenant and role boundaries, duplicate drafts, changed sources and accurate status transitions.
- Vitest: 11 passed. TypeScript and the Vite production build passed.
- Playwright with Chrome: 7 passed. WhatsApp navigation was mocked. The suite verified preview, deliberate opening, manual status and history, responsive widths and regressions for Phases 1–4.
- The environment template contains placeholders and the private .env is ignored and absent from Git history. Tests used synthetic data. No tests, migrations or writes reached Supabase V2.

### Changed files and next phase

Added backend/notifications, its migrations and tests, the Notification workspace and browser tests, and updated the schema, architecture and API documentation. Phase 6 has not started.

## Phase 6 — Dashboard, reports and analytics

Added centre and platform dashboards, Chart.js visualizations with accessible data tables, and 31 report options covering finance, student enrollment, attendance and notifications. Tenant and role permissions apply to metrics, reports and exports. Financial analytics separate payment-day receipts and reversal-day deductions from the live bill allocation ledger. Reports include server-side filters, sort, pagination, exact totals and formula-safe CSV and XLSX exports.

### Verification

- Isolated PostgreSQL 17.12. Both index migrations applied from the Phase 5 schema. Verified existing fee rules and notification templates remained present. Migration drift check passed.
- Pytest: 41 passed, including cash and allocation separation, advances, reversals, discounts and concessions, attendance rates, lifecycle dates, exposure across roles and tenants, exact export totals and CSV/XLSX formula protection.
- Vitest: 13 passed. TypeScript and the Vite production build passed. npm reported zero known vulnerabilities at dependency installation.
- Playwright with Chrome: 8 passed. Verified database-backed charts, filtered report export and layout widths of 390, 768 and 1366 pixels. Phases 1–5 passed their browser regressions using synthetic records and a mocked WhatsApp handoff.
- The environment template contains placeholders. The private environment stayed ignored and unchanged. No test, migration or write reached Supabase V2.

### Changed files and next phase

Added backend/reporting, dashboard and reporting UI, local tests and PostgreSQL indexes. Updated shared spreadsheet sanitization, fee display for signed amounts, the API documentation, architecture and schema. Phase 7 has not started.

## Phase 7 — Security, integration and recovery

Implemented revocable JWT sessions, locked refresh rotation, shared PostgreSQL login throttling, self-service password changes, request-log redaction, trusted proxy controls, HTTPS and database configuration checks. Added scoped centre settings, staff account management, private logos and accepted payment methods. Optimized bulk reminder preparation from 67 to 11 SQL statements for ten notices and paginated billing histories. Updated Django REST Framework and Pillow to patched versions.

### Verification

- Isolated PostgreSQL 17.12: 50 Pytest tests passed. The complete synthetic centre workflow and the cross-tenant API matrix passed.
- Vitest: 13 passed. TypeScript and Vite production build passed.
- Playwright: 9 passed, including 360, 390, 768, 1024 and 1440 px width checks, keyboard password dialog, and regression workflows for students, billing, attendance, reminders and reports.
- Django system and migration drift checks passed. The Phase 6 schema upgrade passed. A synthetic PostgreSQL dump restored into a new database and retained the tested financial, attendance, notification and tenant relationships.
- pip check, pip-audit and npm audit passed after upgrades. The production configuration check reported two HSTS policy warnings for subdomains and preload. Redacted Git and frontend scans detected no credentials.
- Corrected the saved private database password delimiter offline. The private .env is ignored and the template contains placeholders. Supabase V2 was not contacted or modified. The current development database login is privileged and credential rotation remains unconfirmed.

### Changed files and next phase

Updated authentication, centre and billing settings, notifications, dependency floors, frontend controls, migrations, tests and security documentation. See PHASE_7_AUDIT_REPORT.md for pending Supabase migrations, deployment prerequisites and open verification items. Phase 8 has not started.

## Phase 8 — Release preparation and read-only integration verification

Prepared Gunicorn and WhiteNoise production hosting, Docker and Compose, a Render Blueprint, backend environment templates, SPA routing and optional HTTPS API origin, liveness and readiness, and private/no-store API responses. Documented the release, database grants, credential rotation, backups, recovery and rollout. Public hosting remains pending approval.

- Local PostgreSQL 17.12 passed 52 Pytest tests, the 43-migration fresh install, migration drift checks and synthetic backup/restore reconciliation. The SQL role plan passed two applications to a disposable local schema, with a runtime sequence insert and grant boundary checks.
- Vitest passed 13 tests, Playwright passed 9 tests and TypeScript/Vite production build passed. Django production smoke verified proxy handling, HTTPS, HSTS, CSRF, SPA routes, health, API 404s and static assets. W005 and W021 remain pending the domain's HSTS policy. Docker/Render execution awaits Linux/hosting verification.
- npm and Python dependency audits passed after updating pip. The environment template contains placeholders. The private environment remains ignored and intact. A redacted scan covered Git history, release source and frontend artifacts.
- Live Django SELECT 1 succeeded over verify-full with client TLS. Database and Storage project references matched, and authenticated bucket metadata confirmed private `student-photos`. Independent dashboard display-name confirmation remains pending.
- Live PostgreSQL showed 35 public tables, 147 constraints, 137 indexes and all 43 migrations applied consistently, with zero pending. Each Data API role held privileges on 15 public tables, and the pooler-to-database TLS indicator was false. The saved connection is privileged. No remote writes, migrations, permission changes, photos or messages were performed.
- Before hosting, confirm credential rotation and the dashboard project, verify backups, obtain approval for SSL enforcement, Data API restrictions, dedicated roles and synthetic Storage operations, and verify the hosted proxy and runtime. See [FINAL_PROJECT_REPORT.md](FINAL_PROJECT_REPORT.md).

## Final pre-deployment security rehearsal

- Continued from `2da3e51`. The supplied NirCode-TuitionPro-V2 dashboard reference matched the configured database and Storage endpoints. Saved the reference in the Git-ignored private environment and preserved its other entries. Retirement of the previously exposed database password, Storage key and Django signing secret remains unconfirmed. The placeholder and redacted source, history and build checks passed.
- Django `SELECT 1` passed over verify-full. The client-to-session-pooler leg used TLS, while the pooler-to-database leg reported plaintext. Direct database TLS passed on both the client and server and was used for the backup. All 43 migrations remain applied with no pending migrations.
- Created a DPAPI CurrentUser encrypted database archive under ignored `.local/v2-backups/`, verified its checksum and restored it on isolated PostgreSQL 17.12. Compared all 35 table counts, 43 migration identities, schema counts and exact ledger totals and allocation consistency with the same live read-only snapshot. The Storage object inventory was empty across V2, and the app bucket remained private. This backup restores under the current Windows profile. A portable encrypted recovery copy still needs an independently stored key.
- Each Data API role retains grants on 15 public tables. The 35 public tables have no RLS or policies, and the 10 Storage tables have RLS with no policies. No public sequence grants were detected for those roles. The zero-row REST probes received database privilege denials for migration history and payments. The GraphQL schema probe returned 404. Confirm the dashboard exposure settings and other project consumers before an approved Data API change.
- Rehearsed the updated runtime and migration role SQL twice on isolated PostgreSQL 17.12. The test verified billing deletion denial, scoped runtime DML, runtime sequence use, migration history protection, and removal of Data API privileges. All 13 focused Pytest Storage, student and billing tests passed. The synthetic cloud Storage round-trip passed its dry-run gate. Cloud writes require separate approval.
- Docker CLI and engine and WSL were unavailable on the workstation. The network-isolated container smoke script passed syntax validation and awaits execution on a Docker host. No live permissions, SSL settings, records or Storage objects were changed. No public deployment was made.

The approved hardening run stopped at the credential prerequisite. The dashboard project reference is verified, but there is no confirmation that all three exposed credentials were replaced and retired. A successful connection would establish only that the configured credential works. The last TLS audit showed an unencrypted pooler-to-PostgreSQL leg. The verified Windows-bound backup remains available. The portable copy, remote changes, test rerun and new checkpoint remain pending.

On 9 December 2026, the project owner confirmed that the previously exposed credentials were replaced and retired. The updated settings still matched the V2 dashboard reference, and the replacement Storage key successfully read private bucket metadata. Both the session pooler and the direct PostgreSQL endpoint rejected password authentication for the saved database configuration. The hardening run stopped at that prerequisite. No cloud changes, Storage object operations, portable backup, regression rerun or new checkpoint followed.

After the session-pooler URI was updated again, the project reference and private Storage metadata checks passed. The pooler still rejected password authentication. The direct connection also failed, and PostgreSQL `SELECT 1` and TLS verification remain pending. No hardening changes were made.

The hidden-prompt configuration utility subsequently saved a working URI. Django verified the saved V2 project reference and passed read-only `SELECT 1` with verify-full. The client-to-pooler connection used TLS, and the pooler-to-PostgreSQL leg still reported TLS disabled. Direct PostgreSQL TLS and private Storage metadata checks passed. There were 43 applied migrations, with none pending, and each Data API role retained grants on 15 public tables. Cloud writes remain paused pending SSL enforcement. Disabling the Data API also requires confirmation about other V2 consumers.

Created and decrypted an AES-256 OpenPGP copy of the previously restore-tested V2 backup. The recovered archive matched byte-for-byte and passed `pg_restore --list`. The passphrase is stored separately under the current Windows profile. Off-machine recovery still needs independent key escrow and a second-host drill.

Fresh isolated checks passed with 52 Pytest, 13 Vitest and 9 Playwright tests. The production frontend build, migration drift check and production WSGI smoke passed. Django deployment checks reported only the two existing HSTS policy warnings W005 and W021. No live permission changes, synthetic Storage writes, real messages or public deployments were performed.
