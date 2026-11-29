# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class DoctorLeave(Document):
	def validate(self):
		if getdate(self.to_date) < getdate(self.from_date):
			frappe.throw(_("To Date cannot be before From Date."))
		self.validate_overlap()
		self.warn_existing_appointments()

	def validate_overlap(self):
		clash = frappe.db.get_value(
			"Doctor Leave",
			{
				"doctor": self.doctor,
				"name": ("!=", self.name or ""),
				"from_date": ("<=", self.to_date),
				"to_date": (">=", self.from_date),
			},
		)
		if clash:
			frappe.throw(
				_("This leave overlaps with {0}.").format(frappe.get_desk_link("Doctor Leave", clash))
			)

	def warn_existing_appointments(self):
		count = frappe.db.count(
			"Patient Appointment",
			{
				"doctor": self.doctor,
				"appointment_date": ("between", [self.from_date, self.to_date]),
				"status": ("in", ["Scheduled", "Checked In"]),
			},
		)
		if count:
			frappe.msgprint(
				_("{0} booked appointments fall in this leave period. Reschedule or cancel them.").format(
					count
				),
				title=_("Appointments Affected"),
				indicator="orange",
			)
