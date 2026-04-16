# AO Time Off API Integration Guide

Module: `ao_timeoff_api`  
Version: Odoo 18  
Base path: `/api/v1/timeoff`

---

## Overview

`ao_timeoff_api` exposes REST endpoints for employee and manager time off workflows.
The addon is built on top of `ao_base_api` and follows a clean layered architecture:

- **Controller**: HTTP routes and request/response handling
- **Service**: business logic and workflow rules
- **Repository**: ORM queries and data access
- **Serializer**: JSON payload formatting
- **Validator**: request validation and normalization

This document is intended for frontend, mobile, and third-party integrators.

---

## Authentication

All endpoints require a valid JWT access token.

### Required headers

```http
Authorization: Bearer <JWT_TOKEN>
Content-Type: application/json
```

---

## Standard Response Format

### Success response

```json
{
  "success": true,
  "message": "Operation completed successfully.",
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
    "detail": "The field `holiday_status_id` is required."
  }
}
```

---

## Company Context

The controller uses company-aware environment resolution through the base API layer.
That means all results are returned inside the current allowed company context.

Important effect:

- employee resolution is company-sensitive
- leave types may be filtered by current company
- balances and requests are read inside the active company boundary

---

## Business Rules Summary

Before integrating, these are the key rules enforced by the addon:

- the authenticated user must be linked to an employee in the selected company
- creating a leave request requires:
  - `holiday_status_id`
  - `request_date_from`
  - `request_date_to`
- newly created leave requests are forced into approval flow, typically `confirm`
- employees can list only their own requests
- employees can cancel only their own requests
- cancellation requires a non-empty `reason`
- managers can approve, validate, and refuse only requests they are allowed to manage
- manager access is checked using either:
  - employee parent manager relation, or
  - department manager relation

---

## Supported State Filters

The API accepts these state filter values in listing endpoints:

```text
pending
approved
refused
draft
confirm
validate1
validate
refuse
cancel
```

Validation rules:

- `page >= 1`
- `per_page` must be between `1` and `100`

---

# Employee Endpoints

---

## 1) Create Time Off Request

### Endpoint

```http
POST /api/v1/timeoff/requests
```

### Description

Creates a new time off request for the authenticated employee.

### Rate limit

```text
20 requests / 60 seconds per user
```

### Request body

```json
{
  "holiday_status_id": 1,
  "request_date_from": "2026-04-10",
  "request_date_to": "2026-04-12",
  "name": "Family leave"
}
```

### Field notes

- `holiday_status_id`: required, integer leave type id
- `request_date_from`: required, date string
- `request_date_to`: required, date string
- `name`: optional, reason/title; if omitted, leave type name is used

### Behavior

The service:

1. resolves the employee for the authenticated user
2. validates the leave type exists
3. creates the `hr.leave` record
4. sets company when supported by the underlying model
5. attempts to move the request into `confirm`

### Success response example

```json
{
  "success": true,
  "message": "Time off request created successfully.",
  "data": {
    "id": 15,
    "employee_id": 7,
    "employee_name": "John Doe",
    "leave_type_id": 1,
    "leave_type_name": "Paid Time Off",
    "state": "confirm",
    "state_display": "To Approve",
    "name": "Family leave",
    "request_date_from": "2026-04-10",
    "request_date_to": "2026-04-12",
    "manager_id": 12,
    "manager_name": "HR Manager"
  },
  "errors": null
}
```

### Common errors

- user has no employee in selected company
- leave type does not exist
- invalid body format
- missing required fields

---

## 2) List My Time Off Requests

### Endpoint

```http
GET /api/v1/timeoff/requests?state=<state>&page=1&per_page=20
```

### Description

Returns paginated time off requests for the authenticated employee.

### Rate limit

```text
60 requests / 60 seconds per user
```

### Query parameters

| Parameter | Type | Required | Description |
|---|---|---:|---|
| `state` | string | No | Optional state filter |
| `page` | integer | No | Default pagination page |
| `per_page` | integer | No | Items per page, from 1 to 100 |

### Success response example

```json
{
  "success": true,
  "message": "Time off requests retrieved successfully.",
  "data": [
    {
      "id": 15,
      "employee_id": 7,
      "employee_name": "John Doe",
      "leave_type_id": 1,
      "leave_type_name": "Paid Time Off",
      "state": "confirm",
      "state_display": "To Approve",
      "name": "Family leave",
      "request_date_from": "2026-04-10",
      "request_date_to": "2026-04-12",
      "manager_id": 12,
      "manager_name": "HR Manager"
    }
  ],
  "errors": null,
  "pagination": {
    "page": 1,
    "per_page": 20,
    "total": 3,
    "pages": 1
  }
}
```

---

## 3) Get Time Off Balance

### Endpoint

```http
GET /api/v1/timeoff/balance
```

### Description

Returns remaining balance per leave type for the authenticated employee.

### Rate limit

```text
60 requests / 60 seconds per user
```

### Success response example

