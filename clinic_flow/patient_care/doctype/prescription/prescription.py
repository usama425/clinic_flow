# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import math
import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

# doses per day for each frequency code; None means "as needed" (qty entered manually)
FREQUENCY_PER_DAY = {"OD": 1, "BD": 2, "TDS": 3, "QID": 4, "HS": 1, "SOS": None, "Weekly": 1 / 7}


def frequency_code(frequency: str | None) -> str:
	return (frequency or "").split(" ")[0]


def dose_units(dosage: str | None) -> float:
	"""'2 tablets' -> 2, '1/2 tab' -> 0.5, '5 ml' -> 1 (liquids are dispensed per bottle)."""
	if not dosage:
		return 1
	text = dosage.strip().lower()
	if "ml" in text:
		return 1
	if m := re.match(r"^(\d+)\s*/\s*(\d+)", text):
		return int(m.group(1)) / int(m.group(2))
	if m := re.match(r"^(\d+(?:\.\d+)?)", text):
		return float(m.group(1))
	return 1


def calculate_qty(frequency: str | None, duration_days: int, dosage: str | None = None) -> float:
	per_day = FREQUENCY_PER_DAY.get(frequency_code(frequency))
	if per_day is None or not duration_days:
		return 0
	return math.ceil(per_day * int(duration_days) * dose_units(dosage))


class Prescription(Document):
	def validate(self):
		seen = set()
		for row in self.items:
			if row.medication in seen:
				frappe.throw(_("{0} is prescribed twice.").format(frappe.bold(row.medication)))
			seen.add(row.medication)
			if not flt(row.qty):
				row.qty = calculate_qty(row.frequency, row.duration_days, row.dosage)
		self.check_allergies()

	def check_allergies(self):
		allergies = (frappe.db.get_value("Patient", self.patient, "allergies") or "").lower()
		if not allergies:
			return
		hits = []
		for row in self.items:
			names = (
				frappe.db.get_value("Medication", row.medication, ["medication_name", "generic_name"]) or ()
			)
			if any(n and n.lower() in allergies for n in names):
				hits.append(row.medication)
		if hits:
			frappe.msgprint(
				_("Patient allergies mention: {0}. Please double-check.").format(", ".join(hits)),
				title=_("Possible Allergy"),
				indicator="red",
			)

	def before_submit(self):
		self.dispense_status = "Pending"

	def update_dispense_status(self):
		dispensed = [flt(r.dispensed_qty) for r in self.items]
		required = [flt(r.qty) for r in self.items]
		if not any(dispensed):
			status = "Pending"
		elif all(d >= q for d, q in zip(dispensed, required, strict=False)):
			status = "Dispensed"
		else:
			status = "Partly Dispensed"
		self.db_set("dispense_status", status)


@frappe.whitelist()
def make_dispense_entry(source_name: str):
	"""Return an unsaved Pharmacy Stock Entry with the pending quantities of the prescription."""
	rx = frappe.get_doc("Prescription", source_name)
	if rx.docstatus != 1:
		frappe.throw(_("Submit the prescription before dispensing."))
	entry = frappe.new_doc("Pharmacy Stock Entry")
	entry.entry_type = "Dispense"
	entry.prescription = rx.name
	entry.patient = rx.patient
	for row in rx.items:
		pending = flt(row.qty) - flt(row.dispensed_qty)
		if pending <= 0:
			continue
		entry.append(
			"items",
			{
				"medication": row.medication,
				"qty": pending,
				"rate": frappe.db.get_value("Medication", row.medication, "rate"),
				"prescription_item": row.name,
			},
		)
	if not entry.items:
		frappe.throw(_("Everything on this prescription has already been dispensed."))
	return entry
