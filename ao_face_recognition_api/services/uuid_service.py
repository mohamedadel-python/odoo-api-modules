from odoo.exceptions import AccessError, UserError, ValidationError

from ..repositories.uuid_repository import UUIDRepository
from ..serializers.uuid_serializer import UUIDSerializer

class UUIDService:
    @staticmethod
    def _get_employee(env, user):
        employee = UUIDRepository.get_employee_by_user(env, user.id, company=env.company)
        if not employee:
            raise ValidationError("No employee linked to this user in the selected company.")
        return employee

    @staticmethod
    def _ensure_uuid_value(uuid_value):
        uuid_value = (uuid_value or "").strip()
        if not uuid_value:
            raise ValidationError("UUID is required.")
        return uuid_value

    @staticmethod
    def _is_uuid_approved(record):
        return bool(record and record.approval_flag)

    @staticmethod
    def check_and_update_uuid(env, user, uuid_value):
        employee = UUIDService._get_employee(env, user)
        uuid_value = UUIDService._ensure_uuid_value(uuid_value)
        existing_uuid = UUIDRepository.get_uuid_by_value_and_employee(env, uuid_value, employee.id)

        if employee.sudo().checked_toggle_flag is False:
            if existing_uuid:
                if UUIDService._is_uuid_approved(existing_uuid):
                    return {"state": "approved", "message": "UUID is approved!", "uuid": UUIDSerializer.serialize_uuid(existing_uuid)}
                raise UserError("UUID is not approved!")
            raise UserError("UUID is not accepted, and cannot create new ones!")

        if existing_uuid:
            if UUIDService._is_uuid_approved(existing_uuid):
                return {"state": "approved", "message": "UUID is approved!", "uuid": UUIDSerializer.serialize_uuid(existing_uuid)}
            raise UserError("UUID is not approved!")

        created = UUIDRepository.create_uuid(env, {"uuid": uuid_value, "employee_id": employee.id, "approval_flag": True})
        UUIDRepository.write_uuid(created, {"approval_flag": True})
        return {"state": "created", "message": "UUID registered, and pending approval!", "uuid": UUIDSerializer.serialize_uuid(created)}

    @staticmethod
    def check_and_update_bio(env, user, uuid_value):
        employee = UUIDService._get_employee(env, user)
        uuid_value = UUIDService._ensure_uuid_value(uuid_value)
        existing_uuid = UUIDRepository.get_uuid_by_value_and_employee(env, uuid_value, employee.id)
        if employee.sudo().checked_toggle_flag:
            if not existing_uuid:
                existing_uuid = UUIDRepository.create_uuid(env, {"uuid": uuid_value, "employee_id": employee.id, "approval_flag": True})
                UUIDRepository.write_uuid(existing_uuid, {"approval_flag": True})
            return {"state": "approved", "message": "UUID verification successful", "uuid": UUIDSerializer.serialize_uuid(existing_uuid)}
        return {"state": "rejected", "message": "UUID verification failed", "uuid": UUIDSerializer.serialize_uuid(existing_uuid) if existing_uuid else None}

    @staticmethod
    def register_uuid(env, user, uuid_value):
        employee = UUIDService._get_employee(env, user)
        uuid_value = UUIDService._ensure_uuid_value(uuid_value)
        if employee.checked_toggle_flag is False:
            raise AccessError("You can't add UUIDs")
        existing_uuid = UUIDRepository.get_uuid_by_value_and_employee(env, uuid_value, employee.id)
        if existing_uuid:
            return {"state": "created", "message": "UUID already exists.", "uuid": UUIDSerializer.serialize_uuid(existing_uuid)}
        created = UUIDRepository.create_uuid(env, {"uuid": uuid_value, "employee_id": employee.id, "approval_flag": False})
        return {"state": "created", "message": "UUID registered successfully.", "uuid": UUIDSerializer.serialize_uuid(created)}

    @staticmethod
    def upload_face_image(env, user, image_base64, filename="face.png", mimetype="image/png"):
        employee = UUIDService._get_employee(env, user)
        if not image_base64:
            raise ValidationError("image content is required.")
        return UUIDRepository.create_image(env, {"name": filename or "face.png", "images": image_base64, "employee_id_rel": employee.id, "mimetype": mimetype or "image/png"})
