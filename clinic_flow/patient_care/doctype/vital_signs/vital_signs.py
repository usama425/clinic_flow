# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

# (field, label, low, high) - adult reference ranges used to flag readings
REFERENCE_RANGES = [
	("temperature", "Temperature", 97.0, 99.5),
	("pulse", "Pulse", 60, 100),
	("respiratory_rate", "Respiratory rate", 12, 20),
	("spo2", "SpO2", 95, 100),
	("bp_systolic", "Systolic BP", 90, 139),
	("bp_diastolic", "Diastolic BP", 60, 89),
]


def calculate_bmi(height_cm, weight_kg) -> float:
	if not (height_cm and weight_kg):
		return 0.0
	metres = flt(height_cm) / 100
	return round(flt(weight_kg) / (metres * metres), 1)


def bmi_category(bmi: float) -> str:
	if not bmi:
		return ""
	if bmi < 18.5:
		return "Underweight"
	if bmi < 25:
		return "Normal"
	if bmi < 30:
		return "Overweight"
	return "Obese"


def abnormal_readings(doc) -> list[str]:
	flags = []
	for field, label, low, high in REFERENCE_RANGES:
		value = doc.get(field)
		if not value:
			continue
		if flt(value) < low:
			flags.append(f"{label} low ({value})")
		elif flt(value) > high:
			flags.append(f"{label} high ({value})")
	return flags


class VitalSigns(Document):
	def validate(self):
		if self.bp_systolic and self.bp_diastolic:
			if self.bp_diastolic >= self.bp_systolic:
				frappe.throw(_("Diastolic pressure must be lower than systolic pressure."))
			self.blood_pressure = f"{self.bp_systolic}/{self.bp_diastolic}"
		else:
			self.blood_pressure = None
		self.bmi = calculate_bmi(self.height_cm, self.weight_kg)
		self.bmi_category = bmi_category(self.bmi)
		self.abnormal_flags = "\n".join(abnormal_readings(self)) or None
