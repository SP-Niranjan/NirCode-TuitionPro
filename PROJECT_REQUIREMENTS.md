# NirCode TuitionPro project requirements

## 1. Technology Stack

Use the following technology stack:

- Frontend: React, TypeScript and Vite
- Styling: Tailwind CSS
- Backend: Python and Django
- REST API: Django REST Framework
- Cloud database: Supabase PostgreSQL
- PostgreSQL driver: Psycopg
- Authentication: Django authentication with secure JWT access and refresh tokens
- File storage: Private Supabase Storage for student photographs and approved uploads
- Version control: Git and GitHub
- Backend testing: Pytest and pytest-django
- Frontend testing: Vitest
- End-to-end testing: Playwright
- Deployment support: Docker

Use stable and compatible open-source dependencies.

Do not use MySQL, MySQL Workbench, SQLite as the application database, Firebase or MongoDB.

Do not introduce mandatory paid services.

## 2. Supabase Configuration

Use Supabase as the primary cloud database provider.

Implement the following:

- PostgreSQL database connectivity through Django ORM.
- Database configuration through environment variables.
- Secure TLS database connections.
- Django-managed database migrations.
- Appropriate indexes, foreign keys and constraints.
- Separate development, testing and production environments.
- Database connection management.
- Secure file storage.
- Database backup and restoration procedures.

Use the Supabase session pooler on port 5432 when the network requires IPv4 compatibility. Obtain the exact connection details from the Supabase dashboard.

Do not connect the React frontend directly to unrestricted database tables.

All application data operations must pass through authenticated Django REST APIs.

Use Django authentication as the primary authentication system. Do not introduce a second, conflicting authentication system.

Disable the Supabase Data API if it is not needed. If any database tables are exposed through it, enforce appropriate Row Level Security and access policies.

Enforce tenant isolation independently in the Django backend.

Use separate least-privilege database roles for application runtime and administrative migrations where practical.

Keep database passwords, storage credentials, privileged Supabase keys and Django secrets exclusively on the backend.

Create a .env.example containing placeholders for:

- DATABASE_URL
- DJANGO_SECRET_KEY
- DJANGO_DEBUG
- DJANGO_ALLOWED_HOSTS
- CORS_ALLOWED_ORIGINS
- SUPABASE_URL
- Backend-only Supabase storage credentials, if required

Never commit actual .env files or credentials to GitHub.

Never request that database passwords or secret keys be pasted into AI conversations.

If Supabase credentials are not yet configured, prepare the configuration and use an isolated local PostgreSQL database for development and testing.

Never run destructive tests against a live Supabase production database.

## 3. Multi-Tenant Architecture

Design the application to support multiple independent tuition centres.

Each tuition centre must have its own:

- Administrators
- Teachers
- Accountants
- Students
- Guardians
- Classes and batches
- Fee structures
- Payments
- Attendance
- Notifications
- Reports
- Branding
- Application settings

All tenant-owned database models and APIs must enforce tenant isolation.

Users must never be able to access another tuition centre's private records by modifying URLs, IDs, API parameters or request bodies.

## 4. User Roles and Permissions

Implement role-based access control for:

### Super Admin

- Manage tuition centres.
- Manage centre administrators.
- Activate or deactivate tuition centres.
- Monitor authorized platform-level statistics.
- Manage application-wide configuration.

### Tuition Centre Administrator

- Manage students.
- Manage teachers and accountants.
- Manage classes and batches.
- Configure fees.
- Manage payments.
- Manage attendance.
- Access financial reports.
- Configure tuition centre settings.

### Teacher

- View authorized student details.
- Mark attendance.
- View attendance history.
- View assigned batches.

### Accountant

- View student information required for billing.
- Manage monthly fees.
- Record payments.
- Track pending fees.
- Generate financial reports.

Implement permission checks on both frontend and backend.

Backend authorization must remain authoritative.

## 5. Student Management

Implement a complete student admission and management module.

Student personal details:

- Automatically generated unique student ID
- Student photograph
- Full name
- Date of birth
- Gender
- School name
- Standard
- Educational board
- Medium of instruction
- Admission date
- Parent or guardian name
- Relationship to student
- Parent mobile number
- Alternative mobile number
- Residential address
- Assigned batch
- Tuition timings
- Student status
- Optional remarks

Supported standards:

- LKG
- UKG
- 1st to 12th standard

Supported educational boards:

- Matriculation
- CBSE
- State Board
- Other configurable boards

Supported mediums:

- Tamil
- English
- Other configurable mediums

Student statuses:

- Active
- Inactive
- Discontinued

Implement:

- Student admission form.
- Student profile page.
- Editing and updating student details.
- Student photograph upload.
- Search by name, student ID and phone number.
- Standard-wise filtering.
- Board-wise filtering.
- Batch-wise filtering.
- Student status filtering.
- Attendance history.
- Fee history.
- Payment history.
- Student data export.
- Safe student archiving.

