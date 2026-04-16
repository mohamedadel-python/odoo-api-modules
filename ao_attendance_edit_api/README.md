# AO Attendance Edit API

`ao_attendance_edit_api` exposes a controlled workflow for attendance correction requests.

## Business purpose
Employees sometimes forget to check in or check out, or the captured attendance timestamps need to be corrected.  
Instead of modifying attendance records directly without traceability, this module introduces an approval-based workflow where:
- an employee submits an edit request for one attendance record
- HR or system administrators review the request
- an authorized approver can approve the request
- the original attendance record is updated in a controlled and auditable way

The module also includes a direct administrative attendance update endpoint for privileged users.

## Implemented endpoints
### Employee endpoints
- `POST /api/v1/attendance/edit-requests`
- `GET /api/v1/attendance/edit-requests`

### Admin / HR endpoints
- `GET /api/v1/attendance/edit-requests/all`
- `POST /api/v1/attendance/edit-requests/<id>/approve`
- `PUT /api/v1/attendance/<id>`

## Key migration improvements
- manual `savepoint/commit/rollback` patterns are removed
- standard Odoo ORM transaction handling is used instead
- admin access is enforced through authorization decorators and service checks
- datetime validation guarantees `check_in < check_out`
