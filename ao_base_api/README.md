# ao_base_api — Odoo 18 JWT API Base Module

Professional REST API foundation for Odoo 18. Provides JWT authentication, rotational refresh tokens, role-based authorization, multi-company support, standardized responses, exception handling, rate limiting, audit logging, and FCM push notifications.

---

## Table of Contents

- [Module Structure](#module-structure)
- [File-by-File Explanation](#file-by-file-explanation)
  - [Root Files](#root-files)
  - [Data & Security](#data--security)
  - [Models (Database Layer)](#models-database-layer)
  - [Utils (Shared Infrastructure)](#utils-shared-infrastructure)
  - [Controllers (HTTP Layer)](#controllers-http-layer)
- [Unified Response Format](#unified-response-format)
- [Exception Handling Map](#exception-handling-map)
- [Authentication Flow](#authentication-flow)
- [Decorator Stacking Order](#decorator-stacking-order)
- [Multi-Company Support](#multi-company-support)
- [Active Session Management](#active-session-management)
- [Rate Limiting](#rate-limiting)
- [Request Audit Logging](#request-audit-logging)
- [FCM Notification Service](#fcm-notification-service)
- [System Parameters](#system-parameters)
- [Feature Module Architecture](#feature-module-architecture)
- [Usage Examples](#usage-examples)
- [Setup & Testing](#setup--testing)

---

## Module Structure

```
ao_base_api/
├── __init__.py                          # Root imports + post_init_hook
├── __manifest__.py                      # Module metadata, PyJWT + firebase-admin deps
│
├── config/
│   └── firebase_credentials.json        # Firebase service account credentials
│
├── data/
│   ├── ir_config_parameter.xml          # 8 system parameters
│   └── cron.xml                         # 2 daily crons (token purge + log purge)
│
├── security/
│   ├── ao_base_api_security.xml         # "API Manager" group definition
│   └── ir.model.access.csv             # ACL for api.refresh.token + api.request.log
│
├── models/                              # DATABASE LAYER
│   ├── __init__.py
│   ├── api_refresh_token.py             # Token storage + session tracking + rotation
│   ├── api_request_log.py               # Audit log model
│   └── res_users.py                     # Adds _get_group_xml_ids() helper
│
├── utils/                               # SHARED INFRASTRUCTURE
│   ├── __init__.py
│   ├── response.py                      # Unified JSON response builders
│   ├── jwt_handler.py                   # JWT encode/decode/validate
│   ├── exception_handler.py             # Global Odoo exception → HTTP status mapping
│   ├── auth_decorator.py                # @jwt_required + @authorize decorators
│   ├── rate_limiter.py                  # In-memory sliding-window rate limiting
│   ├── request_logger.py               # @log_request audit decorator
│   └── notification.py                  # FCM push notification service
│
└── controllers/                         # HTTP LAYER
    ├── __init__.py
    ├── base.py                          # ApiController base class
    ├── auth_controller.py               # login, refresh, logout, logout-all
    └── session_controller.py            # list sessions, revoke session
```

---

## File-by-File Explanation

### Root Files

#### `__init__.py`
Imports the three packages (`models`, `controllers`, `utils`) and defines `_post_init_hook(env)`. The hook runs once on first install and generates a random 64-character hex JWT secret key. This ensures no one accidentally deploys with the placeholder secret.

#### `__manifest__.py`
- **depends**: `['base']` — minimal dependency, no extra Odoo modules required.
- **external_dependencies**: `PyJWT` (JWT tokens), `firebase_admin` (FCM notifications).
- **post_init_hook**: `'_post_init_hook'` — auto-generates JWT secret.
- **application**: `False` — this is a library module, not a standalone app.

---

### Data & Security

#### `data/ir_config_parameter.xml`
Defines 8 system parameters with `noupdate="1"` (only set on first install, admin can customize without revert on upgrade):

| Key | Default | Purpose |
|-----|---------|---------|
| `ao_base_api.jwt_secret_key` | `CHANGE-ME-...` (overridden by hook) | HMAC signing key |
| `ao_base_api.jwt_algorithm` | `HS256` | JWT algorithm |
| `ao_base_api.access_token_expiry_minutes` | `30` | Access token TTL |
| `ao_base_api.refresh_token_expiry_days` | `7` | Refresh token TTL |
| `ao_base_api.rate_limit_enabled` | `True` | Toggle rate limiting |
| `ao_base_api.log_retention_days` | `30` | Days to keep audit logs |
| `ao_base_api.firebase_credentials_path` | (empty) | Path to Firebase JSON |
| `ao_base_api.notification_enabled` | `False` | Toggle FCM |

#### `data/cron.xml`
Two daily scheduled actions:
1. **Purge Expired Refresh Tokens** — calls `api.refresh.token._cron_purge_expired()`. Deletes tokens that are both revoked AND expired, or expired for >30 days.
2. **Purge Old Request Logs** — calls `api.request.log._cron_purge_old_logs()`. Deletes logs older than `log_retention_days`.

#### `security/ao_base_api_security.xml`
Creates a single group: **API Manager** (under Technical Settings category). Members can view/manage refresh tokens and read audit logs.

#### `security/ir.model.access.csv`
| Model | Group | Read | Write | Create | Delete |
|-------|-------|------|-------|--------|--------|
| `api.refresh.token` | System Admin | Yes | Yes | Yes | Yes |
| `api.refresh.token` | API Manager | Yes | Yes | Yes | Yes |
| `api.request.log` | System Admin | Yes | Yes | Yes | Yes |
| `api.request.log` | API Manager | Yes | Yes | No | No |

Controllers use `sudo()` to bypass ACL when performing token operations programmatically.

---

### Models (Database Layer)

#### `models/api_refresh_token.py` — `api.refresh.token`

The most complex model. Each record represents one session/device.

**Fields:**

| Field | Type | Purpose |
|-------|------|---------|
| `token` | Char (indexed) | SHA-256 hash of the raw refresh token |
| `user_id` | Many2one → res.users | Token owner (cascade delete) |
| `expires_at` | Datetime | When this token expires |
| `is_revoked` | Boolean | Soft revocation flag |
| `device_info` | Char | Client-provided device name |
| `ip_address` | Char | Client IP at creation/refresh |
| `user_agent` | Char | Browser/client user agent |
| `last_used_at` | Datetime | Updated on each token refresh |
| `created_at` | Datetime | Token creation time |
| `parent_token_id` | Many2one → self | The token this was rotated from |

**Key Methods:**

- `_generate_raw_token()` — uses `secrets.token_urlsafe(64)` for cryptographic randomness.
- `_hash_token(raw)` — SHA-256 hash. Raw tokens are NEVER stored in the database.
- `create_refresh_token(user_id, ...)` — creates a new token, returns the raw string (only time it's available).
- `validate_and_rotate(raw_token, ...)` — **the core rotation logic**:
  1. Hash the raw token
  2. Check if a REVOKED match exists → **theft detection** → revoke ALL user tokens
  3. Find valid (non-revoked, non-expired) match
  4. Revoke old token, create new one with `parent_token_id` link
  5. Return `(new_raw_token, user_record)`
- `revoke_token(raw)` — single token revocation (logout).
- `revoke_all_user_tokens(user_id)` — revoke everything (logout-all).
- `get_active_sessions(user_id)` — returns all non-revoked, non-expired sessions.
- `_cron_purge_expired()` — cleanup cron.

#### `models/api_request_log.py` — `api.request.log`

Simple audit log model with fields: `endpoint`, `method` (Selection: GET/POST/PUT/PATCH/DELETE/OPTIONS), `user_id`, `ip_address`, `status_code`, `duration_ms`, `request_body` (sanitized), `response_summary`, `created_at`, `user_agent`.

The `_cron_purge_old_logs()` method deletes logs older than the configured retention period.

#### `models/res_users.py` — extends `res.users`

**Fields added:**
- `fcm_token` (Text) — Firebase Cloud Messaging device token. Stored on the user (not employee) because notifications are a platform concern. Employees are linked to users via `user_id`, so any module can access `user.fcm_token` or `employee.user_id.fcm_token`.

**Methods added:**
- `_get_group_xml_ids()` — iterates through the user's `groups_id` and returns a list of their external XML IDs (e.g., `['base.group_user', 'stock.group_stock_manager']`). Used by:
  - `JWTHandler.encode_access_token()` to embed roles in JWT claims
  - `@authorize` decorator to check user permissions against required roles

---

### Utils (Shared Infrastructure)

#### `utils/response.py` — Unified Response Builders

All API responses use the **same JSON shape**:

```json
{
    "success": true/false,
    "message": "Human-readable message",
    "data": <any payload or null>,
    "errors": <error details or null>
}
```

**Functions:**
- `success_response(data=None, message='Success', status=200, headers=None)` — sets `success: true`, `errors: null`
- `error_response(message='Error', errors=None, status=400)` — sets `success: false`, `data: null`
- `paginated_response(data, total, page=1, per_page=20, message='Success')` — adds `pagination` object

All return `werkzeug.wrappers.Response` with `Content-Type: application/json`. Uses `json.dumps(body, default=str)` to handle `datetime`, `date`, and `Decimal` objects automatically.

**Why not `type='json'` routes?** Odoo's JSON type returns JSON-RPC format (`{"jsonrpc": "2.0", "result": ...}`) which is not what REST API clients expect.

#### `utils/jwt_handler.py` — JWT Operations

`JWTHandler` class (all classmethods):

- `_get_secret()` / `_get_algorithm()` / `_get_access_expiry_minutes()` — read config from `ir.config_parameter`.
- `encode_access_token(user_id, roles)` — creates JWT payload: `{uid, roles, type: "access", iat, exp}`, signs with HMAC.
- `decode_access_token(token)` — validates signature + expiry, returns payload dict. Raises `jwt.ExpiredSignatureError` or `jwt.InvalidTokenError`.
- `get_user_from_request()` — extracts `Authorization: Bearer <token>` header → decodes JWT → fetches `res.users` record → returns `(user, payload)`. Raises `InvalidTokenError` on any failure.

#### `utils/exception_handler.py` — Global Exception Mapping

`@handle_exceptions` decorator wraps controller methods with a try/except that maps exceptions:

| Exception | HTTP Status | Error Type |
|-----------|-------------|-----------|
| `jwt.ExpiredSignatureError` | 401 | `TokenExpired` |
| `jwt.InvalidTokenError` | 401 | `InvalidToken` |
| `odoo.exceptions.AccessDenied` | 401 | `AccessDenied` |
| `odoo.exceptions.AccessError` | 403 | `AccessError` |
| `odoo.exceptions.MissingError` | 404 | `MissingError` |
| `odoo.exceptions.ValidationError` | 422 | `ValidationError` |
| `odoo.exceptions.UserError` | 400 | `UserError` |
| `odoo.exceptions.RedirectWarning` | 400 | `RedirectWarning` |
| `psycopg2.IntegrityError` | 409 | `IntegrityError` |
| Any other `Exception` | 500 | `InternalError` |

Error response format:
```json
{
    "success": false,
    "message": "AccessError",
    "data": null,
    "errors": {
        "type": "AccessError",
        "detail": "You do not have access to this resource"
    }
}
```

#### `utils/auth_decorator.py` — Authentication & Authorization

**`@jwt_required`**
- Extracts `Authorization: Bearer <token>` header
- Decodes and validates the JWT
- Fetches the `res.users` record
- Sets `request.jwt_user` (user record) and `request.jwt_payload` (dict) on the request
- Returns 401 if token is missing, expired, or invalid

**`@authorize(roles=['group.xml_id'])`**
- Must be stacked AFTER `@jwt_required`
- Reads `request.jwt_user`, calls `_get_group_xml_ids()`
- Checks if user belongs to **at least one** of the specified groups
- Returns 403 with "Insufficient permissions" if not
- **Checks live DB**, not JWT claims — group changes take effect immediately

#### `utils/rate_limiter.py` — In-Memory Rate Limiting

`@rate_limit(max_requests=60, window_seconds=60, key='ip')`

- **Sliding window** — stores timestamps in a global dict, prunes old ones per request
- **Key modes**: `'ip'` (by client IP), `'user'` (by authenticated user ID), `'ip+endpoint'` (by IP + route)
- **429 response** with `Retry-After` header and `errors.retry_after` field
- **Toggle** via `ao_base_api.rate_limit_enabled` system parameter
- **Auto-cleanup** every 1000 requests to prevent memory growth
- **Resets on server restart** (acceptable for this approach)
- **Thread-safe** — uses `threading.Lock`

#### `utils/request_logger.py` — Audit Logging Decorator

`@log_request`
- Records: endpoint, method, user_id, IP, status_code, duration_ms, sanitized request body, response summary, user_agent
- **Sanitizes sensitive fields** before logging: `password`, `passwd`, `secret`, `token`, `access_token`, `refresh_token`, `api_key`, `credit_card`, `cvv`, `pin` → replaced with `***REDACTED***`
- Creates `api.request.log` records via `sudo().create()`
- Failures in logging don't affect the API response (caught and warned)

#### `utils/notification.py` — FCM Push Notification Service

Replaces the scattered Firebase code from `ao_attendance_app_api`.

**Key design:**
- **Lazy initialization** — Firebase SDK only loads when first notification is sent, not at module import. Prevents crashes if credentials are missing.
- **Graceful degradation** — returns `False` if Firebase not configured, logs a warning.
- **Proper logging** — uses `_logger` instead of `print("///...")`

**`NotificationService` class (all static methods):**

- `_get_user_topic(user)` — generates topic from Odoo login: `user_{login_without_domain}` (lowercase, dots → underscores). Same pattern as `ao_attendance_app_api`.
- `clean_html(html_content)` — strips HTML using `odoo.tools.html2plaintext`, cleans excessive newlines.
- `send_to_topic(topic, title, body, data=None)` — sends to one FCM topic. Returns message ID or `False`.
- `send_to_tokens(tokens, title, body, data=None)` — multicast to device tokens. Returns `BatchResponse` or `False`.
- `send_to_user(user, title, body, data=None)` — sends to one Odoo user via their auto-generated topic.
- `send_to_users(users, title, body, data=None)` — batch send to multiple users. Returns list of `{user_id, login, success, response/error}`.

---

### Controllers (HTTP Layer)

#### `controllers/base.py` — `ApiController` Base Class

All feature controllers inherit from this instead of `http.Controller`.

**Class attributes:**
- `API_VERSION = 'v1'`
- `API_PREFIX = '/api/v1'`

**Helper methods:**
- `_get_json_body()` — safe JSON body parsing, returns `{}` on failure
- `_get_client_ip()` — client IP from request
- `_get_user_agent()` — User-Agent header (truncated to 500 chars)
- `_get_pagination_params(default_page, default_per_page, max_per_page)` — extracts `page`/`per_page` from query string, returns `(page, per_page, offset)` tuple

#### `controllers/auth_controller.py` — Auth Endpoints

| Method | Endpoint | Auth | Rate Limit | Description |
|--------|----------|------|-----------|-------------|
| POST | `/api/v1/auth/login` | none | 5/min/IP | Login with email + password |
| POST | `/api/v1/auth/refresh` | none | 10/min/IP | Rotate refresh token |
| POST | `/api/v1/auth/logout` | JWT | — | Revoke specific refresh token |
| POST | `/api/v1/auth/logout-all` | JWT | — | Revoke all user tokens |

**Login flow:**
1. Parse `{login, password, device_info}` from body
2. Validate credentials via `request.session.authenticate()` (Odoo's built-in)
3. Generate JWT access token (contains uid + roles)
4. Create refresh token (SHA-256 hashed in DB, with device/IP/UA metadata)
5. Kill Odoo session (`request.session.logout(keep_db=True)`) — we use JWT only
6. Return both tokens + user info

#### `controllers/session_controller.py` — Session Management

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/auth/sessions` | List all active sessions (device, IP, last used, `is_current` flag) |
| DELETE | `/api/v1/auth/sessions/<id>` | Revoke a specific session (own sessions only) |

---

## Unified Response Format

Every API endpoint returns the same JSON shape:

```json
// ✅ Success (200)
{
    "success": true,
    "message": "Products retrieved",
    "data": [{"id": 1, "name": "Widget"}],
    "errors": null
}

// ❌ Error (400)
{
    "success": false,
    "message": "Validation failed",
    "data": null,
    "errors": {"login": ["This field is required"]}
}

// ❌ Odoo Exception (403)
{
    "success": false,
    "message": "AccessError",
    "data": null,
    "errors": {"type": "AccessError", "detail": "You don't have access"}
}

// ✅ Paginated (200)
{
    "success": true,
    "message": "Success",
    "data": [...],
    "errors": null,
    "pagination": {
        "page": 1,
        "per_page": 20,
        "total": 100,
        "pages": 5
    }
}
```

---

## Authentication Flow

```
1. POST /api/v1/auth/login  {"login": "user@email.com", "password": "***"}
   → Rate limit: 5 requests/min per IP
   → Odoo validates credentials
   → JWT access token created (30min TTL, uid + roles + company_id + company_ids)
   → Refresh token created (7 day TTL, SHA-256 hashed in DB)
   → Session metadata saved (device_info, ip_address, user_agent)
   → Odoo session killed (JWT-only from here)
   ← {access_token, refresh_token, user, companies: {default_company_id, allowed_companies}}

2. GET /api/v1/products  [Authorization: Bearer <token>]  [X-Company-Ids: 1,3]
   → @jwt_required → extract + validate JWT → set request.jwt_user
   → @jwt_required → parse X-Company-Ids header → validate against token boundary
   → @jwt_required → set request.jwt_company, request.jwt_companies, allowed_company_ids context
   → @authorize → check user groups against required roles
   → @handle_exceptions → catch any Odoo exception → proper HTTP status
   → @rate_limit → check (100/min per user)
   → Controller: env = _get_env_with_company() → Odoo record rules filter by company
   → @log_request → audit entry
   ← {success: true, data: [...]}  (only data from companies 1 and 3)

3. POST /api/v1/auth/refresh  {"refresh_token": "<raw_token>"}
   → Hash raw token, find non-revoked match in DB
   → Revoke old token → create new token (rotation)
   → Update session metadata (last_used_at, IP, user_agent)
   → Generate fresh access token (with updated company_ids from user)
   ← {access_token, refresh_token (new), expires_in}

4. THEFT DETECTION: If revoked refresh token is reused
   → ALL user tokens revoked immediately
   ← 401 "Token reuse detected. All sessions have been revoked."
```

---

## Decorator Stacking Order

The correct order from outermost to innermost:

```python
@http.route(...)          # 1. Odoo route registration
@jwt_required             # 2. Authentication (sets request.jwt_user)
@authorize(roles=[...])   # 3. Authorization (checks groups)
@handle_exceptions        # 4. Exception catching
@rate_limit(...)          # 5. Rate limiting
@log_request              # 6. Audit logging (innermost)
def endpoint(self, **kw):
    ...
```

**Why this order?**
- `@jwt_required` must run before `@authorize` (need user first)
- `@handle_exceptions` wraps the business logic to catch Odoo errors
- `@rate_limit` runs inside exception handler so 429 errors are logged
- `@log_request` is innermost so it captures the final status code

---

## Multi-Company Support

Built-in generic multi-company support that works with Odoo's native record rules and `allowed_company_ids` context.

### How It Works

1. **JWT token** contains the user's `company_id` (default) and `company_ids` (all allowed) — this is the **max boundary** set at login time.
2. **Each request** can optionally send an `X-Company-Ids` header to narrow which companies' data to access.
3. **`@jwt_required`** validates the requested companies are within the token's boundary, then sets `allowed_company_ids` in the Odoo env context.
4. **Odoo record rules** (e.g. `[('company_id', 'in', company_ids)]`) automatically filter data to the active companies.

### Login Response

The login endpoint returns the user's company information:

```json
{
    "success": true,
    "data": {
        "access_token": "...",
        "refresh_token": "...",
        "user": {"id": 2, "name": "John", "email": "john@example.com"},
        "companies": {
            "default_company_id": 1,
            "allowed_companies": [
                {"id": 1, "name": "Main Company"},
                {"id": 3, "name": "Branch Office"},
                {"id": 5, "name": "Subsidiary"}
            ]
        }
    }
}
```

### Per-Request Company Selection

Use the `X-Company-Ids` header to control which companies' data you see:

```bash
# See data from ALL allowed companies (default — no header needed)
curl -H "Authorization: Bearer <token>" \
     http://localhost:8069/api/v1/products

# See data from company 1 only
curl -H "Authorization: Bearer <token>" \
     -H "X-Company-Ids: 1" \
     http://localhost:8069/api/v1/products

# See data from companies 1 and 3 simultaneously
curl -H "Authorization: Bearer <token>" \
     -H "X-Company-Ids: 1,3" \
     http://localhost:8069/api/v1/products

# Trying to access a company not in your token → 403
curl -H "Authorization: Bearer <token>" \
     -H "X-Company-Ids: 1,99" \
     http://localhost:8069/api/v1/products
# → {"success": false, "errors": {"type": "AuthorizationError", "detail": "Company IDs [99] are not in your allowed companies"}}
```

### Request Attributes Set by `@jwt_required`

| Attribute | Type | Description |
|-----------|------|-------------|
| `request.jwt_user` | `res.users` record | Authenticated user |
| `request.jwt_company` | `res.company` record | Active company (first in allowed list, or user's default) |
| `request.jwt_companies` | `res.company` recordset | All companies active for this request |

### Controller Usage

Use `_get_env_with_company()` in controllers to get an env with the correct user + company context:

```python
class ProductController(ApiController):

    @http.route('/api/v1/products', type='http', auth='none',
                methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    def get_products(self, **kw):
        env = self._get_env_with_company()

        # This search automatically respects allowed_company_ids
        # via Odoo record rules — no manual company filtering needed
        products = env['product.product'].search([])

        return success_response(data=[
            {'id': p.id, 'name': p.name, 'company_id': p.company_id.id}
            for p in products
        ])
```

### How It Integrates with Odoo Record Rules

Odoo models with `company_id` fields typically have record rules like:

```xml
<record id="product_comp_rule" model="ir.rule">
    <field name="domain_force">[('company_id', 'in', company_ids)]</field>
</record>
```

The `company_ids` variable in these rules is automatically populated from the `allowed_company_ids` context that `@jwt_required` sets. **You don't need to add company filters to your search domains** — Odoo handles it automatically.

### Creating Records

When creating records, the `company_id` defaults to `env.company` (the first company in the allowed list):

```python
env = self._get_env_with_company()
# company_id will default to request.jwt_company (first in X-Company-Ids or user's default)
new_product = env['product.product'].create({'name': 'Widget'})
```

To create in a specific company:

```python
env = self._get_env_with_company()
new_product = env['product.product'].with_company(specific_company_id).create({'name': 'Widget'})
```

---

## Active Session Management

Each refresh token record doubles as a session tracker. Sessions store:
- **device_info** — client-provided (e.g., "iPhone 15 Pro", "Chrome on Windows")
- **ip_address** — captured from the HTTP request
- **user_agent** — captured from headers
- **last_used_at** — updated on each refresh
- **is_current** — response flag matched by IP + User-Agent

Users can:
- **List** all their active sessions: `GET /api/v1/auth/sessions`
- **Revoke** individual sessions: `DELETE /api/v1/auth/sessions/<id>`
- **Revoke all** sessions: `POST /api/v1/auth/logout-all`

---

## Rate Limiting

In-memory sliding window, no external dependencies.

```python
@rate_limit(max_requests=5, window_seconds=60, key='ip')     # Login: 5/min per IP
@rate_limit(max_requests=100, window_seconds=60, key='user')  # API: 100/min per user
@rate_limit(max_requests=30, window_seconds=60, key='ip+endpoint')  # Per IP+route
```

When exceeded:
```json
{
    "success": false,
    "message": "Too Many Requests",
    "data": null,
    "errors": {
        "type": "RateLimitExceeded",
        "detail": "Rate limit exceeded. Try again in 45 seconds.",
        "retry_after": 45
    }
}
```

HTTP Status: `429` with `Retry-After` header.

---

## Request Audit Logging

The `@log_request` decorator records to `api.request.log`:

| Field | Example |
|-------|---------|
| endpoint | `/api/v1/auth/login` |
| method | `POST` |
| user_id | `2` (or null for unauthenticated) |
| ip_address | `192.168.1.10` |
| status_code | `200` |
| duration_ms | `45.23` |
| request_body | `{"login": "admin", "password": "***REDACTED***"}` |
| response_summary | `{"success": true, "message": "Login successful"...}` |
| user_agent | `Mozilla/5.0...` |

**Sensitive fields are automatically masked:** `password`, `token`, `secret`, `api_key`, `credit_card`, `cvv`, `pin`.

---

## FCM Notification Service

```python
from odoo.addons.ao_base_api.utils.notification import NotificationService

# Send to a topic
NotificationService.send_to_topic('user_admin', 'Check in!', 'Time to check in')

# Send to multiple device tokens
NotificationService.send_to_tokens(['token1', 'token2'], 'Alert', 'Location check')

# Send to an Odoo user (auto-generates topic from login)
NotificationService.send_to_user(user_record, 'New Request', 'Request #123 assigned')

# Send to multiple users with results
results = NotificationService.send_to_users(user_recordset, 'Update', 'New message')
# → [{'user_id': 5, 'success': True}, {'user_id': 8, 'success': False, 'error': '...'}]

# Clean HTML for notification body
text = NotificationService.clean_html('<p>Hello <b>World</b></p>')  # → "Hello World"
```

### Notification Endpoints

Client-facing endpoints for FCM token management and admin sending:

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/v1/notifications/register-token` | JWT | Register/update the user's FCM device token |
| DELETE | `/api/v1/notifications/unregister-token` | JWT | Clear the user's FCM token (on app logout) |
| POST | `/api/v1/notifications/send` | JWT + System Admin | Admin-only: send notification to topic or users |

**Register token:**
```bash
curl -X POST http://localhost:8069/api/v1/notifications/register-token \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"fcm_token": "fHbSbkyfTGO-c6og..."}'
```

**Unregister token (on mobile app logout):**
```bash
curl -X DELETE http://localhost:8069/api/v1/notifications/unregister-token \
  -H "Authorization: Bearer <token>"
```

**Admin send to topic:**
```bash
curl -X POST http://localhost:8069/api/v1/notifications/send \
  -H "Authorization: Bearer <admin_token>" \
  -H "Content-Type: application/json" \
  -d '{"type": "topic", "topic": "user_admin", "title": "Reminder", "body": "Check in now"}'
```

**Admin send to specific users:**
```bash
curl -X POST http://localhost:8069/api/v1/notifications/send \
  -H "Authorization: Bearer <admin_token>" \
  -H "Content-Type: application/json" \
  -d '{"type": "users", "user_ids": [5, 8], "title": "Alert", "body": "Please respond"}'
```

---

## System Parameters

All configurable via **Settings → Technical → System Parameters**:

| Key | Default | Description |
|-----|---------|-------------|
| `ao_base_api.jwt_secret_key` | Auto-generated | JWT HMAC secret |
| `ao_base_api.jwt_algorithm` | `HS256` | JWT algorithm |
| `ao_base_api.access_token_expiry_minutes` | `30` | Access token lifetime |
| `ao_base_api.refresh_token_expiry_days` | `7` | Refresh token lifetime |
| `ao_base_api.rate_limit_enabled` | `True` | Enable/disable rate limiting |
| `ao_base_api.log_retention_days` | `30` | Audit log retention |
| `ao_base_api.firebase_credentials_path` | (empty) | Path to Firebase JSON |
| `ao_base_api.notification_enabled` | `False` | Enable/disable FCM |

---

## Feature Module Architecture

All future API modules (attendance, payroll, inventory, etc.) follow this **layered pattern**:

```
ao_attendance_api/
├── __init__.py
├── __manifest__.py                   # depends: ['ao_base_api', 'hr_attendance']
│
├── models/                           # Odoo models (extend existing if needed)
│   ├── __init__.py
│   └── inherit_hr_attendance.py
│
├── repositories/                     # DATA ACCESS LAYER
│   ├── __init__.py                   #   - Pure ORM queries
│   └── attendance_repository.py      #   - No business logic, just CRUD + search
│                                     #   - Returns recordsets or dicts
│
├── services/                         # BUSINESS LOGIC LAYER
│   ├── __init__.py                   #   - Orchestrates repositories
│   └── attendance_service.py         #   - Validation, computation, rules
│                                     #   - Calls NotificationService, etc.
│                                     #   - Never touches request/response
│
├── controllers/                      # HTTP LAYER
│   ├── __init__.py                   #   - Extends ApiController
│   └── attendance_controller.py      #   - Parses request → calls service → returns response
│                                     #   - Uses all decorators
│
├── serializers/                      # DATA TRANSFORMATION
│   ├── __init__.py                   #   - Recordset → API dict
│   └── attendance_serializer.py      #   - API input → Odoo vals dict
│
├── validators/                       # INPUT VALIDATION (optional)
│   ├── __init__.py                   #   - Validates request payloads
│   └── attendance_validator.py       #   - Raises ValidationError on bad input
│
├── security/
│   └── ir.model.access.csv
└── data/
    └── ...
```

### Layer Responsibilities

| Layer | Does | Doesn't |
|-------|------|---------|
| **Controller** | Parse HTTP request, call service, format response | Business logic, ORM queries |
| **Service** | Business rules, orchestration, call repositories | Know about HTTP/request/response |
| **Repository** | ORM queries (search, create, write, unlink) | Business logic, HTTP concerns |
| **Serializer** | Recordset → dict, input dict → ORM vals | Logic, DB access |
| **Validator** | Validate input types/structure, raise errors | Business logic, DB access |

### Request Flow

```
HTTP Request
  → Controller (parse body, extract user)
    → Validator (validate fields)
      → Service (check business rules)
        → Repository (DB operations)
      → Service (send notification, etc.)
    → Serializer (format response data)
  → Controller (return success_response)
HTTP Response
```

---

## Usage Examples

### Basic Protected Endpoint

```python
from odoo import http
from odoo.http import request
from odoo.addons.ao_base_api.controllers.base import ApiController
from odoo.addons.ao_base_api.utils.auth_decorator import jwt_required, authorize
from odoo.addons.ao_base_api.utils.exception_handler import handle_exceptions
from odoo.addons.ao_base_api.utils.response import success_response

class ProductController(ApiController):

    @http.route('/api/v1/products', type='http', auth='none',
                methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    def get_products(self, **kw):
        user = request.jwt_user
        products = request.env['product.product'].with_user(user).search([])
        data = [{'id': p.id, 'name': p.name, 'price': p.list_price} for p in products]
        return success_response(data=data, message='Products retrieved')
```

### Role-Restricted Endpoint

```python
    @http.route('/api/v1/products', type='http', auth='none',
                methods=['POST'], csrf=False)
    @jwt_required
    @authorize(roles=['stock.group_stock_manager'])
    @handle_exceptions
    def create_product(self, **kw):
        body = self._get_json_body()
        product = request.env['product.product'].with_user(request.jwt_user).create({
            'name': body.get('name'),
            'list_price': body.get('price', 0),
        })
        return success_response(
            data={'id': product.id, 'name': product.name},
            message='Product created',
            status=201,
        )
```

### Paginated Endpoint

```python
from odoo.addons.ao_base_api.utils.response import paginated_response

    @http.route('/api/v1/products', type='http', auth='none',
                methods=['GET'], csrf=False)
    @jwt_required
    @handle_exceptions
    def list_products(self, **kw):
        page, per_page, offset = self._get_pagination_params()
        Product = request.env['product.product'].with_user(request.jwt_user)
        total = Product.search_count([])
        records = Product.search([], limit=per_page, offset=offset)
        data = [{'id': r.id, 'name': r.name} for r in records]
        return paginated_response(data, total, page, per_page)
```

### Sending Notifications from a Model

```python
from odoo.addons.ao_base_api.utils.notification import NotificationService

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def action_confirm(self):
        res = super().action_confirm()
        NotificationService.send_to_user(
            user=self.user_id,
            title='Order Confirmed',
            body=f'Order {self.name} has been confirmed',
            data={'order_id': str(self.id)},
        )
        return res
```

---

## Setup & Testing

### Installation

1. Install Python dependencies in your Odoo environment:
   ```bash
   pip install PyJWT firebase-admin
   ```

2. Install the module in Odoo:
   **Apps → Update App List → Search "API Base" → Install**

3. The JWT secret is auto-generated on first install.

4. For notifications, set these System Parameters:
   - `ao_base_api.firebase_credentials_path` → full path to your Firebase JSON
   - `ao_base_api.notification_enabled` → `True`

### Testing with curl

```bash
# 1. Login
curl -X POST http://localhost:8069/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"login": "admin", "password": "admin", "device_info": "Terminal"}'

# 2. Use access token
curl http://localhost:8069/api/v1/auth/sessions \
  -H "Authorization: Bearer <access_token>"

# 3. Refresh tokens
curl -X POST http://localhost:8069/api/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token": "<refresh_token>"}'

# 4. Revoke a specific session
curl -X DELETE http://localhost:8069/api/v1/auth/sessions/5 \
  -H "Authorization: Bearer <access_token>"

# 5. Logout (single session)
curl -X POST http://localhost:8069/api/v1/auth/logout \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"refresh_token": "<refresh_token>"}'

# 6. Logout all sessions
curl -X POST http://localhost:8069/api/v1/auth/logout-all \
  -H "Authorization: Bearer <access_token>"
```
