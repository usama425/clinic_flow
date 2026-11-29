# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from clinic_flow.utils.erpnext_integration import is_erpnext_installed


class ClinicSettings(Document):
	def validate(self):
		if int(self.default_slot_duration or 0) <= 0:
			frappe.throw(_("Default Slot Duration must be greater than zero."))
		if self.sync_to_erpnext and not is_erpnext_installed():
			frappe.throw(_("ERPNext is not installed on this site, so the sync cannot be enabled."))
		if self.sync_to_erpnext:
			if not frappe.db.exists("Company", self.erpnext_company):
				frappe.throw(_("Company {0} does not exist in ERPNext.").format(self.erpnext_company))
			if not frappe.db.exists("Item", self.erpnext_income_item):
				frappe.throw(_("Item {0} does not exist in ERPNext.").format(self.erpnext_income_item))
