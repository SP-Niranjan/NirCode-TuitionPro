# Phase 1 API

| Method and route | Purpose |
| --- | --- |
| GET /api/auth/csrf/ | Set the CSRF cookie and return csrfToken. |
| POST /api/auth/login/ | Accept username and password, set a refresh cookie and return access. |
| POST /api/auth/refresh/ | Rotate the refresh cookie and return access. |
| POST /api/auth/logout/ | Revoke the refresh token and clear the cookie. |
| GET /api/me/ | Return the requester and their visible active centres. |
| GET /api/centres/{uuid}/ | Return centre details and the requester's assigned role. |
| PATCH /api/centres/{uuid}/ | Update the centre name and record an audit event. Requires a centre or platform administrator. |

Auth POSTs require X-CSRFToken. Workspace requests require Authorization: Bearer followed by the access JWT. Off-tenant and inactive centre identifiers return 404. An insufficient role at a visible centre returns 403. Field validation failures return 400. Throttling returns 429.

## Phase 2 student management

Routes are relative to /api/centres/{centre_uuid}/ and require bearer authorization.

| Method and route | Purpose |
| --- | --- |
| GET catalog/ | List standards, boards, mediums and available batches. Managers also see available teachers. |
| POST catalog/batches/ or catalog/options/ | Create a batch or an academic option. |
| PATCH catalog/batches/{id}/ or catalog/options/{id}/ | Edit a batch or an academic option. |
| GET students/ | List current students, 20 per page. |
| POST students/search/?page=1 | Filter and search by q, standard, board, medium, batch, status and archived in the JSON body. |
| POST students/ | Admit a student with profile fields and one to five guardian contacts. |
| GET or PATCH students/{uuid}/ | View a role-filtered profile or edit an unarchived profile. |
| POST students/{uuid}/archive/ | Mark a student discontinued and preserve their record. |
| POST students/export/csv/ or students/export/xlsx/ | Export matching students using the search filters in JSON. |
| GET, POST or DELETE students/{uuid}/photo/ | Read JPEG bytes, upload one JPEG or PNG as multipart photo, or remove the photograph. |

Centre and platform administrators manage records and exports. Teachers read limited profiles in assigned batches. Accountants see billing fields and the primary phone. Archived records remain visible to managers through the archived filter. Search terms use request bodies to keep names and phone numbers out of ordinary URL logs.

## Phase 3 fees and payments

Routes are relative to /api/centres/{centre_uuid}/billing/. Amounts are decimal strings and billing months use the first day of the month.

| Method and route | Purpose |
| --- | --- |
| GET setup/ | Load tenant academic options and batches for billing. |
| GET or POST rules/ | List or create fee rules. Administrators only. |
| GET or PATCH rules/{id}/ | View revision history or edit a rule. Administrators only. |
| GET or POST runs/ | List recent billing runs or generate bills for a period. |
| POST students/?page=1 | Find students by name, ID or guardian phone using JSON q. |
| GET students/{uuid}/ | Get bills, outstanding, advance credit and payment history. Optional payment_month filters payment history. |
| POST students/{uuid}/payments/ | Record a payment. Reuse request_id for retries. |
| POST students/{uuid}/payments/{id}/reverse/ | Reverse a payment with a reason. Administrators only. |
| POST students/{uuid}/bills/{id}/adjust/ | Add a charge, discount or concession with a reason. Administrators only. |
| POST pending/ or pending/export/{csv or xlsx}/ | Find unpaid bills and export the filtered result. |

Pending filters are period, standard, batch, q, due_after, due_before and overdue. Earlier outstanding balances are displayed for context and excluded from the filtered bill total to avoid double counting.

## Phase 4 attendance

Routes are under /api/centres/{centre_uuid}/attendance/. Administrators and assigned teachers can mark, view, correct and export their authorized records. Accountants have no attendance access.

