# AO Attendance API Integration Guide

## 1) Overview

`ao_attendance_api` is an Odoo 18 addon that exposes attendance REST endpoints for mobile apps and custom clients.
It is built on top of `ao_base_api` and `hr_attendance`.

This addon follows a layered architecture:

```text
Controller  -> HTTP route layer
Service     -> business logic
Repository  -> ORM/data access
Serializer  -> response formatting
Validator   -> request validation
```

Primary use cases:

- employee check-in
- employee check-out
- check-in/check-out toggle for mobile apps
- current attendance state/status
- today and monthly attendance history
- total worked hours today
- total worked hours for the current month/pay-period
- employee profile retrieval
- paginated attendance history

---

## 2) Dependencies

The addon depends on:

- `ao_base_api`
- `hr_attendance`

Manifest summary:

- Name: `Attendance API`
- Version: `18.0.1.2.0`
- Category: `Human Resources/API`
- License: `LGPL-3`

---

## 3) Base URL

Use your Odoo domain with the API prefix:

```text
https://your-domain.com/api/v1
```

Example:

```text
https://erp.example.com/api/v1/attendance/state
```

---

## 4) Authentication

All endpoints in this addon require **JWT authentication**.

Required headers:

```http
Authorization: Bearer <JWT_TOKEN>
Content-Type: application/json
Accept: application/json
```

Notes:

- Routes use `auth='none'`, but access is enforced by `@jwt_required`.
- If the token is missing or invalid, the request is rejected by `ao_base_api` auth middleware.

---

## 5) Standard Response Format

The addon uses the common response helpers from `ao_base_api`.

### Success response

```json
{
  "success": true,
  "message": "Operation completed successfully",
  "data": {},
  "errors": null
}
```

### Error response

```json
{
  "success": false,
  "message": "Validation Error",
  "data": null,
  "errors": {
    "type": "ValidationError",
    "detail": "Latitude must be between -90 and 90."
  }
}
```

### Paginated response

```json
{
  "success": true,
  "message": "History retrieved successfully.",
  "data": [],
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

## 6) Common Business Rules

### Employee resolution
The API resolves the authenticated user's employee record from the active company first, then allowed companies, then any active employee linked to the user.

If no linked employee is found, the API raises:

```text
No employee linked to this user in the selected company.
```

### Multi-company support
The addon supports multi-company environments.
It uses the current environment company and allowed company context when reading or creating attendance data.

### GPS coordinates
Latitude and longitude are optional.
But if one of them is provided, the other becomes required.

Rules:

- latitude must be numeric and between `-90` and `90`
- longitude must be numeric and between `-180` and `180`

### UUID hook
If the payload contains `uuid` and the model `uuid.model` exists in the database, the addon calls:

```python
check_and_update_uuid(uuid_value, employee.id)
```

The returned message may appear in the response under the `uuid` key.

### Shift validation
For check-in, the service validates shift timing against the employee's working calendar.

Behavior:

- if the user belongs to `ao_attendance_api.group_free_checkout`, shift validation is bypassed
- if the employee has no working calendar, check-in is allowed
- if there are no shift lines for today, check-in is allowed
- if the user tries to check in before the allowed buffer window, the API rejects the request

Typical error:

```text
You cannot check in before the allowed shift buffer window. Earliest allowed time: 08:45
```

### Open attendance logic
- check-in is blocked if the employee already has an open attendance
- check-out is blocked if there is no open attendance
- check-in-out toggle performs check-out when an open attendance exists, otherwise performs check-in

---

## 7) Configurable Parameters

The addon reads these system parameters:

### `ao_attendance_api.default_timezone`
Default timezone used for attendance calculations and response formatting.

Fallback value used in code:

```text
Asia/Riyadh
```

### `ao_attendance_api.checkin_buffer_minutes`
Early check-in buffer in minutes.

Fallback value used in code:

```text
15
```

If the parameter is invalid, the service falls back to `15`.

---

## 8) Rate Limits

The endpoints use rate limiting through `ao_base_api`.

### Check-in / Check-out / Toggle

```text
20 requests per 60 seconds per user
```

### Read endpoints

```text
60 requests per 60 seconds per user
```

---

## 9) Endpoint Summary

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/attendance/check-in` | Create a new check-in |
| POST | `/api/v1/attendance/check-out` | Close the open attendance |
| POST | `/api/v1/attendance/check-in-out` | Toggle between check-in and check-out |
| GET | `/api/v1/attendance/status` | Get current attendance status |
| GET | `/api/v1/attendance/state` | Get current state for mobile client |
| GET | `/api/v1/attendance/total-hours` | Get total worked hours for today |
| GET | `/api/v1/attendance/pay-period` | Get worked hours for current month/pay-period |
| GET | `/api/v1/attendance/today` | Get today's attendance records |
| GET | `/api/v1/attendance/monthly` | Get current month's attendance records |
| GET | `/api/v1/attendance/profile` | Get employee profile |
| GET | `/api/v1/attendance/history` | Get paginated attendance history |

