# Tests

Use a disposable local PostgreSQL instance with a dedicated login allowed to create test databases. Create tuitionpro_test and set TEST_DATABASE_URL in .env to its URI. Pytest creates and drops test_tuitionpro on that same instance. Tests reject remote hosts and other database names.

```powershell
Push-Location .\backend
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.test_settings
Pop-Location
Push-Location .\frontend
npm.cmd test
npm.cmd run build
Pop-Location
```

For Playwright, set a unique synthetic test password in TUITIONPRO_E2E_PASSWORD in both terminals, then seed and run Django on the disposable test database:

```powershell
.\.venv\Scripts\python.exe .\backend\manage.py migrate --settings=config.test_settings
.\.venv\Scripts\python.exe .\backend\manage.py shell --settings=config.test_settings -c "exec(open('backend/tests/seed_browser.py', encoding='utf-8-sig').read())"
.\.venv\Scripts\python.exe .\backend\manage.py runserver 127.0.0.1:8000 --settings=config.test_settings
```

Run Vite locally in another terminal. From frontend in the test terminal, install Playwright Chromium once with npx.cmd playwright install chromium, then run npm.cmd run test:e2e. Set PLAYWRIGHT_CHANNEL=chrome to use an installed Chrome instead. Reseed before repeating the browser suite.
