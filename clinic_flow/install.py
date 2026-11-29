import frappe
from frappe import _

CLINIC_ROLES = {
	# role: desk access
	"Clinic Manager": 1,
	"Doctor": 1,
	"Receptionist": 1,
	"Lab Technician": 1,
	"Pharmacist": 1,
	"Patient": 0,
}

DEFAULT_DEPARTMENTS = [
	"General Medicine",
	"Pediatrics",
	"Gynecology",
	"Cardiology",
	"Dermatology",
	"ENT",
	"Orthopedics",
	"Pathology",
]

# Normally created by the setup wizard; Patient links to Gender, so make sure they exist.
DEFAULT_GENDERS = ["Male", "Female", "Other", "Prefer not to say"]


def after_install():
	create_roles()
	create_genders()
	create_departments()
	setup_default_settings()
	frappe.db.commit()
	print(_("ClinicFlow installed. Open /desk/clinicflow to get started."))


def before_tests():
	frappe.clear_cache()
	after_install()


def before_uninstall():
	# Portal users created for patients keep working as plain website users.
	pass


def create_roles():
	for role, desk_access in CLINIC_ROLES.items():
		if frappe.db.exists("Role", role):
			frappe.db.set_value("Role", role, "desk_access", desk_access)
			continue
		frappe.get_doc(
			{"doctype": "Role", "role_name": role, "desk_access": desk_access, "home_page": ""}
		).insert(ignore_permissions=True)


def create_genders():
	for gender in DEFAULT_GENDERS:
		if not frappe.db.exists("Gender", gender):
			frappe.get_doc({"doctype": "Gender", "gender": gender}).insert(ignore_permissions=True)


def create_departments():
	for name in DEFAULT_DEPARTMENTS:
		if not frappe.db.exists("Medical Department", name):
			frappe.get_doc({"doctype": "Medical Department", "department_name": name}).insert(
				ignore_permissions=True
			)


def setup_default_settings():
	settings = frappe.get_single("Clinic Settings")
	if settings.clinic_name:
		return
	settings.clinic_name = frappe.db.get_single_value("Website Settings", "app_name") or "ClinicFlow Clinic"
	settings.default_slot_duration = 15
	settings.max_advance_booking_days = 30
	settings.cancellation_window_hours = 4
	settings.allow_portal_booking = 1
	settings.auto_mark_no_show = 1
	settings.auto_create_invoice = 1
	settings.send_appointment_reminders = 1
	settings.reminder_hours_before = 24
	settings.currency = frappe.db.get_default("currency") or "PKR"
	settings.flags.ignore_mandatory = True
	settings.save(ignore_permissions=True)
