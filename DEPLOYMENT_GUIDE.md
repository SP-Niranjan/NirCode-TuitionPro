# Deployment planning

Docker, rollout and final staging verification are Phase 8. Serve the built frontend, Django API, platform admin and collected static assets behind a same-origin HTTPS proxy. Configure DJANGO_ENV=production, DJANGO_SECRET_KEY, explicit DJANGO_ALLOWED_HOSTS and the verified PostgreSQL connection. Set proxy security headers only when the proxy is trusted and strips spoofed headers. Review cookie flags, shared rate limiting, database connection budgets, static routes and cloud plan limits before launch.

Keep production separate from development and testing. Run migrations under the authorized migration account. Configure periodic expired refresh-token cleanup. Obtain approval before publishing or enabling paid services.
