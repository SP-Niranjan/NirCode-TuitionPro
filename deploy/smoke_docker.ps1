$ErrorActionPreference = 'Stop'
$docker = Get-Command docker -ErrorAction SilentlyContinue
if (-not $docker) { throw 'Docker CLI is unavailable.' }
& docker info --format '{{.OSType}}'
if ($LASTEXITCODE) { throw 'Docker engine is unavailable.' }

$name = 'tuitionpro-smoke-' + [Guid]::NewGuid().ToString('N')
$root = Split-Path -Parent $PSScriptRoot
$check = @'
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from time import sleep

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def status(path, secure=True):
    headers = {"Host": "release.invalid"}
    if secure:
        headers["X-Forwarded-Proto"] = "https"
    try:
        with build_opener(NoRedirect()).open(Request("http://127.0.0.1:8000" + path, headers=headers), timeout=7) as response:
            return response.status
    except HTTPError as exc:
        return exc.code

for attempt in range(20):
    try:
        if status("/health/live/") == 200:
            break
    except OSError:
        sleep(1)
else:
    raise RuntimeError("The local container did not become live")
assert status("/health/live/", secure=False) == 301
assert status("/health/ready/") == 503
assert status("/") == 200
assert status("/app/students") == 200
assert status("/static/admin/css/base.css") == 200
assert status("/api/nonexistent/") == 404
print("Network-isolated production container smoke passed.")
'@

& docker build --tag tuitionpro:local-smoke $root
if ($LASTEXITCODE) { throw 'Docker image build failed.' }
$releaseSmokeSecret = [Guid]::NewGuid().ToString('N') + [Guid]::NewGuid().ToString('N')
& docker run --rm --detach --network none --name $name `
    --env "DJANGO_SECRET_KEY=$releaseSmokeSecret" --env 'DJANGO_ALLOWED_HOSTS=release.invalid' `
    --env 'TRUSTED_PROXY_NETWORKS=127.0.0.1' --env 'PORT=8000' `
    --env 'DATABASE_URL=postgresql://smoke@127.0.0.1:1/tuitionpro_test' `
    --env 'DATABASE_SSLROOTCERT=/etc/ssl/certs/ca-certificates.crt' tuitionpro:local-smoke
if ($LASTEXITCODE) { throw 'Docker container startup failed.' }
try {
    $check | & docker exec -i $name python -
    if ($LASTEXITCODE) { throw 'Docker container smoke failed.' }
} finally {
    & docker stop $name | Out-Null
}
