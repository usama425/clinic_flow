# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import datetime

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, now_datetime, today

from clinic_flow.notifications import send_appointment_cancellation, send_appointment_confirmation
from clinic_flow.utils.scheduling import (
	combine,
	find_slot,
	get_consultation_fee,
	get_settings,
	td_to_str,
	to_timedelta,
	validate_booking,
)

# Allowed status transitions. "Completed" is set by Patient Encounter on submit.
TRANSITIONS = {
	"Scheduled": {"Checked In", "Cancelled", "No Show"},
	"Checked In": {"In Consultation", "Cancelled", "No Show"},
	"In Consultation": {"Completed", "Checked In"},
	"Completed": {"In Consultation"},
	"Cancelled": set(),
	"No Show": {"Scheduled"},
}
CLOSED_STATUSES = ("Completed", "Cancelled", "No Show")


def _norm(fieldname, value):
	"""Compare dates and times by value, not by their string form (09:00:00 vs 9:00:00)."""
	if not value:
		return None
	if fieldname == "appointment_time":
		return to_timedelta(value)
	if fieldname == "appointment_date":
		return getdate(value)
	return value


class PatientAppointment(Document):
	def validate(self):
		self.set_duration()
		self.validate_locked_fields()
		self.validate_date()
		if self.status not in ("Cancelled", "No Show") and self.booking_changed():
			validate_booking(
				self.doctor,
				self.patient,
				self.appointment_date,
				self.appointment_time,
				self.duration,
				exclude=None if self.is_new() else self.name,
				walk_in=self.appointment_type == "Walk In",
			)
		self.set_fee()

	def after_insert(self):
		if self.status == "Scheduled":
			try:
				send_appointment_confirmation(self)
			except Exception:
				frappe.log_error(title=f"ClinicFlow: confirmation email failed for {self.name}")

	def on_update(self):
		frappe.publish_realtime(
			"clinic_queue_updated",
			{"appointment": self.name, "date": str(self.appointment_date), "doctor": self.doctor},
			after_commit=True,
		)

	def on_trash(self):
		if self.status in ("Completed", "In Consultation"):
			frappe.throw(_("A completed or in-progress appointment cannot be deleted. Cancel it instead."))

	# ------------------------------------------------------------------ validation helpers

	def booking_changed(self) -> bool:
		"""True for new appointments, reschedules and un-cancelling (No Show -> Scheduled)."""
		if self.is_new():
			return True
		before = self.get_doc_before_save()
		if not before:
			return True
		if before.status in ("Cancelled", "No Show"):
			return True
		return any(
			_norm(f, before.get(f)) != _norm(f, self.get(f))
			for f in ("patient", "doctor", "appointment_date", "appointment_time", "appointment_type")
		)

	def set_duration(self):
		slot = (
			find_slot(self.doctor, self.appointment_date, self.appointment_time)
			if self.appointment_time
			else None
		)
		self.duration = (
			slot.duration if slot else int(self.duration or get_settings().default_slot_duration or 15)
		)
		start = to_timedelta(self.appointment_time)
		self.end_time = td_to_str(start + datetime.timedelta(minutes=self.duration))

	def validate_locked_fields(self):
		if self.is_new():
			return
		before = self.get_doc_before_save()
		if not before or before.status not in CLOSED_STATUSES:
			return
		for field in ("patient", "doctor", "appointment_date", "appointment_time"):
			if _norm(field, before.get(field)) != _norm(field, self.get(field)):
				frappe.throw(
					_("{0} cannot be changed on a {1} appointment.").format(
						frappe.bold(self.meta.get_label(field)), before.status
					)
				)

	def validate_date(self):
		if not (self.is_new() and self.status == "Scheduled" and self.appointment_type != "Walk In"):
			return
		start = combine(self.appointment_date, to_timedelta(self.appointment_time))
		if start < now_datetime():
			frappe.throw(
				_("Appointment time is in the past. Use the Walk In type for patients already at the clinic.")
			)

	def set_fee(self):
		if self.clinic_invoice:
			return  # fee is frozen once billed
		self.consultation_fee, is_follow_up = get_consultation_fee(
			self.doctor, self.patient, self.appointment_date
		)
		self.is_follow_up = int(is_follow_up)

	# ------------------------------------------------------------------ status machine

	def set_status(self, new_status: str, reason: str | None = None):
		if new_status not in TRANSITIONS.get(self.status, set()):
			frappe.throw(
				_("Cannot change status from {0} to {1}.").format(
					frappe.bold(self.status), frappe.bold(new_status)
				),
				title=_("Invalid Status Change"),
			)
		self.status = new_status
		if reason:
			self.cancellation_reason = reason
		self.save()

	@frappe.whitelist()
	def check_in(self):
		if getdate(self.appointment_date) != getdate(today()):
			frappe.throw(_("Patients can only be checked in on the day of their appointment."))
		self.set_status("Checked In")
		if get_settings().auto_create_invoice and not self.clinic_invoice:
			self.create_invoice()
		return self.status

	@frappe.whitelist()
	def start_consultation(self):
		"""Moves the appointment to In Consultation and returns the encounter to open."""
		existing = frappe.db.get_value("Patient Encounter", {"appointment": self.name, "docstatus": ("<", 2)})
		if self.status == "Checked In":
			self.set_status("In Consultation")
		if existing:
			return existing

		encounter = frappe.get_doc(
			{
				"doctype": "Patient Encounter",
				"appointment": self.name,
				"patient": self.patient,
				"doctor": self.doctor,
				"encounter_date": today(),
				"chief_complaint": self.notes or _("To be recorded"),
				"vital_signs": frappe.db.get_value(
					"Vital Signs", {"appointment": self.name}, "name", order_by="recorded_on desc"
				),
			}
		)
		encounter.insert()
		return encounter.name

	@frappe.whitelist()
	def mark_no_show(self):
		self.set_status("No Show")

	@frappe.whitelist()
	def cancel_appointment(self, reason: str | None = None):
		if (
			self.clinic_invoice
			and frappe.db.get_value("Clinic Invoice", self.clinic_invoice, "docstatus") == 1
		):
			frappe.throw(_("Cancel the submitted invoice {0} first.").format(self.clinic_invoice))
		self.set_status("Cancelled", reason or _("Cancelled"))
		if (
			self.clinic_invoice
			and frappe.db.get_value("Clinic Invoice", self.clinic_invoice, "docstatus") == 0
		):
			draft = self.clinic_invoice
			self.db_set("clinic_invoice", None)  # unlink first so the delete passes link checks
			frappe.delete_doc("Clinic Invoice", draft, ignore_permissions=True)
		try:
			send_appointment_cancellation(self)
		except Exception:
			frappe.log_error(title=f"ClinicFlow: cancellation email failed for {self.name}")

	@frappe.whitelist()
	def reschedule(self, appointment_date: str, appointment_time: str):
		if self.status != "Scheduled":
			frappe.throw(_("Only scheduled appointments can be rescheduled."))
		self.appointment_date = appointment_date
		self.appointment_time = appointment_time
		self.reminder_sent = 0
		self.save()

	@frappe.whitelist()
	def create_invoice(self):
		if self.clinic_invoice:
			return self.clinic_invoice
		description = _("{0} consultation - Dr. {1}").format(
			_("Follow-up") if self.is_follow_up else _("New"), self.doctor_name
		)
		invoice = frappe.get_doc(
			{
				"doctype": "Clinic Invoice",
				"patient": self.patient,
				"appointment": self.name,
				"doctor": self.doctor,
				"posting_date": today(),
				"items": [
					{
						"item_type": "Consultation",
						"description": description,
						"qty": 1,
						"rate": self.consultation_fee or 0,
						"reference_doctype": "Patient Appointment",
						"reference_name": self.name,
					}
				],
			}
		)
		invoice.insert(ignore_permissions=True)
		self.db_set("clinic_invoice", invoice.name)
		return invoice.name


@frappe.whitelist()
def get_events(start, end, filters=None):
	"""Calendar view data source."""
	from frappe.desk.calendar import get_event_conditions

	conditions = get_event_conditions("Patient Appointment", filters)
	rows = frappe.db.sql(
		f"""
		select name, patient_name, doctor_name, status, appointment_date, appointment_time, end_time
		from `tabPatient Appointment`
		where appointment_date between %(start)s and %(end)s
			and status != 'Cancelled' {conditions}
		""",
		{"start": getdate(start), "end": getdate(end)},
		as_dict=True,
	)
	colors = {
		"Scheduled": "#2490ef",
		"Checked In": "#f59f00",
		"In Consultation": "#7048e8",
		"Completed": "#2f9e44",
		"No Show": "#868e96",
	}
	for r in rows:
		r.start = f"{r.appointment_date} {r.appointment_time}"
		r.end = f"{r.appointment_date} {r.end_time or r.appointment_time}"
		r.title = f"{r.patient_name} · Dr. {r.doctor_name}"
		r.color = colors.get(r.status)
		r.allDay = 0
	return rows
