# Database schema

Phase 1 migrations create UUID centres with unique slugs, memberships with unique user/centre pairs and role constraints, and audit events indexed by centre and occurrence. Django creates user, session, and refresh-token blacklist tables.

| Phase | Planned entities and invariants |
| --- | --- |
| 2 | Student, Guardian, AcademicOption, Batch, PhotoDeletion. Enrollment fields live on Student; standards are constrained choices. AcademicOption stores tenant-scoped boards and mediums. Guardian contacts belong to a student. |
| 3 | FeeStructure, FeeRevision, MonthlyFee, FeeAdjustment, Payment, PaymentAllocation, PaymentReversal. Unique tenant/student/period billing key and payment reference. Decimal amounts, effective-date pricing and immutable billing snapshots. |
| 4 | AttendanceSession and AttendanceRecord. Unique student/session membership; sessions scoped to batch and local date. |
| 5 | NotificationTemplate and Notification. Tenant visibility and distinct preparation, initiation and confirmed delivery states. |
| 6–8 | Tenant settings, reporting indexes and audited operational procedures. |

Use UUID or stable identifiers for public resources, UTC timestamps, and tenant-local calendar dates. Add database constraints alongside application validation. Use protected foreign keys for financial history.

The student UUID and generated code are stable. PostgreSQL enforces unique codes and a centre-scoped admission fingerprint derived from normalized name, date of birth and primary guardian phone. Archiving preserves the student and guardian rows, changes their status to discontinued and records an archive timestamp. The photo field stores only a private object key. Replaced or removed keys remain in PhotoDeletion until cleanup succeeds.

Phase 3 adds FeeRule, FeeRevision, BillingRun, MonthlyBill, BillCharge, FeeAdjustment, Payment and PaymentAllocation. MonthlyBill is unique per student and period. Payment uses a unique receipt and a centre-scoped retry key and deduplicates nonblank external references per centre and payment method. Fee adjustments and reversals retain the original financial records and their audit trail.

Phase 4 adds Session, Record and Correction. Session is unique per batch, date and start time. Record is unique per student and session, which also fixes the date. Session and student foreign keys preserve history. Each correction keeps the actor, reason, timestamp, and before and after status and remarks. A record version protects against concurrent or stale corrections.

Phase 5 adds Template and Notice. Templates belong to a centre and carry a category, language and active flag. Notices reference the centre, student and template, and snapshot the guardian ID, name, normalized digits, rendered message and relevant source facts. The guardian ID snapshot does not prevent profile edits. The system checks it against the current guardian before opening a draft. Preparation, opening, reported sending and confirmed delivery use distinct timestamps and states. Centre/date and centre/student/source/recipient indexes support history and duplicate warnings.

Phase 6 uses the existing student, attendance, billing and notification tables. It adds centre/date indexes on student admissions and payment receipts, plus a partial centre/reversal timestamp index for reversed payments. It introduces no report copies or financial data changes. Reports aggregate actual events by local date and preserve the Phase 3 allocation ledger as the source of outstanding balances.

Phase 7 adds LoginSession and LoginWindow. A JWT session has an absolute expiry and optional revocation time. The login window stores a keyed client-address digest, start timestamp and attempt count, never the raw address. Centre records now store contact details, a default academic year, allowed payment methods and an optional private logo key. No financial data migrations are involved.

Phase 8 has no new schema migration. The release role script uses a 35-table Django allowlist. The migration role owns those objects and their owned sequences. The runtime role has DML and sequence usage on application relations, and read-only access to Django migration history. DDL, truncation and Data API grants are excluded. See [Supabase setup](SUPABASE_SETUP_GUIDE.md) for live findings and the approved rollout procedure.