| Method and route | Purpose |
| --- | --- |
| GET setup/ and today/ | Load scoped batches, standards, the local date, and today's recorded counts. |
| GET sessions/?batch={id}&date={date} | Load tuition sessions, roster and marks. Accepts an optional standard. |
| POST sessions/ | Mark one student or a list using marks, or send all_present to mark unmarked eligible students. Supply batch, date and optionally a session ID or custom start and end times. |
| POST records/{id}/correct/ | Correct a status or remarks with a reason and the current version. Responds with 409 for stale edits. |
| GET records/{id}/corrections/ | View correction history. |
| POST reports/ and students/{uuid}/ | Run paged general reports or student history. Supports date_from, date_to, batch, standard, status, q and group. |
| POST reports/export/{csv or xlsx}/ | Export the filtered attendance rows or grouped summary. Student history also supports /export/{csv or xlsx}/. |

Report grouping supports day, month, batch, standard and student. Attendance percentages count late as attended and exclude leave and unmarked dates.

## Phase 5 notifications

Routes are under /api/centres/{centre_uuid}/notifications/.

| Method and route | Purpose |
| --- | --- |
| GET setup/ | Return authorized kinds, templates, school filters and status counts. |
| POST candidates/ | Filter eligible sources by kind, billing period, date range, batch, standard or student search. |
| GET guardians/{student_uuid}/{kind}/ | List eligible student guardians and validate their mobile numbers. |
| POST prepare/ | Prepare up to 50 selected sources with a specified template. Each item may select a guardian ID. Returns drafts, duplicate flags and skipped items. |
| POST history/ | Page history by student, dates, kind, status or search. |
| GET history/{id}/ | Retrieve one authorized message preview and recipient. |
| POST history/{id}/open/ | Accept reviewed=true and return the manual WhatsApp URL if the recipient and source are still eligible. |
| POST history/{id}/sent/ | Accept reviewed=true to record staff-reported sending after opening. |
| POST templates/ and PATCH templates/{id}/ | Create or edit an administrator-managed template. |

Teachers are limited to attendance for their current assigned students and batches. Accountants have fee and payment permissions. Administrators also manage templates and announcements. No API operation accepts a manual claim of verified delivery.

## Phase 6 analytics

- GET /api/platform/dashboard/ returns paginated centre-level platform totals to superusers.
- GET /api/centres/{centre_uuid}/analytics/catalog/ returns available report IDs, authorized batches and standards.
- POST /api/centres/{centre_uuid}/analytics/dashboard/ returns role-scoped KPI values, chart series and recent activity.
- POST /api/centres/{centre_uuid}/analytics/reports/{kind}/ returns columns, allowed sort fields, summaries and a page of matching rows.
- POST /api/centres/{centre_uuid}/analytics/reports/{kind}/export/{csv or xlsx}/ exports the same rows and totals.

Filters are date_from, date_to, month (first day), academic_year, standard, batch, student, q and sort. Sorting uses an allowed column key with an optional minus prefix. The page number is a query parameter. Each report uses its relevant date field, such as date of admission, billing period, event date or local attendance date. Monetary API fields are decimal strings. Reports use a read-only snapshot for rows and totals.

## Phase 7 account and centre operations

- POST /api/auth/password/ accepts current_password and new_password under bearer authentication. On success it revokes the account's sessions and requires sign-in again. Logout immediately revokes the current session.
- GET and PATCH /api/centres/{centre_uuid}/settings/ expose centre contact and billing defaults to centre administrators and platform admins.
- GET and POST /api/centres/{centre_uuid}/staff/ allow administrators to list and create centre teachers or accountants. DELETE staff/{id}/ revokes that centre membership without removing the user account.
- GET /api/centres/{centre_uuid}/logo/ serves private logo bytes to authorized centre users. Administrators can POST a multipart photo or DELETE the logo.
- Student billing ledgers retain their whole-ledger totals and now page bills and payments independently using bills_page and payments_page. The arrays contain at most 20 entries each and include paging metadata.
