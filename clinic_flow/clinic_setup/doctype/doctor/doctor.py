# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class Doctor(Document):
	def validate(self):
		self.doctor_name = " ".join(filter(None, [self.first_name, self.last_name])).strip()
		for field in ("consultation_fee", "follow_up_fee"):
			if (self.get(field) or 0) < 0:
				frappe.throw(_("{0} cannot be negative.").format(self.meta.get_label(field)))
		self.validate_user()

	def validate_user(self):
		if not self.user:
			return
		other = frappe.db.get_value("Doctor", {"user": self.user, "name": ("!=", self.name)})
		if other:
			frappe.throw(_("User {0} is already linked to Doctor {1}.").format(self.user, other))

	def on_update(self):
		if self.user and "Doctor" not in frappe.get_roles(self.user):
			frappe.get_doc("User", self.user).add_roles("Doctor")
