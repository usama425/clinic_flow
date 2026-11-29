"""Whitelisted endpoints used by the patient portal, the Clinic Queue page and the desk forms."""

import frappe
from frappe import _
from frappe.utils import add_to_date, cint, getdate, now_datetime, today

from clinic_flow.utils.permissions import get_doctor_for_user, get_patient_for_user
from clinic_flow.utils.scheduling import (
	get_appointment_datetime,
	get_available_slots,
	max_booking_date,
)

# ----------------------------------------------------------------------------- shared


@frappe.whitelist()
def get_slots(doctor: str, date: str, appointment: str | None = None) -> list[dict]:
	"""Available slots for a doctor on a date. Used by the desk form and the portal."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in to see available slots."), frappe.PermissionError)
	return get_available_slots(doctor, date, exclude_appointment=appointment)


@frappe.whitelist()
def get_patient_history(patient: str) -> dict:
	"""Previous encounters, lab tests, prescriptions and vitals for the consultation sidebar."""
	frappe.has_permission("Patient", "read", patient, throw=True)
	return {
		"patient": frappe.db.get_value(
			"Patient",
			patient,
			["patient_name", "age", "gender", "blood_group", "allergies", "chronic_conditions"],
			as_dict=True,
		),
		"encounters": frappe.get_all(
			"Patient Encounter",
			filters={"patient": patient, "docstatus": 1},
			fields=["name", "encounter_date", "doctor_name", "chief_complaint", "follow_up_date"],
			order_by="encounter_date desc",
			limit=10,
		),
		"diagnoses": frappe.db.sql(
			"""select d.diagnosis, d.icd_code, e.encounter_date
			from `tabEncounter Diagnosis` d join `tabPatient Encounter` e on e.name = d.parent
			where e.patient = %s and e.docstatus = 1 order by e.encounter_date desc limit 10""",
			patient,
			as_dict=True,
		),
		"lab_tests": frappe.get_all(
			"Lab Test",
			filters={"patient": patient, "docstatus": ("!=", 2)},
			fields=["name", "template", "status", "result_date", "has_abnormal_result"],
			order_by="creation desc",
			limit=10,
		),
		"vitals": frappe.get_all(
			"Vital Signs",
			filters={"patient": patient},
			fields=["recorded_on", "blood_pressure", "pulse", "temperature", "spo2", "bmi"],
			order_by="recorded_on desc",
			limit=5,
		),
	}


# ----------------------------------------------------------------------------- clinic queue page


@frappe.whitelist()
def get_queue(date: str | None = None, doctor: str | None = None) -> dict:
	frappe.has_permission("Patient Appointment", "read", throw=True)
	date = getdate(date or today())

	# doctors without the manager role always see only their own queue
	roles = set(frappe.get_roles())
	if "Doctor" in roles and not roles & {"Clinic Manager", "Receptionist", "System Manager"}:
		doctor = get_doctor_for_user()

	filters = {"appointment_date": date}
	if doctor:
		filters["doctor"] = doctor

	appointments = frappe.get_list(
		"Patient Appointment",
		filters=filters,
		fields=[
			"name",
			"patient",
			"patient_name",
			"mobile_no",
			"doctor",
			"doctor_name",
			"appointment_time",
			"appointment_type",
			"status",
			"source",
			"clinic_invoice",
			"notes",
		],
		order_by="appointment_time asc",
	)
	encounters = {
		e.appointment: e
		for e in frappe.get_all(
			"Patient Encounter",
			filters={"appointment": ("in", [a.name for a in appointments] or [""]), "docstatus": ("<", 2)},
			fields=["name", "appointment", "docstatus"],
		)
	}
	for a in appointments:
		a.appointment_time = str(a.appointment_time)
		enc = encounters.get(a.name)
		a.encounter = enc.name if enc else None

	counts = {}
	for a in appointments:
		counts[a.status] = counts.get(a.status, 0) + 1

	return {"date": str(date), "appointments": appointments, "counts": counts}


# ----------------------------------------------------------------------------- portal


def _current_patient() -> str:
	patient = get_patient_for_user()
	if not patient:
		frappe.throw(
			_("Your login is not linked to a patient record. Please contact the clinic."),
			frappe.PermissionError,
		)
	return patient


@frappe.whitelist()
def get_portal_doctors() -> list[dict]:
	return frappe.get_all(
		"Doctor",
		filters={"status": "Active"},
		fields=["name", "doctor_name", "department", "qualification", "consultation_fee", "image"],
		order_by="department asc, doctor_name asc",
	)


@frappe.whitelist(methods=["POST"])
def book_appointment(doctor: str, date: str, time: str, notes: str | None = None) -> dict:
	settings = frappe.get_cached_doc("Clinic Settings")
	if not settings.allow_portal_booking:
		frappe.throw(_("Online booking is turned off. Please call the clinic."))

	patient = _current_patient()
	date = getdate(date)
	if date < getdate(today()):
		frappe.throw(_("You cannot book an appointment in the past."))
	last_day = max_booking_date()
	if last_day and date > last_day:
		frappe.throw(_("Appointments can be booked up to {0} only.").format(frappe.format(last_day, "Date")))

	appt = frappe.get_doc(
		{
			"doctype": "Patient Appointment",
			"patient": patient,
			"doctor": doctor,
			"appointment_date": date,
			"appointment_time": time,
			"appointment_type": "New",
			"source": "Portal",
			"notes": notes,
		}
	)
	appt.insert(ignore_permissions=True)
	return {"name": appt.name, "status": appt.status}


@frappe.whitelist(methods=["POST"])
def cancel_my_appointment(appointment: str, reason: str | None = None) -> None:
	patient = _current_patient()
	appt = frappe.get_doc("Patient Appointment", appointment)
	if appt.patient != patient:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if appt.status != "Scheduled":
		frappe.throw(_("Only scheduled appointments can be cancelled."))

	window = cint(frappe.db.get_single_value("Clinic Settings", "cancellation_window_hours"))
	if window and get_appointment_datetime(appt) < add_to_date(now_datetime(), hours=window):
		frappe.throw(
			_("Appointments cannot be cancelled online within {0} hours. Please call the clinic.").format(
				window
			)
		)

	appt.flags.ignore_permissions = True
	appt.cancel_appointment(reason or _("Cancelled by patient from portal"))
