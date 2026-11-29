# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from clinic_flow.utils.erpnext_integration import cancel_sales_invoice, create_sales_invoice


class ClinicInvoice(Document):
	def validate(self):
		self.calculate_totals()
		if self.docstatus == 0:
			self.status = "Draft"

	def calculate_totals(self):
		precision = self.precision("grand_total") or 2
		total = 0.0
		for row in self.items:
			if flt(row.qty) <= 0:
				frappe.throw(_("Row {0}: Qty must be greater than zero.").format(row.idx))
			if flt(row.rate) < 0:
				frappe.throw(_("Row {0}: Rate cannot be negative.").format(row.idx))
			row.amount = flt(flt(row.qty) * flt(row.rate), precision)
			total += row.amount

		pct = flt(self.discount_percentage)
		if not 0 <= pct <= 100:
			frappe.throw(_("Discount % must be between 0 and 100."))

		self.total = flt(total, precision)
		self.discount_amount = flt(self.total * pct / 100, precision)
		self.grand_total = flt(self.total - self.discount_amount, precision)
		self.paid_amount = flt(self.paid_amount)
		self.outstanding_amount = flt(self.grand_total - self.paid_amount, precision)

	def on_submit(self):
		self.set_payment_status()
		if si := create_sales_invoice(self):
			self.db_set("sales_invoice", si)

	def on_cancel(self):
		self.db_set("status", "Cancelled")
		cancel_sales_invoice(self.sales_invoice)
		if (
			self.appointment
			and frappe.db.get_value("Patient Appointment", self.appointment, "clinic_invoice") == self.name
		):
			frappe.db.set_value("Patient Appointment", self.appointment, "clinic_invoice", None)

	def on_trash(self):
		if self.appointment:
			frappe.db.set_value(
				"Patient Appointment",
				{"clinic_invoice": self.name},
				"clinic_invoice",
				None,
				update_modified=False,
			)

	def set_payment_status(self):
		"""Recompute paid / outstanding from submitted Clinic Payments and update the status."""
		paid = flt(
			frappe.db.sql(
				"select coalesce(sum(amount), 0) from `tabClinic Payment` where clinic_invoice=%s and docstatus=1",
				self.name,
			)[0][0]
		)
		outstanding = flt(self.grand_total) - paid
		if self.docstatus == 2:
			status = "Cancelled"
		elif outstanding <= 0:
			status = "Paid"
		elif paid > 0:
			status = "Partly Paid"
		else:
			status = "Unpaid"
		self.db_set({"paid_amount": paid, "outstanding_amount": outstanding, "status": status})

	@frappe.whitelist()
	def record_payment(self, amount: float, mode_of_payment: str = "Cash", reference_no: str | None = None):
		if self.docstatus != 1:
			frappe.throw(_("Submit the invoice before recording a payment."))
		payment = frappe.get_doc(
			{
				"doctype": "Clinic Payment",
				"clinic_invoice": self.name,
				"amount": flt(amount),
				"mode_of_payment": mode_of_payment,
				"reference_no": reference_no,
			}
		)
		payment.insert()
		payment.submit()
		return payment.name
