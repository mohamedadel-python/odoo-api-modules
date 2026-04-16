class UUIDSerializer:
    @staticmethod
    def _state_from_record(record):
        if record.approval_flag:
            return "approved"
        if record.approval_date or record.rejection_date:
            return "rejected"
        return "created"

    @staticmethod
    def serialize_uuid(record):
        return {
            "id": record.id,
            "uuid": record.uuid or "",
            "employee_id": record.employee_id.id if record.employee_id else False,
            "employee_name": record.employee_id.name if record.employee_id else "",
            "employee_connect": record.employee_connect.id if record.employee_connect else False,
            "approval_flag": bool(record.approval_flag),
            "approval_date": str(record.approval_date or ""),
            "rejection_date": str(record.rejection_date or ""),
            "state": UUIDSerializer._state_from_record(record),
        }

    @staticmethod
    def serialize_image(record):
        return {
            "id": record.id,
            "name": record.name or "",
            "employee_id": record.employee_id_rel.id if record.employee_id_rel else False,
            "employee_name": record.employee_id_rel.name if record.employee_id_rel else "",
            "mimetype": record.mimetype or "",
        }

    @staticmethod
    def serialize_service_result(result):
        return {
            "state": result.get("state"),
            "message": result.get("message"),
            "uuid": result.get("uuid"),
        }
