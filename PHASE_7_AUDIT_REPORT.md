# Phase 7 security and quality audit

## Verified application scope

| Area | Coverage |
| --- | --- |
| Identity and roles | Four roles, centre assignment and revocation, platform-only administration, JWT expiration, single-use refresh, logout, password changes, disabled accounts, invalid credentials, CSRF and CORS. |
| Students and storage | Admission, guardian privacy, scoped lookup and exports, safe archiving, private photos and logos, image validation and metadata stripping, and denied cross-centre reads and writes. |
| Fees and payments | Default and scheduled fee rules, student overrides, immutable bills, one-time charges, discounts, concessions, exact partial and advance allocations, concurrent retries, reversal history and report reconciliation. |
| Attendance and reminders | Batch scope, bulk marking, checked corrections, attendance rates, actual fee and attendance facts, bilingual drafts and distinct prepared, opened, manually sent and confirmed-delivery states. |
| Dashboard and reports | Scoped statistics, filters, pagination, exact exported totals and spreadsheet formula protection. |

## Fixed issues and performance measurements

- Refresh rotation previously relied on a blacklist check outside a session lock. Login now creates a revocable session. Refresh validates the session and password binding under a database lock. Logout revokes access and refresh together. The browser discards late authentication responses from an older session.
- Replaced process-local login throttling with a PostgreSQL atomic attempt window shared by API and platform logins. Forwarded headers are ignored unless their source is an explicitly trusted proxy.
- Added password change, centre contact and billing defaults, centre-scoped staff provisioning, and privately served centre logos. Added backend enforcement of accepted payment methods and immediate authorization removal when staff membership is revoked.
- Redacted request URLs, submitted values and tracebacks from Django HTTP logs. Remote database connections require verify-full and an existing certificate file. Tests pin libpq to loopback. Production requires a dedicated database login and explicit HTTPS CORS origins.
- Patched Django REST Framework and Pillow after pip-audit flagged 45 advisories in the installed versions. Neither the patched Python audit nor npm audit reported known vulnerabilities.
- Bulk preparation of ten synthetic fee notices used 67 SQL statements before the change and 11 afterward on PostgreSQL 17.12. Guardian and duplicate lookups are now batched, with earlier balances aggregated by PostgreSQL. Student ledgers page bills and receipts independently in batches of 20 and retain whole-ledger totals. This was a query-count comparison, without a production latency or load benchmark.

## Credential and hosting findings

The environment template has placeholders only. The private .env is ignored. A redacted Git history and frontend scan detected no credential signatures. The private DATABASE_URL password delimiter was corrected offline without changing its other settings. Supabase V2 was never contacted or modified in this phase.

The private development connection uses the default privileged PostgreSQL login. V2 Data API grants and dedicated roles were not reverified live. Phase 1 and 2 table grants were checked during the earlier V2 setup, which does not establish access for future tables. Rotation of the previously exposed Supabase password, privileged Storage key and Django signing secret remains unconfirmed.

## Readiness before deployment

- [ ] Confirm credential rotation and replace saved development credentials privately.
- [ ] Provision distinct runtime and migration roles, then verify the exact grants and Storage access in authorized staging.
- [ ] Disable the Supabase Data API or ensure its client roles have no access to all Django tables and sequences.
- [ ] Confirm the production proxy strips user-supplied forwarding headers, then verify redirect, cookie, HTTPS, HSTS and log settings through that proxy. The configuration-only deployment check reported two warnings for HSTS subdomains and preload. The final domain policy has not been selected.
- [ ] Apply pending migrations only after a verified backup and authorization. Based on the last confirmed V2 state, pending migrations are billing 0001–0003, attendance 0001, notifications 0001–0002, students 0003 and workspace 0002–0004.
- [ ] Exercise hosted backup and separate private Storage recovery in a disposable environment. Schedule retention for expired login windows, sessions and Simple JWT blacklist records.
- [ ] Perform external browser/device and assistive-technology testing before public launch. The local width checks use Chrome emulation and are not a certification.

Official automated delivery providers, public deployment, retention automation, certificate and proxy validation on real infrastructure remain later work. No test sent a real message.

## Automated verification

- Pytest on isolated PostgreSQL 17.12: 50 passed. This includes one connected centre workflow from platform setup and role assignments through admission, discounts and credits in the financial regressions, billing and reversal, attendance, a prepared notification, dashboard reconciliation, exports and logout. The tests use synthetic data.
- Vitest: 13 passed. TypeScript and Vite production build passed.
- Playwright in Chrome: 9 passed. The suite exercised the supported 360, 390, 768, 1024 and 1440 px widths, navigation, dark mode, keyboard operation of the password dialog, form feedback, responsive reports and exports. Previous module workflows also passed. WhatsApp was mocked.
- Django system checks and migration drift check passed. The Phase 6 schema upgraded locally, preserving its synthetic centre and applying Phase 7 defaults.
- PostgreSQL custom-format backup and restoration into a fresh isolated database passed. The post-restore SQL verified both centres and their relationships, student and guardian, fee rules, payment allocations, exact outstanding amount, attendance and prepared notification.
- Dependency verification passed with no known vulnerabilities reported by npm audit or the patched Python audit. Redacted source, build and Git checks found no credentials.
