# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from clinic_flow.tests.factories import make_medication, make_patient


def stock_entry(entry_type, qty, medication, patient=None):
	doc = frappe.get_doc(
		{
			"doctype": "Pharmacy Stock Entry",
			"entry_type": entry_type,
			"patient": patient,
			"items": [{"medication": medication, "qty": qty}],
		}
	).insert()
	doc.submit()
	return doc


class TestPharmacyStockEntry(FrappeTestCase):
	def setUp(self):
		self.med = make_medication()
		frappe.db.set_value("Medication", self.med, "stock_qty", 0)

	def stock(self):
		return frappe.db.get_value("Medication", self.med, "stock_qty")

	def test_receipt_and_dispense_move_stock(self):
		stock_entry("Receipt", 100, self.med)
		self.assertEqual(self.stock(), 100)
		stock_entry("Dispense", 30, self.med, patient=make_patient())
		self.assertEqual(self.stock(), 70)

	def test_cannot_dispense_more_than_stock(self):
		stock_entry("Receipt", 5, self.med)
		with self.assertRaises(frappe.ValidationError):
			stock_entry("Dispense", 10, self.med, patient=make_patient())
		self.assertEqual(self.stock(), 5)

	def test_cancel_reverses_stock(self):
		entry = stock_entry("Receipt", 40, self.med)
		entry.cancel()
		self.assertEqual(self.stock(), 0)

	def test_dispense_bills_patient(self):
		stock_entry("Receipt", 20, self.med)
		patient = make_patient()
		stock_entry("Dispense", 10, self.med, patient=patient)
		invoice = frappe.get_last_doc("Clinic Invoice", {"patient": patient, "docstatus": 0})
		self.assertTrue(any(i.item_type == "Medication" and i.qty == 10 for i in invoice.items))
