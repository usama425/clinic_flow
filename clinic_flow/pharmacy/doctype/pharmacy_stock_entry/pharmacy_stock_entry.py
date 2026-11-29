# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from clinic_flow.utils.billing import add_items_to_invoice


class PharmacyStockEntry(Document):
	def validate(self):
		self.validate_items()
		if self.entry_type == "Dispense":
			self.validate_dispense()
		self.total_amount = sum(flt(r.amount) for r in self.items)

	def validate_items(self):
		for row in self.items:
			if self.entry_type == "Adjustment":
				if not flt(row.qty):
					frappe.throw(_("Row {0}: Qty cannot be zero.").format(row.idx))
			elif flt(row.qty) <= 0:
				frappe.throw(_("Row {0}: Qty must be greater than zero.").format(row.idx))
			if not row.rate:
				row.rate = frappe.db.get_value("Medication", row.medication, "rate")
			row.amount = flt(abs(flt(row.qty)) * flt(row.rate), 2)

	def validate_dispense(self):
		if not self.prescription:
			return
		rx = frappe.get_doc("Prescription", self.prescription)
		if rx.docstatus != 1:
			frappe.throw(_("Prescription {0} is not submitted.").format(rx.name))
		self.patient = rx.patient
		rx_rows = {r.name: r for r in rx.items}
		for row in self.items:
			rx_row = rx_rows.get(row.prescription_item)
			if not rx_row:
				continue
			pending = flt(rx_row.qty) - flt(rx_row.dispensed_qty)
			if flt(row.qty) > pending:
				frappe.throw(
					_("Row {0}: only {1} of {2} is left to dispense.").format(
						row.idx, pending, row.medication
					)
				)

	def stock_delta(self, row) -> float:
		return -flt(row.qty) if self.entry_type == "Dispense" else flt(row.qty)

	def on_submit(self):
		self.update_stock(direction=1)
		if self.entry_type == "Dispense":
			self.update_prescription(direction=1)
			self.bill_medications()

	def on_cancel(self):
		self.update_stock(direction=-1)
		if self.entry_type == "Dispense":
			self.update_prescription(direction=-1)

	def update_stock(self, direction: int):
		"""Apply stock movement with a row lock so two pharmacists cannot oversell the same item."""
		for row in self.items:
			delta = self.stock_delta(row) * direction
			current = flt(
				frappe.db.sql(
					"select stock_qty from `tabMedication` where name=%s for update", row.medication
				)[0][0]
			)
			if current + delta < 0:
				frappe.throw(
					_("Not enough stock of {0}: {1} available, {2} needed.").format(
						frappe.bold(row.medication), current, abs(delta)
					),
					title=_("Insufficient Stock"),
				)
			frappe.db.sql(
				"update `tabMedication` set stock_qty = stock_qty + %s where name=%s", (delta, row.medication)
			)

	def update_prescription(self, direction: int):
		if not self.prescription:
			return
		for row in self.items:
			if row.prescription_item:
				frappe.db.sql(
					"""update `tabPrescription Item` set dispensed_qty = greatest(0, dispensed_qty + %s)
					where name=%s""",
					(flt(row.qty) * direction, row.prescription_item),
				)
		frappe.get_doc("Prescription", self.prescription).update_dispense_status()

	def bill_medications(self):
		if not self.patient:
			return
		invoice = add_items_to_invoice(
			self.patient,
			[
				{
					"item_type": "Medication",
					"description": row.medication,
					"qty": row.qty,
					"rate": row.rate,
					"reference_doctype": "Pharmacy Stock Entry",
					"reference_name": self.name,
				}
				for row in self.items
			],
		)
		frappe.msgprint(
			_("Medications added to invoice {0}.").format(frappe.get_desk_link("Clinic Invoice", invoice)),
			alert=True,
			indicator="green",
		)