Protect all student and guardian personal information.

Collect only information necessary for tuition centre operations.

Never permanently delete students with financial history through ordinary student management actions.

## 6. Fee Management

Configure the following default monthly fee structures:

| Standard | Educational Board | Monthly Fee |
|---|---|---:|
| LKG to 5th | Matriculation – Tamil or English medium | ₹200 |
| LKG to 5th | CBSE | ₹500 |
| 6th to 12th | All boards | ₹1,000 |

Allow administrators to configure fees for additional educational boards.

Implement:

- Editable fee structure.
- Standard-wise fee configuration.
- Board-wise fee configuration.
- Medium-wise fee configuration where required.
- Individual student fee customization.
- Discounts.
- Concessions.
- Fee adjustments.
- Monthly billing.
- Configurable payment due dates.
- Previous month pending balances.
- Automatic outstanding balance calculation.
- Fee structure effective dates.
- Historical fee preservation.
- Monthly fee generation history.
- Protection against duplicate monthly fee generation.

Administrators must be able to change the entire fee structure after development without modifying source code or redeploying the application.

Changing future fees must not incorrectly alter previous invoices, payments or historical financial records.

Use exact decimal monetary calculations. Never use floating-point arithmetic for money.

Implement a fully dynamic, database-driven fee management
system.

All default fee amounts are initial seed data only.
Never hardcode fee amounts into application logic.

Authorized administrators must be able to create, edit,
activate, deactivate and schedule fee structures directly
from the administrator dashboard.

Support fee configuration by standard, educational board,
medium, academic year, batch and individual student.

Support recurring monthly fees, optional one-time fees,
discounts, concessions and individual fee overrides.

Maintain effective dates, fee revision history and audit logs.

Generate monthly bills using the applicable fee structure.
Preserve historical invoices, payments and outstanding
balances when fee structures are changed.

Prevent duplicate billing and incorrect retroactive changes.

Store all fee configurations in Supabase PostgreSQL.

No source code changes, application restart or redeployment
must be required when administrators change fee amounts.


## 7. Payment Management

Support payment methods:

- Cash
- UPI
- Bank transfer
- Cheque

Support payment types:

- Full payment
- Partial payment
- Advance payment
- Previous pending fee payment

Store:

- Unique payment reference
- Student ID
- Tuition centre ID
- Payment date
- Applicable billing month
- Payment amount
- Payment method
- Optional transaction reference
- Remaining outstanding balance
- User who recorded the payment
- Payment status
- Optional payment remarks

Implement:

- Payment recording.
- Automatic balance calculation.
- Advance payment allocation.
- Payment history.
- Monthly payment tracking.
- Authorized payment reversals.
- Duplicate payment protection.
- Transaction-safe updates.
- Payment audit trails.
- On-screen payment confirmation.

Do not implement PDF receipts, PDF fee generation or downloadable PDF payment receipts.

## 8. Pending Fees Management

Create a dedicated pending fees module providing:

- Total outstanding fees.
- Monthly pending student list.
- Previous month pending fees.
- Overdue fee tracking.
- Individual student pending balances.
- Parent contact details.
- Standard-wise filtering.
- Batch-wise filtering.
- Month-wise filtering.
- Date-range filtering.
- Search functionality.
- Excel and CSV exports.
- Fee reminder actions.

All pending fee calculations must use actual fee and payment records.

Do not double-count outstanding balances when carrying them into future months.

## 9. Attendance Management

Implement:

- Daily student attendance.
- Batch-wise attendance.
- Standard-wise attendance.
- Individual student attendance.
- Bulk attendance marking.
- Attendance correction with authorization.
- Attendance history.

Attendance statuses:

- Present
- Absent
- Late
- Leave

Provide:

- Today's attendance summary.
- Monthly attendance reports.
- Student attendance percentage.
- Date-range filtering.
- Batch-wise attendance statistics.
- Excel and CSV exports.

Prevent duplicate attendance records for the same student, date and attendance session.

## 10. Parent Notifications

Prioritize notification features that do not require paid APIs.

Implement:

- Manual WhatsApp click-to-chat reminders.
- Pre-filled WhatsApp fee reminder messages.
- Individual student reminders.
- Pending fee notification lists.
- Customizable message templates.
- Tamil reminder templates.
- English reminder templates.
- Attendance notification templates.
- Notification history.
- Reminder preparation and initiation status.

Do not mark a WhatsApp message as delivered unless delivery has been confirmed by an authorized messaging integration.

Prepare optional integration interfaces for:

- Automated SMS.
- WhatsApp Business API.
- Automated payment reminders.

Keep paid messaging integrations disabled by default.

