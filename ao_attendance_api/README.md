# Attendance API

`ao_attendance_api` is a feature API module built on top of `ao_base_api`.
It exposes attendance endpoints for mobile apps and external clients while
keeping business logic, ORM access, and output formatting cleanly separated.

## Architecture

- **Controller layer**: parses HTTP requests and returns standardized responses
- **Service layer**: applies business rules and orchestrates repositories
- **Repository layer**: contains pure ORM queries and data access helpers
- **Serializer layer**: transforms records into JSON-safe payloads
- **Validator layer**: validates request input before business processing

## Supported Endpoints

### Current endpoints
- `POST /api/v1/attendance/check-in`
- `POST /api/v1/attendance/check-out`
- `GET /api/v1/attendance/status`
- `GET /api/v1/attendance/history`

### Extended endpoints added for migration
- `POST /api/v1/attendance/check-in-out`
- `GET /api/v1/attendance/state`
- `GET /api/v1/attendance/total-hours`
- `GET /api/v1/attendance/pay-period`
- `GET /api/v1/attendance/today`
- `GET /api/v1/attendance/monthly`
- `GET /api/v1/attendance/profile`

## System Parameters

- `ao_attendance_api.default_timezone`: default timezone used for attendance output and period calculations
- `ao_attendance_api.checkin_buffer_minutes`: early check-in allowance before the shift start time

## Notes

- All endpoints use `ao_base_api` standardized success and error responses.
- Multi-company access is inherited from `ao_base_api` through `_get_env_with_company()`.
- If the custom model `uuid.model` exists, UUID verification is called during check-in and check-out.
- If the group `ao_attendance_api.group_free_checkout` exists and the user belongs to it, shift-time early check-in validation is bypassed.
