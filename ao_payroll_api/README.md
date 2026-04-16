# AO Payroll API

`ao_payroll_api` exposes employee payroll endpoints on top of `ao_base_api`.

## Implemented endpoints
- `GET /api/v1/payroll/payslips`
- `GET /api/v1/payroll/payslips/<id>`

## Architecture
- **Controller**: HTTP routing, authentication, unified responses.
- **Service**: payslip business logic and detail extraction.
- **Repository**: ORM queries only.
- **Serializer**: JSON-ready payloads for list and detail responses.

## Notes
- The list endpoint returns all payslips available to the authenticated employee.
- The detail endpoint is scoped to the authenticated employee only.
- Payslip lines are included in the detail response with code, name, quantity, amount, total, and category.
