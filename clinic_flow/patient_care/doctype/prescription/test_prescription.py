# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

from frappe.tests.utils import FrappeTestCase

from clinic_flow.patient_care.doctype.prescription.prescription import calculate_qty, dose_units


class TestPrescription(FrappeTestCase):
	def test_dose_units(self):
		self.assertEqual(dose_units("2 tablets"), 2)
		self.assertEqual(dose_units("1/2 tab"), 0.5)
		self.assertEqual(dose_units("5 ml"), 1)
		self.assertEqual(dose_units(None), 1)

	def test_quantity_from_frequency(self):
		self.assertEqual(calculate_qty("BD (Twice daily)", 5), 10)
		self.assertEqual(calculate_qty("TDS (Three times daily)", 7, "2 tablets"), 42)
		self.assertEqual(calculate_qty("OD (Once daily)", 3, "1/2 tab"), 2)  # 1.5 rounded up
		self.assertEqual(calculate_qty("Weekly", 28), 4)

	def test_as_needed_requires_manual_qty(self):
		self.assertEqual(calculate_qty("SOS (When needed)", 5), 0)
