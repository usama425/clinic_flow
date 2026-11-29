# Copyright (c) 2026, Usama Abdullah and contributors
# For license information, please see license.txt

from itertools import pairwise

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from clinic_flow.utils.scheduling import overlaps, td_to_label, to_timedelta


class DoctorSchedule(Document):
	def validate(self):
		if int(self.slot_duration or 0) <= 0:
			frappe.throw(_("Slot Duration must be greater than zero."))
		if self.valid_to and getdate(self.valid_to) < getdate(self.valid_from):
			frappe.throw(_("Valid To cannot be before Valid From."))
		self.validate_rows()
		if self.enabled:
			self.validate_overlap_with_other_schedules()

	def validate_rows(self):
		for row in self.time_slots:
			start, end = to_timedelta(row.from_time), to_timedelta(row.to_time)
			if end <= start:
				frappe.throw(_("Row {0}: To Time must be after From Time.").format(row.idx))
			if (end - start).total_seconds() < int(self.slot_duration) * 60:
				frappe.throw(_("Row {0}: the window is shorter than one slot.").format(row.idx))

		rows = sorted(self.time_slots, key=lambda r: (r.day, to_timedelta(r.from_time)))
		for a, b in pairwise(rows):
			if a.day == b.day and overlaps(
				to_timedelta(a.from_time),
				to_timedelta(a.to_time),
				to_timedelta(b.from_time),
				to_timedelta(b.to_time),
			):
				frappe.throw(_("Rows {0} and {1} overlap on {2}.").format(a.idx, b.idx, a.day))

	def validate_overlap_with_other_schedules(self):
		"""Two enabled schedules for the same doctor must not cover the same day and time in overlapping date ranges."""
		far_future = getdate("2999-12-31")
		my_from, my_to = getdate(self.valid_from), getdate(self.valid_to) if self.valid_to else far_future

		others = frappe.get_all(
			"Doctor Schedule",
			filters={"doctor": self.doctor, "enabled": 1, "name": ("!=", self.name or "")},
			fields=["name", "valid_from", "valid_to"],
		)
		for other in others:
			o_from, o_to = (
				getdate(other.valid_from),
				getdate(other.valid_to) if other.valid_to else far_future,
			)
			if not (my_from <= o_to and o_from <= my_to):
				continue
			other_rows = frappe.get_all(
				"Doctor Schedule Slot", filters={"parent": other.name}, fields=["day", "from_time", "to_time"]
			)
			for mine in self.time_slots:
				for theirs in other_rows:
					if mine.day == theirs.day and overlaps(
						to_timedelta(mine.from_time),
						to_timedelta(mine.to_time),
						to_timedelta(theirs.from_time),
						to_timedelta(theirs.to_time),
					):
						frappe.throw(
							_("{0} {1}–{2} overlaps with schedule {3}.").format(
								mine.day,
								td_to_label(to_timedelta(mine.from_time)),
								td_to_label(to_timedelta(mine.to_time)),
								frappe.get_desk_link("Doctor Schedule", other.name),
							)
						)