```json
{
  "success": true,
  "message": "Time off balances retrieved successfully.",
  "data": [
    {
      "leave_type_id": 1,
      "leave_type_name": "Paid Time Off",
      "remaining_days": 12.0,
      "allocated_days": 15.0,
      "taken_days": 3.0,
      "color_hex": "#875A7B"
    }
  ],
  "errors": null
}
```

### Notes

The service calculates:

- `allocated_days` from validated allocations
- `taken_days` from validated leaves
- `remaining_days` from Odoo remaining leave calculation when available, otherwise from allocation minus taken logic

---

## 4) Get Available Leave Types

### Endpoint

```http
GET /api/v1/timeoff/types
```

### Description

Returns active leave types visible in the current company context.

### Rate limit

```text
60 requests / 60 seconds per user
```

### Success response example

```json
{
  "success": true,
  "message": "Leave types retrieved successfully.",
  "data": [
    {
      "id": 1,
      "name": "Paid Time Off",
      "requires_allocation": true,
      "color": 2
    },
    {
      "id": 2,
      "name": "Sick Leave",
      "requires_allocation": false,
      "color": 4
    }
  ],
  "errors": null
}
```

---

## 5) Cancel My Time Off Request

### Endpoint

```http
POST /api/v1/timeoff/requests/<leave_id>/cancel
```

### Description

Cancels a time off request belonging to the authenticated employee.

### Rate limit

```text
20 requests / 60 seconds per user
```

### Request body

```json
{
  "reason": "Employee requested cancellation"
}
```

### Required rules

- request must belong to the authenticated employee
- current state must be one of:
  - `draft`
  - `confirm`
  - `validate1`
  - `validate`
- `reason` is mandatory

### Internal behavior

The service first tries `action_cancel()`.
If the underlying Odoo implementation returns a cancellation wizard action, the API:

1. creates the wizard
2. injects the reason into a supported reason field
3. links the leave record into the wizard when supported
4. executes `action_cancel_leave()`

If no wizard is returned, the service falls back to:

- `action_refuse()` when available, otherwise
- writing state to `cancel`

### Success response example

```json
{
  "success": true,
  "message": "Time off request cancelled successfully.",
  "data": {
    "id": 15,
    "employee_id": 7,
    "employee_name": "John Doe",
    "leave_type_id": 1,
    "leave_type_name": "Paid Time Off",
    "state": "cancel",
    "state_display": "Cancelled",
    "name": "Family leave",
    "request_date_from": "2026-04-10",
    "request_date_to": "2026-04-12",
    "manager_id": 12,
    "manager_name": "HR Manager"
  },
  "errors": null
}
```

### Common errors

- request does not belong to current employee
- request cannot be cancelled in current workflow state
- `reason` is empty
- cancellation wizard could not be executed from API

---

# Manager Endpoints

These endpoints require the role:

```text
hr_holidays.group_hr_holidays_manager
```

---

## 6) Approve Time Off Request

### Endpoint

```http
POST /api/v1/timeoff/requests/<leave_id>/approve
```

### Description

Executes the manager approve step.

### Rate limit

```text
20 requests / 60 seconds per user
```

### Behavior

The service:

- verifies the manager can access the request
- runs `action_approve()` when available
- otherwise falls back to writing state `validate1`

### Success response example

```json
{
  "success": true,
  "message": "Time off request approved successfully.",
  "data": {
    "id": 15,
    "employee_id": 7,
    "employee_name": "John Doe",
    "leave_type_id": 1,
    "leave_type_name": "Paid Time Off",
    "state": "validate1",
    "state_display": "Second Approval",
    "name": "Family leave",
    "request_date_from": "2026-04-10",
    "request_date_to": "2026-04-12",
    "manager_id": 12,
    "manager_name": "HR Manager"
  },
  "errors": null
}
```

---

## 7) Validate Time Off Request

### Endpoint

```http
POST /api/v1/timeoff/requests/<leave_id>/validate
```

### Description

Executes the final validation step for a manager-visible request.

### Rate limit

```text
20 requests / 60 seconds per user
```

### Behavior

The service:

- verifies the manager can access the request
- runs `action_validate()` when available
- otherwise falls back to writing state `validate`

### Success response example

```json
{
  "success": true,
  "message": "Time off request validated successfully.",
  "data": {
    "id": 15,
    "employee_id": 7,
    "employee_name": "John Doe",
    "leave_type_id": 1,
    "leave_type_name": "Paid Time Off",
    "state": "validate",
    "state_display": "Approved",
    "name": "Family leave",
    "request_date_from": "2026-04-10",
    "request_date_to": "2026-04-12",
    "manager_id": 12,
    "manager_name": "HR Manager"
  },
  "errors": null
}
```

---

## 8) Refuse Time Off Request

### Endpoint

```http
POST /api/v1/timeoff/requests/<leave_id>/refuse
```

### Description

Refuses a time off request as manager.

### Rate limit

```text
20 requests / 60 seconds per user
```

### Request body

```json
{
  "reason": "Insufficient coverage"
}
```

### Behavior

- access is validated first
- if `reason` is provided and `message_post()` exists, the reason is posted in chatter
- then the service runs `action_refuse()` when available
- otherwise it falls back to writing state `refuse`

### Success response example