---

# 10) Detailed Endpoint Documentation

## 10.1 POST `/api/v1/attendance/check-in`

### Purpose
Creates a new attendance record for the authenticated employee.

### Headers

```http
Authorization: Bearer <JWT_TOKEN>
Content-Type: application/json
```

### Request body
All fields are optional.

```json
{
  "latitude": 24.7136,
  "longitude": 46.6753,
  "ip_address": "192.168.1.10",
  "uuid": "device-uuid"
}
```

### Validation rules

- if `latitude` is provided, `longitude` must also be provided
- if `longitude` is provided, `latitude` must also be provided
- latitude/longitude must be numeric
- latitude range: `-90` to `90`
- longitude range: `-180` to `180`

### Business rules

- employee must exist
- employee must not already be checked in
- check-in time must respect shift/buffer rules unless bypass group is granted
- `in_mode` is saved as `systray`
- if GPS is provided, `in_latitude` and `in_longitude` are stored
- if IP is provided, `in_ip_address` is stored
- if UUID integration exists, UUID validation is attempted

### Success response
Status code: `201`

```json
{
  "success": true,
  "message": "Checked in successfully",
  "data": {
    "id": 42,
    "employee_id": 7,
    "employee_name": "John Doe",
    "check_in": "2026-04-12 08:00:00",
    "check_out": null,
    "check_in_time": "08:00 AM",
    "check_out_time": null,
    "worked_hours": 0,
    "worked_hours_text": "00 Hrs and 00 Mins",
    "in_longitude": 46.6753,
    "in_latitude": 24.7136,
    "out_longitude": null,
    "out_latitude": null,
    "uuid": "UUID verified successfully"
  },
  "errors": null
}
```

### Common failure cases

Already checked in:

```json
{
  "success": false,
  "message": "ValidationError",
  "data": null,
  "errors": {
    "type": "ValidationError",
    "detail": "The employee is already checked in and must check out first."
  }
}
```

Too early for shift:

```json
{
  "success": false,
  "message": "ValidationError",
  "data": null,
  "errors": {
    "type": "ValidationError",
    "detail": "You cannot check in before the allowed shift buffer window. Earliest allowed time: 08:45"
  }
}
```

---

## 10.2 POST `/api/v1/attendance/check-out`

### Purpose
Closes the authenticated employee's currently open attendance record.

### Headers

```http
Authorization: Bearer <JWT_TOKEN>
Content-Type: application/json
```

### Request body
All fields are optional.

```json
{
  "latitude": 24.7136,
  "longitude": 46.6753,
  "ip_address": "192.168.1.10",
  "uuid": "device-uuid"
}
```

### Business rules

- employee must exist
- employee must currently have an open attendance
- `out_mode` is saved as `systray`
- if GPS is provided, `out_latitude` and `out_longitude` are stored
- if IP is provided, `out_ip_address` is stored
- if UUID integration exists, UUID validation is attempted

### Success response
Status code: `200`

```json
{
  "success": true,
  "message": "Checked out successfully",
  "data": {
    "id": 42,
    "employee_id": 7,
    "employee_name": "John Doe",
    "check_in": "2026-04-12 08:00:00",
    "check_out": "2026-04-12 05:00:00",
    "check_in_time": "08:00 AM",
    "check_out_time": "05:00 PM",
    "worked_hours": 9,
    "worked_hours_text": "09 Hrs and 00 Mins",
    "in_longitude": 46.6753,
    "in_latitude": 24.7136,
    "out_longitude": 46.6753,
    "out_latitude": 24.7136
  },
  "errors": null
}
```

### Common failure case

```json
{
  "success": false,
  "message": "ValidationError",
  "data": null,
  "errors": {
    "type": "ValidationError",
    "detail": "The employee is not currently checked in."
  }
}
```

---

