
# Attendance Edit API Integration Guide

## Overview
This document describes how to integrate with the **Attendance Edit API** module.  
The module allows employees to request corrections to their attendance records and allows HR/Admin users to review and approve those requests.

The system follows a **request → review → approve** workflow instead of allowing employees to modify attendance records directly.

---

# 1. Architecture

The module is built using a layered structure:

### Controller Layer
Handles HTTP requests and authentication.

### Service Layer
Contains business logic:
- Ownership validation
- Company scope validation
- Datetime validation
- Approval workflow

### Repository Layer
Handles database operations:
- Fetch attendance
- Create edit request
- Update attendance
- Query requests

### Serializer Layer
Formats API responses consistently.

---

# 2. Authentication

All endpoints require **JWT authentication**.

### Login Endpoint
```
POST /api/v1/auth/login
```

### Request Body
```json
{
  "login": "admin",
  "password": "admin"
}
```

### Response
```json
{
  "success": true,
  "data": {
    "access_token": "JWT_TOKEN"
  }
}
```

### Authorization Header
```
Authorization: Bearer <JWT_TOKEN>
```

---

# 3. Multi-Company Behavior

The API respects Odoo's multi-company rules.

The environment is initialized using:

```
allowed_company_ids
```

Rules enforced:

- Users can only access attendance records belonging to their companies.
- Attendance must belong to the employee linked to the authenticated user.
- Attendance records outside the allowed companies are rejected.

Validation example:

```
attendance.employee_id.company_id.id in allowed_company_ids
```

---

# 4. Attendance Edit Request Workflow

### Step 1 – Employee submits request
Employee sends correction request instead of modifying attendance directly.

### Step 2 – Request stored as Pending
Request is stored in:

```
hr.attendance.edit.request
```

State:
```
pending
```

### Step 3 – HR/Admin reviews request

### Step 4 – HR/Admin approves request

System will:
- Update attendance record
- Mark request as approved
- Store approver information

---

# 5. Endpoints

## 5.1 Create Attendance Edit Request

### Endpoint
```
POST /api/v1/attendance/edit-requests
```

### Description
Employee creates an attendance correction request.

### Request Body
```json
{
  "attendance_id": 15,
  "check_in_new": "2026-04-12 08:05:00",
  "check_out_new": "2026-04-12 17:10:00"
}
```

### Validation Rules

Before creating the request:

1. Attendance must exist
2. Attendance must belong to the employee
3. Attendance company must be allowed
4. `check_in_new < check_out_new`

### Success Response

```json
{
  "success": true,
  "message": "Attendance edit request submitted successfully",
  "data": {
    "id": 7,
    "attendance_id": 15,
    "state": "pending"
  }
}
```

---

## 5.2 Get My Edit Requests

### Endpoint

```
GET /api/v1/attendance/edit-requests
```

### Description
Returns all edit requests created by the authenticated employee.

### Response Example

```json
{
  "success": true,
  "data": [
    {
      "id": 7,
      "attendance_id": 15,
      "check_in_old": "2026-04-12 08:30:40",
      "check_out_old": "2026-04-12 16:53:00",
      "check_in_new": "2026-04-12 08:05:00",
      "check_out_new": "2026-04-12 17:10:00",
      "state": "pending"
    }
  ]
}
```

---

## 5.3 Get All Edit Requests (HR/Admin)

### Endpoint

```
GET /api/v1/attendance/edit-requests/all
```

### Permissions

Required groups:

```
base.group_system
hr.group_hr_manager
```

### Features

Supports pagination:

```
?page=1&per_page=20
```

---

## 5.4 Approve Edit Request

### Endpoint

```
POST /api/v1/attendance/edit-requests/{request_id}/approve
```

Example:

```
POST /api/v1/attendance/edit-requests/7/approve
```

### What Happens

System will:

1. Validate request exists
2. Validate request is still pending
3. Update attendance record
4. Change request state to approved
5. Store approver info

### Response Example

```json
{
  "success": true,
  "message": "Attendance edit request approved successfully"
}
```

---

## 5.5 Direct Attendance Update (Admin)

### Endpoint

```
PUT /api/v1/attendance/{attendance_id}
```

### Description

Allows HR/Admin to update attendance directly without using the request workflow.

### Request Body

```json
{
  "check_in": "2026-04-12 08:00:00",
  "check_out": "2026-04-12 17:00:00"
}
```

---

# 6. Business Rules

### Employee Rules

Employees:

- Cannot modify attendance directly
- Must submit edit requests

### HR/Admin Rules

HR/Admin users:

- Can view all requests
- Can approve requests
- Can update attendance directly

### System Validations

System enforces:

- Attendance ownership validation
- Company scope validation
- Datetime consistency validation

---

# 7. Response Structure

All API responses follow this format:

```
{
  "success": true | false,
  "message": "message",
  "data": {},
  "errors": {}
}
```

---

# 8. Recommended Frontend Flow

### Employee

1. Login
2. Fetch attendance records
3. Select record
4. Submit edit request

### HR/Admin

1. View pending requests
2. Review requested changes
3. Approve request

---

# 9. Integration Checklist

Before production deployment ensure:

- JWT authentication working
- Employee linked to user
- Multi-company scope validated
- All endpoints tested
- HR permissions configured
- Datetime format standardized
