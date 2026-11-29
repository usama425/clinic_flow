import frappe
from frappe import _
from frappe.utils import add_to_date, cint, now_datetime

from clinic_flow.utils.permissions import get_patient_for_user
from clinic_flow.utils.scheduling import get_appointment_datetime

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in to see your appointments."), frappe.PermissionError)

	context.show_sidebar = True
	context.title = _("My Appointments")
	patient = get_patient_for_user()
	context.patient = patient
	context.upcoming, context.past = [], []
	if not patient:
		return context

	window = cint(frappe.db.get_single_value("Clinic Settings", "cancellation_window_hours"))
	cutoff = add_to_date(now_datetime(), hours=window)
	rows = frappe.get_all(
		"Patient Appointment",
		filters={"patient": patient},
		fields=[
			"name",
			"doctor_name",
			"department",
			"appointment_date",
			"appointment_time",
			"status",
			"clinic_invoice",
		],
		order_by="appointment_date desc, appointment_time desc",
		limit=50,
	)
	now = now_datetime()
	for r in rows:
		when = get_appointment_datetime(r)
		r.can_cancel = r.status == "Scheduled" and when > cutoff
		(
			context.upcoming if when >= now and r.status in ("Scheduled", "Checked In") else context.past
		).append(r)
	context.upcoming.reverse()

	context.prescriptions = frappe.get_all(
		"Prescription",
		filters={"patient": patient, "docstatus": 1},
		fields=["name", "doctor_name", "prescription_date"],
		order_by="prescription_date desc",
		limit=10,
	)
	return context
