# AO Face Recognition API

`ao_face_recognition_api` exposes UUID verification, UUID registration, and face upload endpoints on top of `ao_base_api`.

This refined version keeps the migrated behavior aligned with the old source module:
- `uuid.model`
- `image.model`
- `hr.employee.checked_toggle_flag`
- `hr.employee.uuid_ids`

It preserves the original UUID logic in the service layer instead of leaving it in the model.
