# NirCode TuitionPro release report

Phase 8 prepares the final release from checkpoint `571219e`. Local verification and a live read-only Supabase audit are complete. Public deployment is pending.

## Implemented features

| Area | Capabilities |
| --- | --- |
| Workspace and authentication | Four roles, multi-centre access, centre and staff administration, branding, JWT renewal and revocation, password changes, rate limiting and audit events. |
| Students | Admission, generated student IDs, guardian details, private photos, standards, academic options, batches, historical status and safe archiving, search and CSV/XLSX export. |
| Billing | Dynamic scheduled rules and student overrides, recurring and one-time fees, discounts, concessions, idempotent monthly runs, immutable billing history and pending fee lists. |
| Payments | Exact decimal accounting, partial and advance payments, allocations, receipts on screen, reversals, reconciliation and audit history. |
| Attendance | Scheduled sessions, individual and bulk marking, mark-all-present, corrections with audit history, summaries and exports. |
| Parent reminders | Bilingual templates and drafts from live application records, manual WhatsApp handoff, duplicate warnings and separate preparation, opening, sent and delivery states. |
| Dashboard and reporting | Role-scoped metrics, 31 report options, responsive charts and accessible data tables, filters, pagination and CSV/XLSX. |
| Release | Gunicorn and WhiteNoise, Docker and Compose, Render Blueprint, configurable HTTPS API origin, private/no-store APIs, production static and SPA routing, liveness and readiness, and backup and permissions runbooks. |

## Stack and architecture

React, TypeScript, Vite, Tailwind and Chart.js render the workspace. Django REST Framework owns authentication, tenant and role checks, reports, and authorized file delivery. PostgreSQL supplies transactions, constraints and indexed access. Supabase Storage holds private objects, with only object keys in PostgreSQL. Gunicorn hosts the API and compiled SPA behind TLS ingress. The Render Static Site configuration is also available.

Database design uses tenant-scoped UUIDs and foreign keys, uniqueness for student admission, bill periods, payment retry identities and attendance marks, and audit records for corrections and reversals. Monetary values use decimals. See [architecture](ARCHITECTURE.md) and [database schema](DATABASE_SCHEMA.md).

## Verification

- Isolated PostgreSQL 17.12 on synthetic fixtures. Pytest passed 52 tests and Django found no migration drift. All 43 migrations applied to the fresh database. The custom-format backup restored successfully into a second isolated database and passed tenant and financial assertions.
- Vitest passed 13 tests. Playwright passed 9 Chrome tests, including responsive widths, student and billing workflows, attendance, notification preview, reports and account security. Messaging was mocked. TypeScript and the optimized Vite build passed under Node 22. The optional HTTPS origin was compiled in and an unrelated synthetic environment value was excluded.
- Production Django smoke verified trusted proxy handling, HTTPS redirect, HSTS, CSRF cookie, SPA routes, generated frontend and collected admin assets, and uncached API errors. The deployment check reported W005 and W021 for the final domain's optional HSTS subdomain and preload policies. Render and Compose YAML parsed and the start script passed shell syntax verification. Docker and Render execution remain unverified on this Windows workstation.
- The role SQL was executed twice on a disposable local schema. It removed mock Supabase API privileges, allowed an audited runtime insert through a sequence, denied runtime schema creation, truncation and migration-history updates, and preserved the restored ledger relationships.
- npm audit and pip-audit found zero known package vulnerabilities after updating the local pip installer. The production image definition upgrades pip before installing release dependencies.
- The private environment is excluded from Git. A redacted scan covered 221 existing Git blobs, the release source and frontend artifacts. The scan found no saved credential values or matching credential signatures.

## Supabase and security findings

The saved database and Storage references match. Independently map that reference to the named V2 dashboard project before applying changes. Django successfully opened the configured PostgreSQL connection over client TLS with verify-full and `SELECT 1`. The live catalog reported 35 tables, 147 constraints, 137 indexes, and all 43 migrations consistent with the checkout. No migrations were pending. The backend-only Storage key successfully retrieved private `student-photos` bucket metadata.

The pooler-to-PostgreSQL leg reported TLS disabled. Each Data API role had grants on 15 public tables. The saved environment uses the privileged default PostgreSQL login. Dedicated runtime and migration roles are prepared in SQL and still require cloud approval. Credential rotation remains unconfirmed, and previously exposed credentials should be treated as compromised. Storage upload, retrieval, live role and tenant behavior and live financial reconciliation remain pending. Cloud access in Phase 8 was read-only.

## Handoff and maintenance

