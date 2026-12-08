# Database schema

Phase 1 migrations create UUID centres with unique slugs, memberships with unique user/centre pairs and role constraints, and audit events indexed by centre and occurrence. Django creates user, session, and refresh-token blacklist tables.

| Phase | Planned entities and invariants |
| --- | --- |
| 2 | Student, Guardian, StudentGuardian, Standard, Board, Medium, Batch, Enrollment. Unique tenant/student code and tenant-validated foreign keys. Archive students with history. |
| 3 | FeeStructure, FeeRevision, MonthlyFee, FeeAdjustment, Payment, PaymentAllocation, PaymentReversal. Unique tenant/student/period billing key and payment reference. Decimal amounts, effective-date pricing and immutable billing snapshots. |
| 4 | AttendanceSession and AttendanceRecord. Unique student/session membership; sessions scoped to batch and local date. |
| 5 | NotificationTemplate and Notification. Tenant visibility and distinct preparation, initiation and confirmed delivery states. |
| 6–8 | Tenant settings, reporting indexes and audited operational procedures. |

Use UUID or stable identifiers for public resources, UTC timestamps, and tenant-local calendar dates. Add database constraints alongside application validation. Use protected foreign keys for financial history.
