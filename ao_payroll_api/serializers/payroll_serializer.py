"""Payroll serializer.

This file converts payslip records into JSON-serializable dictionaries for the
payroll API.
"""

from odoo import fields


class PayrollSerializer:
    """Serialize payroll business objects into API payloads."""

    STATE_LABELS = {
        'draft': 'Draft',
        'verify': 'Waiting',
        'done': 'Done',
        'cancel': 'Cancelled',
        'paid': 'Paid',
    }

    @staticmethod
    def _format_date(value):
        """Format a date value as an ISO string."""
        if not value:
            return None
        if isinstance(value, str):
            return value
        return fields.Date.to_string(value)

    @staticmethod
    def _build_period(record):
        """Return a human-readable period string for a payslip."""
        date_from = PayrollSerializer._format_date(record.date_from)
        date_to = PayrollSerializer._format_date(record.date_to)
        if date_from and date_to:
            return f"{date_from} → {date_to}"
        return ''

    @staticmethod
    def _get_net_salary(record):
        """Extract the net salary amount from the payslip lines when available."""
        for line in getattr(record, 'line_ids', []):
            if (line.code or '').upper() == 'NET':
                return float(line.total or 0.0)
        return float(getattr(record, 'net_wage', 0.0) or 0.0)

    @staticmethod
    def serialize_payslip_summary(record):
        """Serialize one payslip for the list endpoint."""
        employee = record.employee_id
        return {
            'id': record.id,
            'name': record.name or '',
            'state': record.state or '',
            'state_display': PayrollSerializer.STATE_LABELS.get(record.state, record.state or ''),
            'date_from': PayrollSerializer._format_date(record.date_from),
            'date_to': PayrollSerializer._format_date(record.date_to),
            'period': PayrollSerializer._build_period(record),
            'employee_id': employee.id if employee else False,
            'employee_name': employee.name if employee else '',
            'net_salary': PayrollSerializer._get_net_salary(record),
        }

    @staticmethod
    def serialize_payslip_list(records):
        """Serialize a collection of payslips for list responses."""
        return [PayrollSerializer.serialize_payslip_summary(record) for record in records]

    @staticmethod
    def serialize_payslip_line(line):
        """Serialize one payslip line."""
        category = getattr(line, 'category_id', False)
        return {
            'id': line.id,
            'code': line.code or '',
            'name': line.name or '',
            'category': category.name if category else '',
            'quantity': float(line.quantity or 0.0),
            'amount': float(line.amount or 0.0),
            'total': float(line.total or 0.0),
        }

    @staticmethod
    def serialize_payslip_detail(record):
        """Serialize one detailed payslip response including lines."""
        employee = record.employee_id
        currency = getattr(record, 'company_id', False) and record.company_id.currency_id or False
        return {
            'id': record.id,
            'name': record.name or '',
            'number': getattr(record, 'number', '') or '',
            'state': record.state or '',
            'state_display': PayrollSerializer.STATE_LABELS.get(record.state, record.state or ''),
            'employee_id': employee.id if employee else False,
            'employee_name': employee.name if employee else '',
            'date_from': PayrollSerializer._format_date(record.date_from),
            'date_to': PayrollSerializer._format_date(record.date_to),
            'period': PayrollSerializer._build_period(record),
            'net_salary': PayrollSerializer._get_net_salary(record),
            'currency': currency.name if currency else '',
            'lines': [PayrollSerializer.serialize_payslip_line(line) for line in getattr(record, 'line_ids', [])],
        }
