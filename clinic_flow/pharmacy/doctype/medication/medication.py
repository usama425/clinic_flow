# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class Medication(Document):
	def validate(self):
		if flt(self.rate) < 0:
			frappe.throw(_("Selling Rate cannot be negative."))
		if flt(self.reorder_level) < 0:
			frappe.throw(_("Reorder Level cannot be negative."))
