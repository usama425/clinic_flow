# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from dateutil.relativedelta import relativedelta
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today, validate_email_address


class Patient(Document):
	def validate(self):
		self.patient_name = " ".join(filter(None, [self.first_name, self.last_name])).strip()
		self.validate_dob()
		self.age = calculate_age(self.date_of_birth) if self.date_of_birth else self.age
		if self.email:
			validate_email_address(self.email, throw=True)
		self.warn_duplicate_mobile()

	def validate_dob(self):
		if self.date_of_birth and getdate(self.date_of_birth) > getdate(today()):
			frappe.throw(_("Date of Birth cannot be in the future."))

	def warn_duplicate_mobile(self):
		if not self.mobile_no:
			return
		others = frappe.get_all(
			"Patient",
			filters={"mobile_no": self.mobile_no, "name": ("!=", self.name or "")},
			pluck="patient_name",
			limit=3,
		)
		if others:
			frappe.msgprint(
				_("This mobile number is also used by: {0}").format(", ".join(others)),
				indicator="orange",
				alert=True,
			)

	def on_trash(self):
		if frappe.db.exists("Patient Encounter", {"patient": self.name, "docstatus": 1}):
			frappe.throw(
				_("Patient has submitted consultations and cannot be deleted. Set status to Inactive.")
			)

	@frappe.whitelist()
	def invite_to_portal(self):
		"""Create a website user with the Patient role so they can book online and see reports."""
		if self.user:
			frappe.throw(_("This patient already has a portal login: {0}").format(self.user))
		if not self.email:
			frappe.throw(_("Add an email address before inviting the patient to the portal."))

		can_email = bool(frappe.db.exists("Email Account", {"default_outgoing": 1, "enable_outgoing": 1}))
		if frappe.db.exists("User", self.email):
			user = frappe.get_doc("User", self.email)
		else:
			user = frappe.get_doc(
				{
					"doctype": "User",
					"email": self.email,
					"first_name": self.first_name,
					"last_name": self.last_name,
					"mobile_no": self.mobile_no,
					"user_type": "Website User",
					# Without an outgoing email account the welcome mail would fail the whole invite.
					"send_welcome_email": int(can_email),
				}
			)
			user.flags.ignore_permissions = True
			user.insert()
		user.add_roles("Patient")
		self.db_set("user", user.name)
		if not can_email:
			frappe.msgprint(
				_(
					"Portal user {0} created, but no outgoing email account is set up, so no welcome email "
					"was sent. Set a password from the User record or configure email and send a reset link."
				).format(frappe.bold(user.name)),
				indicator="orange",
			)
		return user.name


def calculate_age(dob) -> str:
	"""Human readable age, e.g. '34 Years 2 Months' or '5 Months 12 Days'."""
	diff = relativedelta(getdate(today()), getdate(dob))
	if diff.years > 0:
		return _("{0} Years {1} Months").format(diff.years, diff.months)
	if diff.months > 0:
		return _("{0} Months {1} Days").format(diff.months, diff.days)
	return _("{0} Days").format(diff.days)
