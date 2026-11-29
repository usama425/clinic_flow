"""Appointment slot engine.

A doctor's availability for a date is built from every enabled Doctor Schedule that is valid on
that date. Each schedule row (day + time window) is cut into slots of `slot_duration` minutes.
A slot is unavailable when the doctor is on leave, the slot is in the past, it overlaps an active
appointment, or the row's `max_patients` limit is reached.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass

import frappe
from frappe import _
from frappe.utils import add_to_date, get_datetime, getdate, now_datetime

INACTIVE_STATUSES = ("Cancelled", "No Show")


@dataclass
class Slot:
	start: datetime.timedelta
	end: datetime.timedelta
	duration: int
	schedule: str
	row: str
	max_patients: int = 0

	def as_dict(self, available: bool = True, reason: str | None = None) -> dict:
		return {
			"time": td_to_str(self.start),
			"end_time": td_to_str(self.end),
			"label": td_to_label(self.start),
			"duration": self.duration,
			"schedule": self.schedule,
			"available": available,
			"reason": reason,
		}


# ----------------------------------------------------------------------------- time helpers


def to_timedelta(value) -> datetime.timedelta:
	"""Normalise Time values coming from the DB (timedelta), forms (str) or Python (time)."""
	if value is None or value == "":
		raise ValueError("Empty time value")
	if isinstance(value, datetime.timedelta):
		return value
	if isinstance(value, datetime.time):
		return datetime.timedelta(hours=value.hour, minutes=value.minute, seconds=value.second)
	if isinstance(value, datetime.datetime):
		return to_timedelta(value.time())
	parts = [int(float(p)) for p in str(value).split(":")]
	while len(parts) < 3:
		parts.append(0)
	return datetime.timedelta(hours=parts[0], minutes=parts[1], seconds=parts[2])


def td_to_str(td: datetime.timedelta) -> str:
	total = int(td.total_seconds())
	return f"{total // 3600:02d}:{(total % 3600) // 60:02d}:{total % 60:02d}"


def td_to_label(td: datetime.timedelta) -> str:
	total = int(td.total_seconds())
	hour, minute = total // 3600, (total % 3600) // 60
	suffix = "AM" if hour < 12 else "PM"
	return f"{(hour % 12) or 12}:{minute:02d} {suffix}"


def overlaps(a_start, a_end, b_start, b_end) -> bool:
	return a_start < b_end and b_start < a_end


def combine(date, td: datetime.timedelta) -> datetime.datetime:
	return datetime.datetime.combine(getdate(date), datetime.time()) + td


# ----------------------------------------------------------------------------- lookups


def get_settings():
	return frappe.get_cached_doc("Clinic Settings")


def is_doctor_on_leave(doctor: str, date) -> bool:
	date = getdate(date)
	return bool(
		frappe.db.exists(
			"Doctor Leave",
			{"doctor": doctor, "from_date": ("<=", date), "to_date": (">=", date)},
		)
	)


def get_schedules_for_date(doctor: str, date) -> list[str]:
	date = getdate(date)
	return frappe.get_all(
		"Doctor Schedule",
		filters={"doctor": doctor, "enabled": 1, "valid_from": ("<=", date)},
		or_filters=[["valid_to", "is", "not set"], ["valid_to", ">=", date]],
		pluck="name",
		order_by="valid_from asc",
	)


def get_schedule_slots(doctor: str, date) -> list[Slot]:
	"""All theoretical slots for the doctor on the date, ignoring bookings."""
	date = getdate(date)
	day = date.strftime("%A")
	slots: dict[datetime.timedelta, Slot] = {}

	for name in get_schedules_for_date(doctor, date):
		schedule = frappe.get_cached_doc("Doctor Schedule", name)
		duration = int(schedule.slot_duration or get_settings().default_slot_duration or 15)
		step = datetime.timedelta(minutes=duration)
		for row in schedule.time_slots:
			if row.day != day:
				continue
			start, end = to_timedelta(row.from_time), to_timedelta(row.to_time)
			cursor = start
			while cursor + step <= end:
				# earlier schedules win if two schedules produce the same start time
				slots.setdefault(
					cursor,
					Slot(cursor, cursor + step, duration, name, row.name, int(row.max_patients or 0)),
				)
				cursor += step

	return [slots[k] for k in sorted(slots)]


def get_booked_appointments(doctor: str, date, exclude: str | None = None) -> list[dict]:
	filters = {
		"doctor": doctor,
		"appointment_date": getdate(date),
		"status": ("not in", INACTIVE_STATUSES),
	}
	if exclude:
		filters["name"] = ("!=", exclude)
	rows = frappe.get_all(
		"Patient Appointment",
		filters=filters,
		fields=["name", "patient", "appointment_time", "duration"],
	)
	for r in rows:
		r.start = to_timedelta(r.appointment_time)
		r.end = r.start + datetime.timedelta(minutes=int(r.duration or 0) or 1)
	return rows


# ----------------------------------------------------------------------------- public API


def get_available_slots(doctor: str, date, exclude_appointment: str | None = None) -> list[dict]:
	date = getdate(date)
	if is_doctor_on_leave(doctor, date):
		return []

	slots = get_schedule_slots(doctor, date)
	booked = get_booked_appointments(doctor, date, exclude=exclude_appointment)
	now = now_datetime()

	# count bookings per schedule row so max_patients can be enforced
	row_counts: dict[str, int] = {}
	for slot in slots:
		row_counts.setdefault(slot.row, 0)
	for b in booked:
		for slot in slots:
			if overlaps(slot.start, slot.end, b.start, b.end):
				row_counts[slot.row] = row_counts.get(slot.row, 0) + 1
				break

	result = []
	for slot in slots:
		if combine(date, slot.start) <= now:
			result.append(slot.as_dict(False, _("Past")))
		elif any(overlaps(slot.start, slot.end, b.start, b.end) for b in booked):
			result.append(slot.as_dict(False, _("Booked")))
		elif slot.max_patients and row_counts.get(slot.row, 0) >= slot.max_patients:
			result.append(slot.as_dict(False, _("Session full")))
		else:
			result.append(slot.as_dict(True))
	return result


def find_slot(doctor: str, date, time) -> Slot | None:
	start = to_timedelta(time)
	for slot in get_schedule_slots(doctor, date):
		if slot.start == start:
			return slot
	return None


def validate_booking(
	doctor: str,
	patient: str,
	date,
	time,
	duration: int,
	exclude: str | None = None,
	walk_in: bool = False,
) -> None:
	"""Raise a ValidationError if the booking is not possible."""
	date = getdate(date)
	start = to_timedelta(time)
	end = start + datetime.timedelta(minutes=int(duration or 1))

	if frappe.db.get_value("Doctor", doctor, "status") != "Active":
		frappe.throw(_("Doctor {0} is not active.").format(frappe.bold(doctor)))

	if is_doctor_on_leave(doctor, date):
		frappe.throw(_("The doctor is on leave on {0}.").format(frappe.format(date, "Date")))

	if not walk_in:
		slot = find_slot(doctor, date, start)
		if not slot:
			frappe.throw(
				_("{0} is not a valid slot in the doctor's schedule for {1}.").format(
					frappe.bold(td_to_label(start)), frappe.format(date, "Date")
				),
				title=_("Outside Schedule"),
			)

		for b in get_booked_appointments(doctor, date, exclude=exclude):
			if overlaps(start, end, b.start, b.end):
				frappe.throw(
					_("This slot clashes with appointment {0}.").format(
						frappe.get_desk_link("Patient Appointment", b.name)
					),
					title=_("Slot Already Booked"),
				)

	# the same patient cannot be in two places at once
	clash = frappe.get_all(
		"Patient Appointment",
		filters={
			"patient": patient,
			"appointment_date": date,
			"status": ("not in", INACTIVE_STATUSES),
			"name": ("!=", exclude or ""),
		},
		fields=["name", "appointment_time", "duration"],
	)
	for c in clash:
		c_start = to_timedelta(c.appointment_time)
		c_end = c_start + datetime.timedelta(minutes=int(c.duration or 1))
		if overlaps(start, end, c_start, c_end):
			frappe.throw(
				_("The patient already has appointment {0} at this time.").format(
					frappe.get_desk_link("Patient Appointment", c.name)
				),
				title=_("Patient Double Booked"),
			)


def get_consultation_fee(doctor: str, patient: str, date) -> tuple[float, bool]:
	"""Return (fee, is_follow_up). A visit within the doctor's follow-up window after a
	submitted encounter is charged the follow-up fee."""
	doc = frappe.get_cached_value(
		"Doctor", doctor, ["consultation_fee", "follow_up_fee", "follow_up_validity_days"], as_dict=True
	)
	default_fee = doc.consultation_fee or get_settings().default_consultation_fee or 0
	validity = int(doc.follow_up_validity_days or 0)
	if not validity:
		return float(default_fee), False

	last_visit = frappe.db.get_value(
		"Patient Encounter",
		{"patient": patient, "doctor": doctor, "docstatus": 1, "encounter_date": ("<=", getdate(date))},
		"encounter_date",
		order_by="encounter_date desc",
	)
	if last_visit and (getdate(date) - getdate(last_visit)).days <= validity:
		return float(doc.follow_up_fee or 0), True
	return float(default_fee), False


def get_appointment_datetime(appointment) -> datetime.datetime:
	return get_datetime(
		f"{appointment.appointment_date} {td_to_str(to_timedelta(appointment.appointment_time))}"
	)


def max_booking_date():
	days = int(get_settings().max_advance_booking_days or 0)
	return getdate(add_to_date(now_datetime(), days=days)) if days else None
