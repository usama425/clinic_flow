import frappe
from frappe import _

from clinic_flow.utils.permissions import get_patient_for_user
from clinic_flow.utils.scheduling import max_booking_date

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in to book an appointment."), frappe.PermissionError)

	settings = frappe.get_cached_doc("Clinic Settings")
	context.no_breadcrumbs = 0
	context.show_sidebar = True
	context.title = _("Book an Appointment")
	context.clinic = settings
	context.booking_enabled = bool(settings.allow_portal_booking)
	context.patient = get_patient_for_user()
	context.today = frappe.utils.today()
	context.max_date = str(max_booking_date() or "")
	context.doctors = frappe.get_all(
		"Doctor",
		filters={"status": "Active"},
		fields=["name", "doctor_name", "department", "qualification", "consultation_fee", "image", "bio"],
		order_by="department asc, doctor_name asc",
	)
	context.departments = sorted({d.department for d in context.doctors if d.department})
	return context
