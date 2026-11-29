# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today

from clinic_flow.utils.billing import add_items_to_invoice


class PatientEncounter(Document):
	def validate(self):
		self.validate_appointment()
		self.validate_diagnoses()
		if self.follow_up_date and getdate(self.follow_up_date) <= getdate(self.encounter_date):
			frappe.throw(_("Follow-up Date must be after the consultation date."))

	def validate_appointment(self):
		if not self.appointment:
			return
		appt = frappe.db.get_value(
			"Patient Appointment", self.appointment, ["patient", "doctor", "status"], as_dict=True
		)
		if appt.patient != self.patient:
			frappe.throw(_("Appointment {0} belongs to a different patient.").format(self.appointment))
		if appt.status in ("Cancelled", "No Show"):
			frappe.throw(_("Appointment {0} is {1}.").format(self.appointment, appt.status))
		dup = frappe.db.get_value(
			"Patient Encounter",
			{"appointment": self.appointment, "docstatus": ("<", 2), "name": ("!=", self.name or "")},
		)
		if dup:
			frappe.throw(
				_("Appointment already has consultation {0}.").format(
					frappe.get_desk_link("Patient Encounter", dup)
				)
			)

	def validate_diagnoses(self):
		primaries = [d for d in self.diagnoses if d.is_primary]
		if len(primaries) > 1:
			frappe.throw(_("Only one diagnosis can be marked as Primary."))
		if self.diagnoses and not primaries:
			self.diagnoses[0].is_primary = 1

	def before_submit(self):
		if not self.diagnoses:
			frappe.throw(_("Add at least one diagnosis before submitting the consultation."))

	def on_submit(self):
		self.create_prescription()
		self.create_lab_tests()
		self.complete_appointment()

	def on_cancel(self):
		self.ignore_linked_doctypes = ("Prescription", "Lab Test", "Patient Appointment", "Clinic Invoice")
		self.cancel_prescription()
		self.cancel_lab_tests()
		if self.appointment:
			appt = frappe.get_doc("Patient Appointment", self.appointment)
			if appt.status == "Completed":
				appt.flags.ignore_permissions = True
				appt.set_status("In Consultation")

	# ------------------------------------------------------------------ helpers

	def create_prescription(self):
		if not self.medications:
			return
		rx = frappe.get_doc(
			{
				"doctype": "Prescription",
				"patient": self.patient,
				"doctor": self.doctor,
				"encounter": self.name,
				"prescription_date": self.encounter_date,
				"notes": self.advice,
				"items": [
					{
						"medication": m.medication,
						"dosage": m.dosage,
						"frequency": m.frequency,
						"duration_days": m.duration_days,
						"qty": m.qty,
						"instructions": m.instructions,
					}
					for m in self.medications
				],
			}
		)
		rx.flags.ignore_permissions = True
		rx.insert()
		rx.submit()
		self.db_set("prescription", rx.name)

	def create_lab_tests(self):
		billable = []
		for row in self.lab_tests:
			lab = frappe.get_doc(
				{
					"doctype": "Lab Test",
					"patient": self.patient,
					"doctor": self.doctor,
					"encounter": self.name,
					"template": row.lab_test_template,
					"technician_remarks": row.comments,
				}
			)
			lab.flags.ignore_permissions = True
			lab.insert()
			row.db_set("lab_test", lab.name)
			billable.append(
				{
					"item_type": "Lab Test",
					"description": row.lab_test_template,
					"qty": 1,
					"rate": row.rate
					or frappe.db.get_value("Lab Test Template", row.lab_test_template, "rate"),
					"reference_doctype": "Lab Test",
					"reference_name": lab.name,
				}
			)
		if billable:
			invoice = add_items_to_invoice(
				self.patient, billable, appointment=self.appointment, doctor=self.doctor
			)
			frappe.msgprint(
				_("{0} lab test(s) ordered and added to invoice {1}.").format(
					len(billable), frappe.get_desk_link("Clinic Invoice", invoice)
				),
				alert=True,
				indicator="green",
			)

	def complete_appointment(self):
		if not self.appointment:
			return
		appt = frappe.get_doc("Patient Appointment", self.appointment)
		appt.flags.ignore_permissions = True
		if appt.status == "Checked In":
			appt.set_status("In Consultation")
		if appt.status == "In Consultation":
			appt.set_status("Completed")

	def cancel_prescription(self):
		if not self.prescription:
			return
		rx = frappe.get_doc("Prescription", self.prescription)
		if rx.dispense_status != "Pending":
			frappe.throw(
				_("Prescription {0} has already been dispensed. Cancel the pharmacy entry first.").format(
					rx.name
				)
			)
		if rx.docstatus == 1:
			rx.flags.ignore_permissions = True
			rx.cancel()

	def cancel_lab_tests(self):
		for row in self.lab_tests:
			if not row.lab_test:
				continue
			docstatus = frappe.db.get_value("Lab Test", row.lab_test, "docstatus")
			if docstatus == 1:
				frappe.throw(_("Lab Test {0} already has results. Cancel it first.").format(row.lab_test))
			if docstatus == 0:
				frappe.db.set_value("Lab Test", row.lab_test, "status", "Cancelled")


@frappe.whitelist()
def get_last_vitals(patient: str):
	return frappe.db.get_value("Vital Signs", {"patient": patient}, "name", order_by="recorded_on desc")