## 10.3 POST `/api/v1/attendance/check-in-out`

### Purpose
Mobile-friendly toggle endpoint.

Behavior:

- if the employee has an open attendance, the endpoint performs **check-out**
- otherwise, it performs **check-in**

### Headers

```http
Authorization: Bearer <JWT_TOKEN>
Content-Type: application/json
```

### Request body

```json
{
  "latitude": 24.7136,
  "longitude": 46.6753,
  "ip_address": "192.168.1.10",
  "uuid": "device-uuid"
}
```

### Success response examples

#### When it checks in

```json
{
  "success": true,
  "message": "Checked in successfully",
  "data": {
    "id": 42,
    "employee_id": 7,
    "employee_name": "John Doe",
    "check_in": "2026-04-12 08:00:00",
    "check_out": null,
    "worked_hours": 0
  },
  "errors": null
}
```

#### When it checks out

```json
{
  "success": true,
  "message": "Checked out successfully",
  "data": {
    "id": 42,
    "employee_id": 7,
    "employee_name": "John Doe",
    "check_in": "2026-04-12 08:00:00",
    "check_out": "2026-04-12 05:00:00",
    "worked_hours": 9
  },
  "errors": null
}
```

### Notes
This endpoint is the simplest option for a mobile app button labeled:

```text
Check In / Check Out
```

---

## 10.4 GET `/api/v1/attendance/status`

### Purpose
Returns the employee's current attendance status.

### Headers

```http
Authorization: Bearer <JWT_TOKEN>
```

### Success response

```json
{
  "success": true,
  "message": "Attendance status retrieved successfully.",
  "data": {
    "attendance_state": "checked_in",
    "status": "checked_in",
    "employee_id": 7,
    "employee_name": "John Doe",
    "last_check_in": "2026-04-12 06:00:00",
    "last_check_out": null,
    "can_check_in": false,
    "message": "",
    "earliest_check_in_time": null
  },
  "errors": null
}
```

### Possible `status` values

- `never_checked_in`
- `checked_in`
- `checked_out`

### Notes
When the employee is currently checked out, the service also evaluates whether check-in is allowed now according to shift rules.

---

## 10.5 GET `/api/v1/attendance/state`

### Purpose
Returns the same logical attendance state payload used by the legacy mobile client.

### Headers

```http
Authorization: Bearer <JWT_TOKEN>
```

### Success response

```json
{
  "success": true,
  "message": "Attendance state retrieved successfully.",
  "data": {
    "attendance_state": "checked_out",
    "status": "checked_out",
    "employee_id": 7,
    "employee_name": "John Doe",
    "last_check_in": "2026-04-11 06:00:00",
    "last_check_out": "2026-04-11 15:00:00",
    "can_check_in": true,
    "message": "",
    "earliest_check_in_time": null
  },
  "errors": null
}
```

### Notes
In the current implementation, `state` and `status` use the same service logic.

---

## 10.6 GET `/api/v1/attendance/total-hours`

### Purpose
Returns total completed worked hours for the current local day.

### Headers

```http
Authorization: Bearer <JWT_TOKEN>
```

### Success response

```json
{
  "success": true,
  "message": "Total hours retrieved successfully.",
  "data": {
    "total_hours": "8h 30m"
  },
  "errors": null
}
```

### Notes
- only completed attendance records are included
- open attendance records are not counted until check-out exists
- day boundaries are calculated using the configured timezone

---

## 10.7 GET `/api/v1/attendance/pay-period`

### Purpose
Returns total completed worked hours for the current local month.

### Headers

```http
Authorization: Bearer <JWT_TOKEN>
```

### Success response

```json
{
  "success": true,
  "message": "Pay-period hours retrieved successfully.",
  "data": {
    "total_time_for_this_month": "160h 00m"
  },
  "errors": null
}
```

### Notes
Despite the endpoint name `pay-period`, the current implementation sums the current **calendar month** based on the configured timezone.

---

## 10.8 GET `/api/v1/attendance/today`

### Purpose
Returns today's attendance records across the allowed companies.

### Headers

```http
Authorization: Bearer <JWT_TOKEN>
```

### Success response

