# Payroll API Integration Guide

This document explains how to integrate with `ao_payroll_api`.

## Base URL
```text
http://localhost:8069
```

Use your deployment URL in production.

## Authentication
This module uses `ao_base_api` JWT authentication.

### Login
```http
POST /api/v1/auth/login
Content-Type: application/json
```

Request body:
```json
{
  "login": "admin",
  "password": "admin",
  "device_info": "Postman"
}
```

Successful response:
```json
{
  "success": true,
  "message": "Login successful",
  "data": {
    "access_token": "eyJ...",
    "refresh_token": "eyJ..."
  },
  "errors": null
}
```

Use the access token in all payroll requests:
```http
Authorization: Bearer <access_token>
```

## Endpoints

### 1) List Payslips
```http
GET /api/v1/payroll/payslips
Authorization: Bearer <access_token>
```

Response example:
```json
{
  "success": true,
  "message": "Payslips retrieved successfully.",
  "data": [
    {
      "id": 12,
      "name": "Salary Slip - April 2026",
      "state": "done",
      "state_display": "Done",
      "date_from": "2026-04-01",
      "date_to": "2026-04-30",
      "period": "2026-04-01 → 2026-04-30",
      "employee_id": 7,
      "employee_name": "John Doe",
      "net_salary": 15000.0
    }
  ],
  "errors": null
}
```

### 2) Payslip Detail
```http
GET /api/v1/payroll/payslips/12
Authorization: Bearer <access_token>
```

Response example:
```json
{
  "success": true,
  "message": "Payslip retrieved successfully.",
  "data": {
    "id": 12,
    "name": "Salary Slip - April 2026",
    "number": "SLIP/2026/04/0001",
    "state": "done",
    "state_display": "Done",
    "employee_id": 7,
    "employee_name": "John Doe",
    "date_from": "2026-04-01",
    "date_to": "2026-04-30",
    "period": "2026-04-01 → 2026-04-30",
    "net_salary": 15000.0,
    "currency": "EGP",
    "lines": [
      {
        "id": 101,
        "code": "BASIC",
        "name": "Basic Salary",
        "category": "Basic",
        "quantity": 1.0,
        "amount": 12000.0,
        "total": 12000.0
      },
      {
        "id": 102,
        "code": "NET",
        "name": "Net Salary",
        "category": "Net",
        "quantity": 1.0,
        "amount": 15000.0,
        "total": 15000.0
      }
    ]
  },
  "errors": null
}
```

## Error Handling

### Unauthorized
```json
{
  "success": false,
  "message": "InvalidToken",
  "data": null,
  "errors": {
    "type": "InvalidToken",
    "detail": "Invalid or expired token"
  }
}
```

### Access denied
```json
{
  "success": false,
  "message": "AccessError",
  "data": null,
  "errors": {
    "type": "AccessError",
    "detail": "You are not allowed to access this payslip"
  }
}
```

### Missing record
```json
{
  "success": false,
  "message": "ValidationError",
  "data": null,
  "errors": {
    "type": "ValidationError",
    "detail": "Payslip not found."
  }
}
```