```json
{
  "success": true,
  "message": "Time off request refused successfully.",
  "data": {
    "id": 15,
    "employee_id": 7,
    "employee_name": "John Doe",
    "leave_type_id": 1,
    "leave_type_name": "Paid Time Off",
    "state": "refuse",
    "state_display": "Refused",
    "name": "Family leave",
    "request_date_from": "2026-04-10",
    "request_date_to": "2026-04-12",
    "manager_id": 12,
    "manager_name": "HR Manager"
  },
  "errors": null
}
```

---

## 9) List Manager Requests

### Endpoint

```http
GET /api/v1/timeoff/manager/requests?state=<state>&page=1&per_page=20
```

### Description

Returns paginated time off requests visible to the authenticated manager.

### Rate limit

```text
60 requests / 60 seconds per user
```

### Query parameters

| Parameter | Type | Required | Description |
|---|---|---:|---|
| `state` | string | No | Optional state filter |
| `page` | integer | No | Default pagination page |
| `per_page` | integer | No | Items per page, from 1 to 100 |

### Manager visibility logic

A manager can access a request if one of these is true:

- the target employee's `parent_id.user_id` matches the manager user
- the target employee's department manager user matches the manager user

### Success response example

```json
{
  "success": true,
  "message": "Manager time off requests retrieved successfully.",
  "data": [
    {
      "id": 21,
      "employee_id": 18,
      "employee_name": "Jane Smith",
      "leave_type_id": 2,
      "leave_type_name": "Sick Leave",
      "state": "confirm",
      "state_display": "To Approve",
      "name": "Medical leave",
      "request_date_from": "2026-04-14",
      "request_date_to": "2026-04-15",
      "manager_id": 12,
      "manager_name": "HR Manager"
    }
  ],
  "errors": null,
  "pagination": {
    "page": 1,
    "per_page": 20,
    "total": 12,
    "pages": 1
  }
}
```

---

# Serializer Output Reference

## Leave request object

```json
{
  "id": 15,
  "employee_id": 7,
  "employee_name": "John Doe",
  "leave_type_id": 1,
  "leave_type_name": "Paid Time Off",
  "state": "confirm",
  "state_display": "To Approve",
  "name": "Family leave",
  "request_date_from": "2026-04-10",
  "request_date_to": "2026-04-12",
  "manager_id": 12,
  "manager_name": "HR Manager"
}
```

## Leave type object

```json
{
  "id": 1,
  "name": "Paid Time Off",
  "requires_allocation": true,
  "color": 2
}
```

## Balance object

```json
{
  "leave_type_id": 1,
  "leave_type_name": "Paid Time Off",
  "remaining_days": 12.0,
  "allocated_days": 15.0,
  "taken_days": 3.0,
  "color_hex": "#875A7B"
}
```

---

# Integration Flow Recommendation

## Employee app flow

1. login and get JWT token
2. call `GET /api/v1/timeoff/types`
3. call `GET /api/v1/timeoff/balance`
4. create request using `POST /api/v1/timeoff/requests`
5. list requests using `GET /api/v1/timeoff/requests`
6. allow cancellation through `POST /api/v1/timeoff/requests/<id>/cancel`

## Manager app flow

1. login and get JWT token
2. call `GET /api/v1/timeoff/manager/requests`
3. approve using `/approve`
4. validate using `/validate`
5. refuse using `/refuse`

---

# Error Handling Notes

Possible exception types raised by the service layer include:

- `ValidationError`
- `AccessError`
- `UserError`

Examples:

- `No employee linked to this user in the selected company.`
- `The selected leave type does not exist.`
- `Unsupported state filter: <state>`
- `You are not allowed to access this time off request.`
- `This time off request cannot be cancelled.`
- `Cancellation reason is required.`
- `You are not allowed to manage this time off request.`
- `Unsupported manager action: <action>`

---

# Security and Middleware

The addon uses the following shared middleware from `ao_base_api`:

- `@jwt_required`
- `@authorize(...)` for manager-only routes
- `@handle_exceptions`
- `@rate_limit(...)`
- `@log_request`

This means every endpoint already has a consistent security and response model.

---

# Internal File Structure

```text
ao_timeoff_api/
├── controllers/
│   └── timeoff_controller.py
├── services/
│   └── timeoff_service.py
├── repositories/
│   └── timeoff_repository.py
├── serializers/
│   └── timeoff_serializer.py
├── validators/
│   └── timeoff_validator.py
└── utils/
    └── timeoff_utils.py
```

---

# Practical Integration Notes

- always send valid JSON body for POST endpoints
- always include JWT token
- do not assume all Odoo databases use exactly the same workflow internals; this addon already includes fallbacks for approve/validate/refuse/cancel behavior
- for employee listing screens, rely on `state_display` for UI labels
- for manager approval flows, treat `approve` and `validate` as two separate actions
- for cancellation UI, require a mandatory reason field on the client side before submitting

---

# Summary

This addon provides a complete time off API for:

- employee leave creation
- employee leave listing
- leave balances
- leave types
- cancellation
- manager review queues
- manager approve / validate / refuse actions

It is ready to be consumed by mobile apps, portals, or third-party frontends using JWT authentication.
