# Security

Django hashes passwords with Argon2. JWT access expires after five minutes. Refresh tokens rotate, are blacklisted on use and logout, and use an HttpOnly, Strict same-site cookie. The browser holds access tokens in memory. Disable accounts or change compromised passwords to revoke existing access. An already issued access token otherwise expires on its original schedule after logout.

Every active centre request resolves current membership from PostgreSQL. Browser role checks govern interface controls. Do not use request-supplied tenant IDs to infer permissions. Validate ownership of every related resource in future tenant endpoints. Django ORM parameterizes database queries.

Expose the same-origin app behind HTTPS and configure explicit allowed hosts and origins. Keep .env, tokens, CA data, secret keys and privileged storage credentials out of Git and logs. Use shared rate limiting and a trusted client-IP policy before adding API workers. Never expose student media as public files. Phase 2 will add authorization and validation before private storage access.