1. Privately confirm the V2 project reference and credential rotation. Verify backups before performing any approved cloud permissions or TLS changes. [Supabase setup](SUPABASE_SETUP_GUIDE.md) · [Backup and recovery](BACKUP_RECOVERY_GUIDE.md)
2. Approve and apply SSL enforcement and the role plan. Review Data API settings and verify the grants, both TLS legs and runtime role again. The live migration plan is empty. Future schema changes require separate approval.
3. Approve synthetic Storage operations and verify authorized and unauthorized application paths. Confirm ledger and tenant checks in an isolated restore or approved staging.
4. Approve public hosting and private repository linking separately. Follow the [deployment guide](DEPLOYMENT_GUIDE.md) for hosting, secure administrator initialization and post-deploy verification. Render free instances suspend when idle, share a monthly runtime allowance, and have usage limits. Review Supabase and Render quotas and billing before launch.
5. Schedule restore drills, review storage and database capacity, track dependency advisories and expired authentication records, and test releases through staging. Review database grants and the Data API after every schema change.

## Final pre-deployment rehearsal

The read-only audit confirmed that database and Storage both matched the supplied NirCode-TuitionPro-V2 dashboard reference. Client-to-pooler verify-full, direct database TLS and private Storage metadata checks passed. The pooler-to-database connection reported TLS disabled. Credential retirement remains unconfirmed. The private environment and release source passed the redacted credential checks.

The encrypted V2 database archive restored into isolated PostgreSQL 17.12. All 35 table counts, 43 migration identities, schema counts and billing, payment, reversal and allocation checks matched the read-only source snapshot. The Storage inventory contained zero objects. The DPAPI backup is scoped to the Windows user profile. Before launch, create and rehearse a portable encrypted recovery copy with a separately managed key. [Backup and recovery](BACKUP_RECOVERY_GUIDE.md)

Each Data API role had grants on 15 public tables. Public RLS was disabled on all 35 tables, and Storage RLS was enabled on all 10 Storage tables. The catalog showed no policies in either schema. Two zero-row REST probes were denied at the database layer, and GraphQL returned 404. The application uses no Data API client. Confirm dashboard exposure and other consumers before approving a Data API change, then recheck Storage independently.

The revised permission plan removed mock API grants and prohibited runtime deletion of financial rows in local PostgreSQL. The role plan ran twice successfully, and 13 focused Pytest checks passed. The synthetic Storage round-trip passed its dry-run gate. The Docker smoke script passed syntax validation. Docker and WSL were unavailable, so image build and container runtime verification remain pending.

Approvals are required to enable Supabase SSL enforcement during a maintenance window, disable the Data API after confirming other consumers, apply the migration/runtime role and grant SQL, and upload and clean up one synthetic Storage object. Production hosting requires separate approval. All work in V2 for this rehearsal was read-only.

Subsequent authorization covered the reviewed roles and Storage round-trip in V2, with Data API disablement conditional on confirming other consumers. Execution stopped because rotation and retirement of the exposed credentials remain unconfirmed. SSL enforcement still needs a maintenance-window dashboard change and a fresh two-leg TLS check. The latest hardening run made no cloud changes.

The project owner subsequently confirmed retirement of the exposed credentials. The restarted audit matched the V2 project reference and authenticated to private Storage, but both PostgreSQL endpoints rejected the saved replacement database credentials. PostgreSQL authentication and both TLS legs must be reverified before applying the reviewed changes. No cloud changes were made in the restarted run.

The corrected private URI now passes Django `SELECT 1` with verify-full. The saved database and Storage project references match the intended V2 project. Client-to-pooler TLS and direct TLS passed. The pooler-to-PostgreSQL leg is still unencrypted. The 43 migrations and private bucket metadata were reverified, and each Data API role still has grants on 15 public tables. The cloud role changes and Storage round-trip remain gated on TLS enforcement. Data API disablement additionally requires confirmation of other consumers.

The verified V2 archive was exported as AES-256 OpenPGP. Decryption matched the prior PostgreSQL archive byte-for-byte, and restore catalog inspection passed. The earlier full isolated restore and ledger reconciliation used the same underlying archive. The separately stored recovery passphrase remains Windows-profile bound. Off-machine escrow and rehearsal remain outstanding.

A fresh local run passed 52 Pytest, 13 Vitest and 9 Playwright tests, migration drift checks, the production frontend build and the Django production WSGI smoke. Deployment checks continued to report only HSTS subdomains and preload policy warnings. This checkpoint records locally verified preparation and the remaining cloud blockers.
