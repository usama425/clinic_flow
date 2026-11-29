# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from clinic_flow.patient_care.doctype.vital_signs.vital_signs import bmi_category, calculate_bmi
from clinic_flow.tests.factories import make_patient


class TestVitalSigns(FrappeTestCase):
	def test_bmi(self):
		self.assertEqual(calculate_bmi(175, 70), 22.9)
		self.assertEqual(calculate_bmi(0, 70), 0.0)

	def test_bmi_category(self):
		self.assertEqual(bmi_category(17), "Underweight")
		self.assertEqual(bmi_category(22.9), "Normal")
		self.assertEqual(bmi_category(27), "Overweight")
		self.assertEqual(bmi_category(31), "Obese")

	def test_abnormal_readings_are_flagged(self):
		doc = frappe.get_doc(
			{
				"doctype": "Vital Signs",
				"patient": make_patient(),
				"bp_systolic": 160,
				"bp_diastolic": 95,
				"pulse": 72,
				"height_cm": 170,
				"weight_kg": 95,
			}
		).insert()
		self.assertEqual(doc.blood_pressure, "160/95")
		self.assertIn("Systolic BP high", doc.abnormal_flags)
		self.assertNotIn("Pulse", doc.abnormal_flags)
		self.assertEqual(doc.bmi_category, "Obese")

	def test_diastolic_above_systolic_is_rejected(self):
		doc = frappe.get_doc(
			{"doctype": "Vital Signs", "patient": make_patient(), "bp_systolic": 80, "bp_diastolic": 120}
		)
		self.assertRaises(frappe.ValidationError, doc.insert)