Do not purchase credits, activate paid messaging services or send real messages without authorization.

## 11. Dashboard

Create a professional, responsive dashboard displaying:

- Total students.
- Active students.
- Inactive students.
- Today's attendance.
- Present students.
- Absent students.
- Total expected monthly fees.
- Monthly collected fees.
- Monthly pending fees.
- Total outstanding fees.
- Recent payments.
- Upcoming fee due dates.
- Revenue charts.
- Attendance charts.
- Monthly collection trends.
- Class-wise student distribution.
- Quick-action buttons.

All dashboard statistics must be calculated from real database records.

Do not use hardcoded or fabricated statistics.

## 12. Reports and Analytics

Implement:

- Daily payment reports.
- Monthly collection reports.
- Annual collection reports.
- Pending fee reports.
- Student reports.
- Attendance reports.
- Standard-wise reports.
- Batch-wise reports.
- Discount and concession reports.
- Payment method reports.
- Date-range filtering.
- Excel exports.
- CSV exports.

Financial reports must accurately handle:

- Partial payments.
- Advance payments.
- Previous pending fees.
- Discounts.
- Concessions.
- Adjustments.
- Reversed payments.

## 13. Administration and Settings

Provide configurable application settings for:

- Tuition centre name.
- Tuition centre logo.
- Address.
- Contact number.
- Academic year.
- Fee structures.
- Fee due dates.
- Payment methods.
- Standards.
- Educational boards.
- Mediums.
- Batches.
- Tuition timings.
- User accounts.
- Roles and permissions.
- Notification templates.
- Backup and restoration procedures.

Centre administrators must be able to update authorized settings without developer assistance.

## 14. UI/UX Requirements

Design a modern, professional, original and visually polished interface.

Include:

- Responsive sidebar navigation.
- Mobile navigation.
- Dashboard cards.
- Professional data tables.
- Search bars.
- Advanced filters.
- Pagination.
- Loading indicators.
- Empty states.
- Confirmation dialogs.
- Form validation.
- Success and error notifications.
- Light mode.
- Dark mode.
- Accessible forms and controls.
- Consistent NirCode branding.

The application must support:

- Windows laptops.
- Desktop computers.
- Android mobile phones.
- iPhones.
- Tablets.
- Modern web browsers.

Avoid horizontal scrolling on ordinary mobile screens wherever practical.

## 15. Security Requirements

Implement:

- Secure password hashing.
- JWT authentication.
- Access token expiration.
- Secure refresh token handling.
- Token revocation where appropriate.
- Role-based authorization.
- Tenant isolation.
- Server-side validation.
- SQL injection protection.
- XSS protection.
- CSRF protection where applicable.
- Restricted CORS configuration.
- Login rate limiting.
- Secure session management.
- Audit logging.
- HTTPS support for production.
- Secure environment variables.
- Sensitive information filtering from logs.
- Safe file-upload validation.
- Private student photograph storage.
- Authorized access to photographs through short-lived signed URLs or protected backend endpoints.

Never expose privileged Supabase credentials in frontend code.

Financial changes must be authorized and auditable.

Protect student and guardian information from unauthorized access.

Use synthetic data when developing and testing.

## 16. Database Architecture

Use Supabase PostgreSQL as the authoritative application database.

Design appropriate database entities for:

1. Tuition centres
2. Users
3. Roles and permissions
4. Students
5. Guardians
6. Standards
7. Educational boards
8. Mediums
9. Batches
10. Enrollments
11. Fee structures
12. Monthly fees
13. Fee adjustments
14. Payments
15. Payment allocations
16. Attendance records
17. Notifications
18. Notification templates
19. Application settings
20. Audit logs

Implement:

- UUIDs or suitable unique identifiers.
- Foreign key relationships.
- Database normalization.
- Unique constraints.
- Tenant-scoped indexes and uniqueness.
- Created and updated timestamps.
- Financial transaction integrity.
- Controlled deletion policies.
- Concurrency protection for billing and payments.
- Historical data preservation.

Use PostgreSQL transactions for financial operations.

Use database constraints in addition to application validation.

## 17. Supabase Storage

Use private storage buckets for:

- Student photographs.
- Tuition centre logos.
- Other authorized application documents.

Implement:

- Secure upload and download.
- Tenant-specific file organization.
- File type validation.
- File size limits.
- Image compression where appropriate.
- Private access control.
- Safe file replacement.
- Authorized deletion.

Do not store large images directly in PostgreSQL database fields.

Monitor Supabase storage usage and remain within the selected free plan.

## 18. Backup and Recovery

Implement and document:

- PostgreSQL database backup procedures.
- Secure backup storage.
- Database restoration.
- Separate storage file backup.
- Configuration backup without exposed secrets.
- Git source code recovery.
- Recovery verification.

