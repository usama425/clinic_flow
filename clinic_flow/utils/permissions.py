"""Row-level permission rules.

* A Doctor (who is not a Clinic Manager) only sees their own appointments and encounters.
* A Patient (portal user) only sees records that belong to their own Patient record.
"""

import frappe

STAFF_ROLES = {"System Manager", "Clinic Manager", "Receptionist", "Lab Technician", "Pharmacist"}


def _roles(user=None):
	return set(frappe.get_roles(user or frappe.session.user))


def is_staff(user=None) -> bool:
	return bool(_roles(user) & STAFF_ROLES)


def get_doctor_for_user(user=None) -> str | None:
	return frappe.db.get_value("Doctor", {"user": user or frappe.session.user}, "name")


def get_patient_for_user(user=None) -> str | None:
	return frappe.db.get_value("Patient", {"user": user or frappe.session.user}, "name")


def has_app_permission() -> bool:
	if frappe.session.user == "Administrator":
		return True
	return bool(_roles() & (STAFF_ROLES | {"Doctor"}))


def _patient_condition(doctype: str, user: str) -> str | None:
	"""Return a SQL condition for portal patients, or None when no restriction applies."""
	if is_staff(user) or "Doctor" in _roles(user):
		return None
	patient = get_patient_for_user(user)
	if not patient:
		return "1=0"
	return f"`tab{doctype}`.`patient` = {frappe.db.escape(patient)}"


def appointment_query(user=None):
	user = user or frappe.session.user
	if user == "Administrator" or is_staff(user):
		return ""
	if "Doctor" in _roles(user):
		doctor = get_doctor_for_user(user)
		return f"`tabPatient Appointment`.`doctor` = {frappe.db.escape(doctor)}" if doctor else "1=0"
	return _patient_condition("Patient Appointment", user) or ""


def encounter_query(user=None):
	user = user or frappe.session.user
	if user == "Administrator" or is_staff(user):
		return ""
	if "Doctor" in _roles(user):
		doctor = get_doctor_for_user(user)
		return f"`tabPatient Encounter`.`doctor` = {frappe.db.escape(doctor)}" if doctor else "1=0"
	return "1=0"


def patient_owned_query(user=None, doctype=None):
	user = user or frappe.session.user
	if user == "Administrator":
		return ""
	return _patient_condition(doctype, user) or ""


def has_patient_record_permission(doc, ptype=None, user=None):
	"""Portal patients can only open their own records. Everyone else falls through to role permissions."""
	user = user or frappe.session.user
	if user == "Administrator" or is_staff(user) or "Doctor" in _roles(user):
		return True
	if "Patient" not in _roles(user):
		return True
	return doc.get("patient") == get_patient_for_user(user)


def unlink_user_on_delete(doc, method=None):
	for doctype in ("Patient", "Doctor"):
		for name in frappe.get_all(doctype, filters={"user": doc.name}, pluck="name"):
			frappe.db.set_value(doctype, name, "user", None)
