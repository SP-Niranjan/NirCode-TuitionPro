# Architecture

React and Tailwind render the workspace. Vite proxies Django endpoints during local development. Use a same-origin reverse proxy in deployment. Django REST Framework owns data access and authorization. Psycopg connects Django ORM to PostgreSQL. Use the Supabase session pooler when IPv4 is necessary, with hostname and certificate verification. Local PostgreSQL is the offline development option.

Django manages user identities. The browser keeps short-lived JWT access tokens in memory and rotating refresh tokens in HttpOnly cookies. Django validates CSRF for cookie-authenticated operations. Current membership is resolved on each centre-scoped request. Platform administration is restricted to Django superusers.

Phase 2 adds student profiles, guardian contacts and academic catalogs. Django resolves teacher access through batch assignment and limits accountant fields to billing needs. Photo uploads are decoded and re-encoded before private storage. Django serves the bytes after authorizing the profile and records deferred object cleanup in PostgreSQL. Phase 3 will use exact decimal calculations, charge snapshots, unique billing keys, row locks for allocations and reversing ledger entries. Subsequent phases follow the roadmap in PROJECT_REQUIREMENTS.md.

## Phase 3 billing rules

Fees are database records. The four initial rules implement the three default prices. Administrators can update rules in Fees and payments. The most specific eligible monthly rule wins, ordered by student, batch, board, medium, academic year, standard coverage and effective start. The latest-created rule breaks a complete tie. One-time rules are scheduled for their start month and selected once per name per bill. A run records students without an applicable rule for follow-up.

Bill values and line descriptions are captured at generation. A revision changes future generation and leaves existing bill amounts intact. Discounts and concessions apply to the unpaid portion of a bill. Payment allocations clear the preferred bill first if supplied, then the oldest outstanding bills. Excess credit carries forward. Reversal preserves the original payment and allocations and removes them from balance calculations. Every mutation locks the relevant student or centre where needed.
