# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class LabTestTemplate(Document):
	def validate(self):
		if (self.rate or 0) < 0:
			frappe.throw(_("Rate cannot be negative."))
		seen = set()
		for row in self.parameters:
			key = row.parameter_name.strip().lower()
			if key in seen:
				frappe.throw(_("Parameter {0} is listed twice.").format(frappe.bold(row.parameter_name)))
			seen.add(key)
			if row.min_value and row.max_value and row.min_value > row.max_value:
				frappe.throw(_("Row {0}: Normal Min is greater than Normal Max.").format(row.idx))