```json
{
  "success": true,
  "message": "Today attendance retrieved successfully.",
  "data": [
    {
      "company_id": 1,
      "company_name": "Main Company",
      "employee_id": 7,
      "id": 42,
      "check_in": "08:00 AM",
      "check_out": "05:00 PM",
      "worked_hours": "09 Hrs and 00 Mins",
      "worked_hours_decimal": 9,
      "in_longitude": 46.6753,
      "in_latitude": 24.7136,
      "out_longitude": 46.6753,
      "out_latitude": 24.7136,
      "has_request": false
    }
  ],
  "errors": null
}
```

### Field notes

- `has_request` becomes `true` when `hr.attendance.edit.request` exists and a linked edit request is found for that attendance record
- times are formatted in 12-hour display format

---

## 10.9 GET `/api/v1/attendance/monthly`

### Purpose
Returns the current month's attendance records across the allowed companies.

### Headers

```http
Authorization: Bearer <JWT_TOKEN>
```

### Success response

```json
{
  "success": true,
  "message": "Monthly attendance retrieved successfully.",
  "data": [
    {
      "company_id": 1,
      "company_name": "Main Company",
      "employee_id": 7,
      "id": 42,
      "check_in": "08:00 AM",
      "check_out": "05:00 PM",
      "worked_hours": "09 Hrs and 00 Mins",
      "worked_hours_decimal": 9,
      "in_longitude": 46.6753,
      "in_latitude": 24.7136,
      "out_longitude": 46.6753,
      "out_latitude": 24.7136,
      "has_request": false
    }
  ],
  "errors": null
}
```

### Notes
This endpoint is useful for monthly attendance screens in mobile apps.

---

## 10.10 GET `/api/v1/attendance/profile`

### Purpose
Returns the employee profile used by the attendance mobile app.

### Headers

```http
Authorization: Bearer <JWT_TOKEN>
```

### Success response

```json
{
  "success": true,
  "message": "Profile retrieved successfully.",
  "data": {
    "uid": 7,
    "name": "John Doe",
    "email": "john@example.com",
    "phone": "+966500000000",
    "company_id": 1,
    "company_name": "Main Company",
    "department": "HR",
    "job_title": "Officer"
  },
  "errors": null
}
```

### Notes
This endpoint reads user partner info and employee HR data together.

---

## 10.11 GET `/api/v1/attendance/history`

### Purpose
Returns paginated attendance history for the authenticated employee.

### Headers

```http
Authorization: Bearer <JWT_TOKEN>
```

### Query parameters

| Parameter | Type | Required | Default | Rules |
|---|---|---:|---:|---|
| `page` | integer | No | `1` | must be `>= 1` |
| `per_page` | integer | No | `20` | must be between `1` and `100` |

### Example request

```http
GET /api/v1/attendance/history?page=1&per_page=20
```

### Success response

```json
{
  "success": true,
  "message": "History retrieved successfully.",
  "data": [
    {
      "id": 42,
      "employee_id": 7,
      "employee_name": "John Doe",
      "check_in": "2026-04-12 08:00:00",
      "check_out": "2026-04-12 05:00:00",
      "check_in_time": "08:00 AM",
      "check_out_time": "05:00 PM",
      "worked_hours": 9,
      "worked_hours_text": "09 Hrs and 00 Mins",
      "in_longitude": 46.6753,
      "in_latitude": 24.7136,
      "out_longitude": 46.6753,
      "out_latitude": 24.7136
    }
  ],
  "errors": null,
  "pagination": {
    "page": 1,
    "per_page": 20,
    "total": 100,
    "pages": 5
  }
}
```

### Validation errors

Invalid page:

```json
{
  "success": false,
  "message": "ValidationError",
  "data": null,
  "errors": {
    "type": "ValidationError",
    "detail": "Page must be greater than or equal to 1."
  }
}
```

Invalid `per_page`:

```json
{
  "success": false,
  "message": "ValidationError",
  "data": null,
  "errors": {
    "type": "ValidationError",
    "detail": "per_page must be between 1 and 100."
  }
}
```

---

# 11) Integration Recommendations

## Recommended mobile flow

```text
1. Authenticate user and get JWT token
2. Call GET /attendance/profile
3. Call GET /attendance/state
4. Show one main action button based on can_check_in / attendance_state
5. On tap, call POST /attendance/check-in-out
6. Refresh state and today endpoints
7. Use history endpoint for records screen
```

## Recommended UI logic

### Home screen
Use:

- `GET /attendance/profile`
- `GET /attendance/state`
- `GET /attendance/total-hours`

### Today screen
Use:

- `GET /attendance/today`

### Monthly report screen
Use:

