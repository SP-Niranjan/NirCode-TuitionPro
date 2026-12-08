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
