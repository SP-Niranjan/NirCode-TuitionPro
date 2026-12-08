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