- `GET /attendance/monthly`
- `GET /attendance/pay-period`

### History screen
Use:

- `GET /attendance/history?page=1&per_page=20`

---

# 12) cURL Examples

## Check in

```bash
curl -X POST "https://your-domain.com/api/v1/attendance/check-in" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "latitude": 24.7136,
    "longitude": 46.6753,
    "ip_address": "192.168.1.10",
    "uuid": "device-uuid"
  }'
```

## Check out

```bash
curl -X POST "https://your-domain.com/api/v1/attendance/check-out" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "latitude": 24.7136,
    "longitude": 46.6753,
    "ip_address": "192.168.1.10",
    "uuid": "device-uuid"
  }'
```

## Toggle check-in/out

```bash
curl -X POST "https://your-domain.com/api/v1/attendance/check-in-out" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "latitude": 24.7136,
    "longitude": 46.6753,
    "ip_address": "192.168.1.10",
    "uuid": "device-uuid"
  }'
```

## Get state

```bash
curl -X GET "https://your-domain.com/api/v1/attendance/state" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

## Get history

```bash
curl -X GET "https://your-domain.com/api/v1/attendance/history?page=1&per_page=20" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

---

# 13) Postman Notes

For Postman, define these variables:

| Variable | Example |
|---|---|
| `base_url` | `https://your-domain.com/api/v1` |
| `token` | `eyJhbGciOi...` |

Use header:

```text
Authorization: Bearer {{token}}
```

Example request URL:

```text
{{base_url}}/attendance/check-in-out
```

---

# 14) Technical Notes for Backend Team

## Serializer formatting behavior

- `check_in` / `check_out` full values are returned in `YYYY-MM-DD HH:MM:SS`
- `check_in_time` / `check_out_time` are returned in 12-hour format
- worked hours are returned in both decimal and human-readable formats depending on the endpoint

## Attendance write behavior

### Check-in writes

```text
employee_id
check_in = current server datetime
in_mode = systray
in_latitude / in_longitude / in_ip_address if provided
```

### Check-out writes

```text
check_out = current server datetime
out_mode = systray
out_latitude / out_longitude / out_ip_address if provided
```

## Optional linked models

The addon optionally integrates with these models when available:

- `uuid.model`
- `hr.attendance.edit.request`

If they do not exist, the addon still works normally.

---

# 15) Known Implementation Details

1. `pay-period` currently means **current calendar month**, not a custom payroll cycle.
2. `state` and `status` currently use the same service output.
3. `today` and `monthly` responses are built across allowed companies.
4. history is returned only for the resolved employee record, with classic page/per-page pagination.
5. UUID verification failures are swallowed safely and do not block attendance operations.

---

# 16) Suggested Error Handling on Client Side

Recommended client handling:

- `401/403`: force re-login or refresh token flow
- validation errors: show `errors.detail` directly to the user
- rate limit errors: show retry message
- generic server error: show fallback message and log request ID if available from base middleware

Recommended display source:

```text
errors.detail
```

---

# 17) Quick Integration Checklist

## Backend checklist

- install `ao_base_api`
- install `hr_attendance`
- install `ao_attendance_api`
- configure JWT auth in `ao_base_api`
- set `ao_attendance_api.default_timezone`
- set `ao_attendance_api.checkin_buffer_minutes`
- ensure each API user has a linked `hr.employee`

## Mobile/frontend checklist

- attach JWT token to every request
- use `check-in-out` for the main action button
- use `state` before rendering the action button
- support validation messages from `errors.detail`
- paginate `history`

---

# 18) Example Minimal Integration Strategy

For a simple mobile attendance app, the minimum required endpoints are:

- `GET /api/v1/attendance/profile`
- `GET /api/v1/attendance/state`
- `POST /api/v1/attendance/check-in-out`
- `GET /api/v1/attendance/today`
- `GET /api/v1/attendance/history`

This is enough to build:

- profile header
- main attendance button
- current state indicator
- today log
- attendance history page

---

# 19) Final Summary

`ao_attendance_api` is a clean, production-oriented attendance integration addon for Odoo 18.
It exposes a stable JWT-protected REST interface for mobile and custom frontends, supports timezone-aware calculations, optional GPS capture, optional UUID verification, and multi-company attendance reads.

The most practical endpoint for day-to-day client integration is:

```text
POST /api/v1/attendance/check-in-out
```

And the most important state endpoint is:

```text
GET /api/v1/attendance/state
```