Use PostgreSQL-compatible backup tools such as pg_dump and pg_restore where appropriate.

Do not depend on paid automated backup features.

Never commit database dumps containing real student records to GitHub.

Never restore backups over an active production database without explicit authorization.

## 19. Project Documentation

Create and maintain:

- AGENTS.md
- README.md
- PROJECT_REQUIREMENTS.md
- ARCHITECTURE.md
- DATABASE_SCHEMA.md
- SUPABASE_SETUP_GUIDE.md
- DEVELOPMENT_PROGRESS.md
- API_DOCUMENTATION.md
- TESTING_GUIDE.md
- SECURITY_GUIDE.md
- DEPLOYMENT_GUIDE.md
- BACKUP_RECOVERY_GUIDE.md
- .env.example
- .gitignore

DEVELOPMENT_PROGRESS.md must contain:

- Completed modules.
- Pending modules.
- Current development phase.
- Modified files.
- Actual test results.
- Known issues.
- Next development task.

Update this file after every verified development phase.

## 20. Development Phases

Follow the development phases in this order.

### Phase 1 — Project Foundation

- Initialize Git.
- Create project architecture.
- Configure React frontend.
- Configure Django backend.
- Configure Supabase PostgreSQL connectivity.
- Prepare database migrations.
- Implement authentication.
- Implement user roles.
- Implement multi-tenant architecture.
- Implement responsive application layout.
- Create foundational automated tests.

### Phase 2 — Student Management

- Student admission.
- Student profiles.
- Guardian information.
- Student photographs.
- Standards and educational boards.
- Batch management.
- Search and filtering.

### Phase 3 — Fees and Payments

- Editable fee structures.
- Monthly billing.
- Fee adjustments.
- Discounts and concessions.
- Payment management.
- Pending fee calculations.
- Payment history.
- Payment reversals.

### Phase 4 — Attendance

- Daily attendance.
- Bulk attendance.
- Attendance history.
- Attendance calculations.
- Attendance reporting.

### Phase 5 — Parent Notifications

- WhatsApp click-to-chat integration.
- Reminder templates.
- Tamil and English messages.
- Notification history.

### Phase 6 — Dashboard and Reports

- Database-driven dashboard.
- Financial reports.
- Attendance reports.
- Excel and CSV exports.
- Charts and analytics.

### Phase 7 — Security and Quality Assurance

- Authentication testing.
- Permission testing.
- Tenant isolation testing.
- Financial calculation testing.
- Concurrency testing.
- Responsive UI testing.
- API integration testing.
- End-to-end testing.
- Bug fixing.

### Phase 8 — Deployment Preparation

- Production configuration.
- Docker configuration.
- Supabase production setup.
- Environment configuration.
- HTTPS requirements.
- Backup and recovery.
- Deployment documentation.
- Final application verification.

Prioritize free hosting options.

Do not purchase hosting, enable paid services or publish the application without approval.

## 21. Free Development Policy

The project must be developed without unnecessary additional expenses.

Use:

- Free and open-source development tools.
- Supabase Free plan.
- Free Git repositories.
- Free testing tools.
- Local development environments.
- Free notification alternatives where practical.

Do not:

- Upgrade Supabase automatically.
- Activate paid APIs.
- Purchase AI credits.
- Require paid dependencies.
- Require paid notification services.
- Introduce mandatory monthly subscriptions.

Monitor free-tier limitations.

Document any limitations that may affect future production usage.

## 22. AI Usage Optimization

Minimize unnecessary AI token consumption.

- Work on one phase at a time.
- Read only relevant project files.
- Avoid repeatedly scanning the entire repository.
- Avoid rewriting completed modules unnecessarily.
- Reuse existing components.
- Keep progress messages concise.
- Maintain development checkpoints.
- Run focused tests during implementation.
- Run integration tests at the end of each phase.
- Verify actual command outputs.
- Avoid indefinite retry loops.
- Never claim tests passed without running them.
- Never mark incomplete features as completed.
- Stop and report genuine blockers.

Maintain Git checkpoints after each successfully verified phase.

## 23. Final Verification Checklist

Before declaring the application complete, verify:

- Supabase PostgreSQL connectivity.
- Frontend and backend integration.
- Authentication.
- User permissions.
- Multi-tenant isolation.
- Student registration.
- Student profile management.
- Secure photograph storage.
- Editable fee structures.
- Monthly fee generation.
- Partial payments.
- Advance payments.
- Discounts and concessions.
- Outstanding fee calculations.
- Payment reversals.
- Attendance management.
- Parent notification functionality.
- Dashboard accuracy.
- Reports and exports.
- Mobile responsiveness.
- Tablet responsiveness.
- Security controls.
- Database backup and recovery.
- Installation instructions.
- Deployment documentation.

Do not leave core features as placeholders, simulated functionality or hardcoded data.
