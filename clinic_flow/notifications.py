"""Email, SMS and in-app notifications for patients and staff."""

import frappe
from frappe import _
from frappe.utils import format_date

from clinic_flow.utils.jinja import format_time_12h


def _clinic():
	return frappe.get_cached_doc("Clinic Settings")


def _send_sms(numbers: list[str], message: str) -> None:
	numbers = [n for n in numbers if n]
	if not numbers or not frappe.db.get_single_value("SMS Settings", "sms_gateway_url"):
		return
	try:
		from frappe.core.doctype.sms_settings.sms_settings import send_sms

		send_sms(numbers, message, success_msg=False)
	except Exception:
		frappe.log_error(title="ClinicFlow: SMS failed")


def _send_email(recipients: list[str], subject: str, message: str, reference=None) -> None:
	recipients = [r for r in recipients if r]
	if not recipients:
		return
	kwargs = {"recipients": recipients, "subject": subject, "message": message, "now": False}
	if reference is not None:
		kwargs.update({"reference_doctype": reference.doctype, "reference_name": reference.name})
	frappe.sendmail(**kwargs)


def _appointment_summary(appt) -> str:
	return _("{0} with Dr. {1} on {2} at {3}").format(
		appt.patient_name,
		appt.doctor_name,
		format_date(appt.appointment_date),
		format_time_12h(appt.appointment_time),
	)


def send_appointment_confirmation(appt) -> None:
	email = frappe.db.get_value("Patient", appt.patient, "email")
	clinic = _clinic()
	_send_email(
		[email],
		_("Appointment confirmed at {0}").format(clinic.clinic_name),
		frappe.render_template(
			"clinic_flow/templates/emails/appointment_confirmation.html",
			{"doc": appt, "clinic": clinic, "time": format_time_12h(appt.appointment_time)},
		),
		reference=appt,
	)


def send_appointment_reminder(appt) -> None:
	clinic = _clinic()
	email = frappe.db.get_value("Patient", appt.patient, "email")
	_send_email(
		[email],
		_("Reminder: your appointment at {0}").format(clinic.clinic_name),
		frappe.render_template(
			"clinic_flow/templates/emails/appointment_reminder.html",
			{"doc": appt, "clinic": clinic, "time": format_time_12h(appt.appointment_time)},
		),
		reference=appt,
	)
	if clinic.send_sms_reminders:
		_send_sms(
			[appt.mobile_no], _("Reminder: {0}. {1}").format(_appointment_summary(appt), clinic.clinic_name)
		)


def send_appointment_cancellation(appt) -> None:
	email = frappe.db.get_value("Patient", appt.patient, "email")
	_send_email(
		[email],
		_("Appointment cancelled"),
		_("Your appointment ({0}) has been cancelled.").format(_appointment_summary(appt)),
		reference=appt,
	)


def notify_lab_report_ready(lab_test) -> None:
	patient = frappe.db.get_value("Patient", lab_test.patient, ["email", "user"], as_dict=True)
	clinic = _clinic()
	_send_email(
		[patient.email],
		_("Your {0} report is ready").format(lab_test.template),
		_("Dear {0},<br><br>Your {1} report is ready. {2}<br><br>{3}").format(
			lab_test.patient_name,
			lab_test.template,
			_("You can view it from My Lab Reports on the patient portal.") if patient.user else "",
			clinic.clinic_name,
		),
		reference=lab_test,
	)

	if lab_test.has_abnormal_result and lab_test.doctor:
		doctor_user = frappe.db.get_value("Doctor", lab_test.doctor, "user")
		if doctor_user:
			frappe.get_doc(
				{
					"doctype": "Notification Log",
					"for_user": doctor_user,
					"type": "Alert",
					"document_type": "Lab Test",
					"document_name": lab_test.name,
					"subject": _("Abnormal result in {0} for {1}").format(
						lab_test.template, lab_test.patient_name
					),
				}
			).insert(ignore_permissions=True)
