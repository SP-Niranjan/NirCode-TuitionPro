# Architecture

React and Tailwind render the workspace. Vite proxies Django endpoints during local development. Use a same-origin reverse proxy in deployment. Django REST Framework owns data access and authorization. Psycopg connects Django ORM to PostgreSQL. Use the Supabase session pooler when IPv4 is necessary, with hostname and certificate verification. Local PostgreSQL is the offline development option.

Django manages user identities. The browser keeps short-lived JWT access tokens in memory and rotating refresh tokens in HttpOnly cookies. Django validates CSRF for cookie-authenticated operations. Current membership is resolved on each centre-scoped request. Platform administration is restricted to Django superusers.

Phase 2 adds student profiles, guardian contacts and academic catalogs. Django resolves teacher access through batch assignment and limits accountant fields to billing needs. Photo uploads are decoded and re-encoded before private storage. Django serves the bytes after authorizing the profile and records deferred object cleanup in PostgreSQL. Phase 3 will use exact decimal calculations, charge snapshots, unique billing keys, row locks for allocations and reversing ledger entries. Subsequent phases follow the roadmap in PROJECT_REQUIREMENTS.md.

## Phase 3 billing rules

Fees are database records. The four initial rules implement the three default prices. Administrators can update rules in Fees and payments. The most specific eligible monthly rule wins, ordered by student, batch, board, medium, academic year, standard coverage and effective start. The latest-created rule breaks a complete tie. One-time rules are scheduled for their start month and selected once per name per bill. A run records students without an applicable rule for follow-up.

Bill values and line descriptions are captured at generation. A revision changes future generation and leaves existing bill amounts intact. Discounts and concessions apply to the unpaid portion of a bill. Payment allocations clear the preferred bill first if supplied, then the oldest outstanding bills. Excess credit carries forward. Reversal preserves the original payment and allocations and removes them from balance calculations. Every mutation locks the relevant student or centre where needed.

## Phase 4 attendance

Attendance uses batch sessions scheduled by local date and start time, with tuition timings and batch name snapshotted on creation. Existing records preserve the standard captured when marked. New marks are accepted on the batch's configured tuition days. The server locks the batch and affected roster rows for bulk writes, and PostgreSQL uniquely constrains session identity and student/session pairs. Identical mark retries are safe. Updates go through a versioned correction with a reason and before/after audit data.

Attendance percentage is (Present + Late) / (Present + Late + Absent) × 100, rounded to two decimal places. Leave and unmarked or non-instructional dates are excluded. A zero denominator displays an em dash. Counts are student-session marks, so two sessions on one day may contribute two marks for the same student. Teachers see attendance only for their assigned batches and students currently in those batches. Administrators retain access to historical marks after students move or archive.

Phase 5 can use the internal attendance notification context, which exposes attendance identifiers, date, status and version. Attendance does not dispatch messages.

## Phase 5 parent notifications

The Notifications workspace prepares drafts from unpaid monthly bills, posted payments or recorded attendance. Monthly and previous month default to their respective calendar months. Upcoming covers due dates from today through seven days ahead. Attendance summaries default to month-to-date. Bulk preparation stages drafts for separate review and manual handling. Search and filters travel in POST bodies.

Message templates use an allowlisted set of single-brace variables. The application stores plain-text snapshots of rendered messages and their authorized guardian recipients. A preparation shows a duplicate warning for the same type, source and recipient and reuses an identical draft while it remains prepared. Before issuing the click-to-chat URL, Django verifies the current guardian and applicable financial or attendance facts. Staff must review the recipient and message and confirm permission to contact the guardian.

The application records a WhatsApp handoff separately from staff-reported sending. Delivery confirmation requires a verified event from an official provider. The future WhatsApp Business and SMS provider interface is unregistered, and this phase contains no automated dispatch or delivery callback.

## Phase 6 analytics

Analytics queries the existing application tables. Dashboard counts use current enrollment status, and today's attendance uses the centre's local date even when a trend filter is selected. Teachers see assigned students, assigned-batch attendance and attendance notifications. Accountants receive finance and fee notification analytics. Superusers have a separate read-only platform overview and can open the existing platform administration to manage centres.

Cash collections include receipts by payment date and subtract reversals on their recorded reversal date. A later reversal does not move the original receipt into another period. Allocation and outstanding reports use the current billing ledger, including eligible advance allocations and excluding reversed allocations. Expected amounts are net billed amounts after charges, discounts and concessions. Financial totals use PostgreSQL and Python decimals and travel as exact strings. Chart coordinates are display-only.

Academic year filters constrain the June-to-May reporting window. Bill queries also use the stored academic year. Attendance reuses the Phase 4 denominator. Notification activity counts preparation, opening, staff-reported sending and delivery on their separate event dates. Opening WhatsApp does not count as delivery.

CSV and XLSX exports use the same scoped report query, filters, sort and totals as the UI, with the totals appended after detail rows. Untrusted text is neutralized for spreadsheets. Chart.js is bundled locally under its MIT license. Charts include accessible names and an expandable data table.
