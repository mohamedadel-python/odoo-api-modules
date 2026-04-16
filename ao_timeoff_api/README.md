# AO Time Off API

`ao_timeoff_api` exposes employee and manager time off workflows on top of `ao_base_api`.

## Employee endpoints
- `POST /api/v1/timeoff/requests`
- `GET /api/v1/timeoff/requests?state=<filter>&page=1&per_page=20`
- `GET /api/v1/timeoff/balance`
- `GET /api/v1/timeoff/types`
- `POST /api/v1/timeoff/requests/<id>/cancel`

## Manager endpoints
- `POST /api/v1/timeoff/requests/<id>/approve`
- `POST /api/v1/timeoff/requests/<id>/refuse`
- `POST /api/v1/timeoff/requests/<id>/validate`
- `GET /api/v1/timeoff/manager/requests?state=<filter>&page=1&per_page=20`

## Architecture
- **Controller**: HTTP parsing, authorization, pagination, unified responses.
- **Service**: business rules and workflow actions.
- **Repository**: ORM queries only.
- **Serializer**: JSON-ready payloads.
- **Utility**: color mapping helper.
- **Validator**: payload and filter validation.

## Notes
- Employee and manager list endpoints are consolidated through the `state` query param.
- Manager endpoints are protected with `hr_holidays.group_hr_holidays_manager`.
- Balance colors are resolved through a utility instead of hardcoded controller logic.
- The module uses `ao_base_api` response helpers and authentication decorators.
