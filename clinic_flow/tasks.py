"""Scheduled jobs (registered in hooks.scheduler_events)."""

import frappe
from frappe import _
from frappe.utils import add_to_date, getdate, now_datetime, today

from clinic_flow.notifications import send_appointment_reminder
from clinic_flow.utils.scheduling import get_appointment_datetime


def send_appointment_reminders():
	"""Runs every 15 minutes. Reminds patients whose appointment starts within the reminder window."""
	settings = frappe.get_cached_doc("Clinic Settings")
	if not settings.send_appointment_reminders:
		return

	now = now_datetime()
	window_end = add_to_date(now, hours=int(settings.reminder_hours_before or 24))
	candidates = frappe.get_all(
		"Patient Appointment",
		filters={
			"status": "Scheduled",
			"reminder_sent": 0,
			"appointment_date": ("between", [getdate(now), getdate(window_end)]),
		},
		pluck="name",
	)

	for name in candidates:
		appt = frappe.get_doc("Patient Appointment", name)
		if not (now <= get_appointment_datetime(appt) <= window_end):
			continue
		try:
			send_appointment_reminder(appt)
			appt.db_set("reminder_sent", 1, update_modified=False)
		except Exception:
			frappe.log_error(title=f"ClinicFlow: reminder failed for {name}")


def mark_no_show_appointments():
	"""Runs daily. Scheduled appointments from previous days that never checked in become No Show."""
	if not frappe.db.get_single_value("Clinic Settings", "auto_mark_no_show"):
		return

	names = frappe.get_all(
		"Patient Appointment",
		filters={"status": "Scheduled", "appointment_date": ("<", today())},
		pluck="name",
	)
	for name in names:
		frappe.db.set_value("Patient Appointment", name, "status", "No Show")
	if names:
		frappe.logger("clinic_flow").info(f"Marked {len(names)} appointments as No Show")


def notify_low_stock_medications():
	"""Runs daily. Emails pharmacists and clinic managers a list of medications below reorder level."""
	low = frappe.db.sql(
		"""
		select name, medication_name, stock_qty, reorder_level
		from `tabMedication`
		where disabled = 0 and reorder_level > 0 and stock_qty <= reorder_level
		order by (stock_qty - reorder_level) asc
		""",
		as_dict=True,
	)
	if not low:
		return

	recipients = frappe.get_all(
		"Has Role",
		filters={"role": ("in", ["Pharmacist", "Clinic Manager"]), "parenttype": "User"},
		pluck="parent",
		distinct=True,
	)
	recipients = [
		u
		for u in recipients
		if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")
	]
	if not recipients:
		return

	rows = "".join(
		f"<tr><td>{frappe.utils.escape_html(m.medication_name)}</td>"
		f"<td style='text-align:right'>{m.stock_qty:g}</td><td style='text-align:right'>{m.reorder_level:g}</td></tr>"
		for m in low
	)
	frappe.sendmail(
		recipients=recipients,
		subject=_("{0} medications are at or below reorder level").format(len(low)),
		message=f"""<p>{_("These medications need restocking:")}</p>
		<table border="1" cellpadding="6" style="border-collapse:collapse">
		<tr><th>{_("Medication")}</th><th>{_("In Stock")}</th><th>{_("Reorder Level")}</th></tr>{rows}</table>""",
	)
