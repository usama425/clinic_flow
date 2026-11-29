# Copyright (c) 2026, Usama Abdullah and contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from clinic_flow.patient_care.doctype.lab_test.lab_test import evaluate_flag
from clinic_flow.tests.factories import make_lab_template, make_patient


class TestLabTest(FrappeTestCase):
	def test_evaluate_flag(self):
		self.assertEqual(evaluate_flag("12", 13, 17), "Low")
		self.assertEqual(evaluate_flag("18.2", 13, 17), "High")
		self.assertEqual(evaluate_flag("14", 13, 17), "Normal")
		self.assertEqual(evaluate_flag("Negative", reference_text="Negative"), "Normal")
		self.assertEqual(evaluate_flag("Positive", reference_text="Negative"), "Abnormal")
		self.assertEqual(evaluate_flag(""), "")

	def test_parameters_load_from_template(self):
		lab = frappe.get_doc(
			{"doctype": "Lab Test", "patient": make_patient(), "template": make_lab_template()}
		).insert()
		self.assertEqual([r.parameter_name for r in lab.results], ["Hemoglobin", "WBC"])
		self.assertEqual(lab.results[0].normal_range, "13 – 17")

	def test_submit_requires_all_results(self):
		lab = frappe.get_doc(
			{"doctype": "Lab Test", "patient": make_patient(), "template": make_lab_template()}
		).insert()
		lab.results[0].result_value = "11"
		lab.save()
		self.assertRaises(frappe.ValidationError, lab.submit)

		# A failed submit leaves docstatus/modified changed in memory; reload like the form does.
		lab.reload()
		lab.results[1].result_value = "7"
		lab.save()
		lab.submit()
		self.assertEqual(lab.status, "Completed")
		self.assertTrue(lab.has_abnormal_result)
