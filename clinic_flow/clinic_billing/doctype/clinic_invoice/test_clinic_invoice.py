# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from clinic_flow.tests.factories import make_patient


def make_invoice(discount=0, submit=True):
	inv = frappe.get_doc(
		{
			"doctype": "Clinic Invoice",
			"patient": make_patient(),
			"discount_percentage": discount,
			"items": [
				{"item_type": "Consultation", "description": "Consultation", "qty": 1, "rate": 1000},
				{"item_type": "Lab Test", "description": "CBC", "qty": 2, "rate": 750},
			],
		}
	).insert()
	if submit:
		inv.submit()
	return inv


class TestClinicInvoice(FrappeTestCase):
	def test_totals_with_discount(self):
		inv = make_invoice(discount=10, submit=False)
		self.assertEqual(inv.total, 2500)
		self.assertEqual(inv.discount_amount, 250)
		self.assertEqual(inv.grand_total, 2250)
		self.assertEqual(inv.outstanding_amount, 2250)

	def test_payment_updates_status(self):
		inv = make_invoice()
		self.assertEqual(inv.status, "Unpaid")

		inv.record_payment(1000)
		inv.reload()
		self.assertEqual(inv.status, "Partly Paid")
		self.assertEqual(inv.outstanding_amount, 1500)

		inv.record_payment(1500, "Card", "TXN-1")
		inv.reload()
		self.assertEqual(inv.status, "Paid")
		self.assertEqual(inv.outstanding_amount, 0)

	def test_overpayment_is_blocked(self):
		inv = make_invoice()
		with self.assertRaises(frappe.ValidationError):
			inv.record_payment(5000)

	def test_cancelling_payment_restores_outstanding(self):
		inv = make_invoice()
		payment = frappe.get_doc("Clinic Payment", inv.record_payment(2500))
		payment.cancel()
		inv.reload()
		self.assertEqual(inv.status, "Unpaid")
		self.assertEqual(inv.outstanding_amount, 2500)
