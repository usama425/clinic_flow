# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

from clinic_flow.notifications import notify_lab_report_ready


def evaluate_flag(result_value, min_value=None, max_value=None, reference_text=None) -> str:
	"""Classify one result against its reference range."""
	if result_value in (None, ""):
		return ""
	try:
		value = float(str(result_value).strip())
	except ValueError:
		if reference_text:
			return (
				"Normal"
				if str(result_value).strip().lower() == reference_text.strip().lower()
				else "Abnormal"
			)
		return ""
	if min_value not in (None, 0) and value < flt(min_value):
		return "Low"
	if max_value not in (None, 0) and value > flt(max_value):
		return "High"
	return "Normal"


def format_range(row) -> str:
	if row.reference_text:
		return row.reference_text
	if row.min_value or row.max_value:
		return f"{flt(row.min_value):g} – {flt(row.max_value):g}"
	return ""


class LabTest(Document):
	def validate(self):
		if not self.results or (not self.is_new() and self.has_value_changed("template")):
			self.load_parameters()
		self.evaluate_results()

	def load_parameters(self):
		template = frappe.get_cached_doc("Lab Test Template", self.template)
		self.set("results", [])
		for p in template.parameters:
			self.append(
				"results",
				{
					"parameter_name": p.parameter_name,
					"uom": p.uom,
					"normal_range": format_range(p),
					"min_value": p.min_value,
					"max_value": p.max_value,
				},
			)

	def evaluate_results(self):
		ref_text = {
			p.parameter_name: p.reference_text
			for p in frappe.get_cached_doc("Lab Test Template", self.template).parameters
		}
		for row in self.results:
			row.flag = evaluate_flag(
				row.result_value, row.min_value, row.max_value, ref_text.get(row.parameter_name)
			)
		self.has_abnormal_result = int(any(r.flag in ("Low", "High", "Abnormal") for r in self.results))

	def before_submit(self):
		if self.status == "Cancelled":
			frappe.throw(_("A cancelled lab order cannot be submitted."))
		missing = [r.parameter_name for r in self.results if r.result_value in (None, "")]
		if missing:
			frappe.throw(_("Enter results for: {0}").format(", ".join(missing)), title=_("Results Missing"))
		self.status = "Completed"
		self.result_date = now_datetime()
		if not self.sample_collected_on:
			self.sample_collected_on = self.result_date

	def on_submit(self):
		try:
			notify_lab_report_ready(self)
		except Exception:
			frappe.log_error(title=f"ClinicFlow: lab notification failed for {self.name}")

	def on_cancel(self):
		self.db_set("status", "Cancelled")

	@frappe.whitelist()
	def collect_sample(self):
		if self.status != "Ordered":
			frappe.throw(_("Sample can only be collected for an Ordered test."))
		self.status = "Sample Collected"
		self.sample_collected_on = now_datetime()
		self.save()
