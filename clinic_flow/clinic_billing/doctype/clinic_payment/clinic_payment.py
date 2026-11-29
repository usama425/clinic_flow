# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class ClinicPayment(Document):
	def validate(self):
		if flt(self.amount) <= 0:
			frappe.throw(_("Amount must be greater than zero."))
		invoice = frappe.db.get_value(
			"Clinic Invoice", self.clinic_invoice, ["docstatus", "outstanding_amount"], as_dict=True
		)
		if invoice.docstatus != 1:
			frappe.throw(_("Payments can only be recorded against a submitted invoice."))
		if self.docstatus == 0 and flt(self.amount) > flt(invoice.outstanding_amount) + 0.001:
			frappe.throw(
				_("Amount {0} is more than the outstanding {1}.").format(
					frappe.format(self.amount, "Currency"),
					frappe.format(invoice.outstanding_amount, "Currency"),
				)
			)
		if self.mode_of_payment != "Cash" and not self.reference_no:
			frappe.throw(_("Reference No is required for {0} payments.").format(self.mode_of_payment))

	def on_submit(self):
		self.update_invoice()

	def on_cancel(self):
		self.update_invoice()

	def update_invoice(self):
		invoice = frappe.get_doc("Clinic Invoice", self.clinic_invoice)
		invoice.set_payment_status()
