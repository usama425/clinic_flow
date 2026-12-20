<div align="center">

<img src="clinic_flow/public/images/clinicflow-logo.svg" width="72" alt="ClinicFlow logo">

# ClinicFlow

**Clinic and patient management for the Frappe Framework**

Appointments · Consultations · Prescriptions · Lab · Pharmacy · Billing · Patient Portal

![Frappe](https://img.shields.io/badge/Frappe-v14%20%7C%20v15%20%7C%20v16-0089FF?logo=frappe&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![ERPNext](https://img.shields.io/badge/ERPNext-optional-2F9E44)
![License](https://img.shields.io/badge/License-MIT-yellow)

</div>

---

ClinicFlow runs a small or medium clinic from end to end. A patient books a slot online or at reception, gets checked in, sees the doctor, collects medicine from the pharmacy, gets lab results, and pays. Every step is a Frappe document linked to the one before it.

It runs on plain **Frappe**. **ERPNext** is optional: turn on the integration and every clinic invoice also posts a Sales Invoice to your general ledger.

## Table of contents

- [Features](#features)
- [How a visit flows](#how-a-visit-flows)
- [Modules and DocTypes](#modules-and-doctypes)
- [Installation](#installation)
- [Getting started](#getting-started)
- [Roles and permissions](#roles-and-permissions)
- [Patient portal](#patient-portal)
- [Reports and dashboard](#reports-and-dashboard)
- [Automation](#automation)
- [API](#api)
- [Running tests](#running-tests)
- [Project structure](#project-structure)
- [Technical highlights](#technical-highlights)
- [Roadmap](#roadmap)
- [License](#license)

## Features

### Appointments and scheduling
- **Slot engine.** Turns each doctor's weekly schedule into bookable slots, such as 15-minute slots from 09:00 to 13:00 every weekday.
- **Clash detection.** Blocks double-booking a doctor, double-booking a patient, booking outside the schedule, and booking during a doctor's leave.
- **Session caps.** An optional `max_patients` limit on each schedule window.
- **Visual slot picker** in the appointment form, and a **calendar view** colour-coded by status.
- **Appointment status flow** with enforced transitions: `Scheduled → Checked In → In Consultation → Completed`, plus `Cancelled` and `No Show`.
- **Follow-up pricing.** A visit within the doctor's follow-up window after a consultation is charged the follow-up fee automatically.
- **Walk-in** appointments for patients who arrive without booking.

### Clinical
- **Patient Encounter** (consultation) with complaint, history, examination, ICD-10 diagnoses, medications, lab orders and a follow-up date.
- Submitting a consultation automatically:
  - creates and submits a **Prescription**
  - creates one **Lab Test** per order and bills it
  - marks the appointment **Completed**
- **Allergy warnings** on the patient, encounter and prescription, plus a check of each prescribed drug against the patient's allergy list.
- **Vital Signs** with automatic BMI, BMI category, and flags for readings outside adult reference ranges.
- **Patient History** dialog showing past vitals, consultations, diagnoses and lab tests in one view.

### Lab
- **Lab Test Templates** with parameters, units and normal ranges (numeric or text).
- Results are flagged **Low / High / Abnormal** automatically. The patient is emailed when the report is ready, and the referring doctor gets an in-app alert when a result is abnormal.
- Status flow `Ordered → Sample Collected → Completed`, plus a printable **Lab Report**.

### Pharmacy
- **Medication** master with live stock quantity and reorder level.
- **Pharmacy Stock Entry** for Receipt, Dispense and Adjustment. Stock updates take a row lock (`SELECT … FOR UPDATE`), so two counters can never oversell the same item.
- The **Dispense** button on a prescription pre-fills the pending quantities, tracks partial dispensing, and bills the patient.
- Prescribed quantity is calculated from dosage × frequency × days. For example, `2 tablets`, `TDS`, 7 days gives 42.

### Billing
- **Clinic Invoice** with consultation, lab, medication and procedure lines, a percentage discount, and paid/outstanding tracking.
- Consultation, lab and pharmacy charges for the same visit **collect on one draft invoice**.
- **Clinic Payment** supports Cash, Card, Bank Transfer and Online. Status moves through `Unpaid → Partly Paid → Paid`, and overpayment is blocked.
- **Optional ERPNext sync:** a Sales Invoice is created on submit and cancelled on cancel.

### Desk experience
- **Clinic Queue** page: a live Kanban board of today's patients that updates over websockets as reception and doctors act.
- **ClinicFlow workspace** with 6 number cards, 4 charts, shortcuts and links.
- Branded **Jinja print formats** for Prescription, Lab Report and Invoice.

## How a visit flows

```mermaid
flowchart LR
    A[Patient books<br/>portal or desk] --> B[Patient Appointment<br/>Scheduled]
    B -->|Check In| C[Checked In<br/>draft invoice created]
    C -->|Record Vitals| V[Vital Signs]
    C -->|Start Consultation| D[Patient Encounter]
    D -->|Submit| E[Prescription]
    D -->|Submit| F[Lab Test x N]
    D -->|Submit| G[Appointment Completed]
    E -->|Dispense| H[Pharmacy Stock Entry]
    F -->|Results + Submit| I[Lab Report emailed]
    H --> J[Clinic Invoice]
    F --> J
    C --> J
    J -->|Record Payment| K[Clinic Payment]
    J -. optional .-> L[ERPNext Sales Invoice]
```

## Modules and DocTypes

The app has **24 DocTypes in 4 modules**, plus 3 reports, 3 print formats, 1 Desk page and 3 portal pages.

| Module | DocType | Type | Purpose |
|---|---|---|---|
| **Clinic Setup** | Clinic Settings | Single | Clinic details, booking rules, reminders, billing, ERPNext sync |
| | Medical Department | Master | Departments (8 created on install) |
| | Doctor | Master | Profile, fees, follow-up policy, linked user |
| | Doctor Schedule | Master | Weekly time windows and slot duration, with validity dates |
| | Doctor Schedule Slot | Child | Day, from/to time, max patients |
| | Doctor Leave | Master | Leave dates that block booking |
| | Lab Test Template | Master | Test definition with rate and parameters |
| | Lab Test Parameter | Child | Parameter, unit, normal range |
| **Patient Care** | Patient | Master | Demographics, contact, allergies, portal user |
| | Patient Appointment | Transaction | Booking with status machine |
| | Vital Signs | Transaction | Vitals with BMI and abnormal flags |
| | Patient Encounter | Submittable | The consultation |
| | Encounter Diagnosis | Child | Diagnosis and ICD-10 code |
| | Encounter Lab Test | Child | Lab orders |
| | Prescription | Submittable | Medication orders with dispense status |
| | Prescription Item | Child | Medication, dosage, frequency, days, quantity |
| | Lab Test | Submittable | Sample and results |
| | Lab Test Result | Child | Result value and flag |
| **Pharmacy** | Medication | Master | Drug master with stock |
| | Pharmacy Stock Entry | Submittable | Receipt / Dispense / Adjustment |
| | Pharmacy Stock Entry Item | Child | Line items |
| **Clinic Billing** | Clinic Invoice | Submittable | Patient bill |
| | Clinic Invoice Item | Child | Billable line, linked to its source document |
| | Clinic Payment | Submittable | Payment against an invoice |

## Installation

Use the branch that matches your bench:

| Branch | Frappe | ERPNext (optional) | Python |
|---|---|---|---|
| [`version-16`](https://github.com/usama425/clinic_flow/tree/version-16) | v16 | v16 | 3.14 |
| [`version-15`](https://github.com/usama425/clinic_flow/tree/version-15) | v15 | v15 | 3.10 or newer |
| [`version-14`](https://github.com/usama425/clinic_flow/tree/version-14) | v14 | v14 | 3.10 or newer |

You need a working [Frappe bench](https://frappeframework.com/docs/user/en/installation) on Frappe v14, v15 or v16.

```bash
cd ~/frappe-bench

# get the app (the branch must match your Frappe version)
bench get-app https://github.com/usama425/clinic_flow --branch version-16

# install on a site
bench --site clinic.localhost install-app clinic_flow
bench --site clinic.localhost migrate
bench build --app clinic_flow
bench restart
```

Installing the app creates the clinic roles, 8 default departments and sensible defaults in **Clinic Settings**.

> **Optional:** install ERPNext on the same site, then turn on **Create ERPNext Sales Invoice on Submit** in Clinic Settings and enter the Company and income Item Code.

## Getting started

1. **Clinic Settings** (`/desk/clinic-settings`): set the clinic name, address, phone, currency and booking rules.
2. **Doctors**: add a doctor with fees and a follow-up policy. Link their **User** so they get the Doctor role and their own queue.
3. **Doctor Schedule**: use **Add Weekday Template** to create, for example, Mon–Fri 09:00–13:00 with 15-minute slots. **Preview Slots** shows what patients will see.
4. **Masters**: add Lab Test Templates and Medications, then post a **Receipt** Stock Entry to load opening stock.
5. **Book**: create a Patient, then **Book Appointment** → **Find Available Slot**.
6. **Run the day** from **Clinic Queue** (`/desk/clinic-queue`): Check In → Vitals → Start → submit the consultation → Dispense → Record Payment.

## Roles and permissions

| Role | Access |
|---|---|
| **Clinic Manager** | Everything, including settings and reports |
| **Receptionist** | Patients, appointments, invoices, payments; read-only on consultations |
| **Doctor** | Own appointments and consultations, prescriptions, own leave |
| **Lab Technician** | Lab tests and results |
| **Pharmacist** | Medications, stock entries; read-only on prescriptions |
| **Patient** (portal) | Own appointments, prescriptions, lab reports and invoices only |

Row-level rules live in `clinic_flow/utils/permissions.py` and are registered through `permission_query_conditions` and `has_permission` hooks:
- A doctor sees only their own appointments and encounters in lists and reports.
- A portal patient can only open records whose `patient` is their own.

## Patient portal

Use **Invite to Portal** on a Patient to create a website login with the **Patient** role. Patients then get:

| Route | What it does |
|---|---|
| `/book-appointment` | Filter by department, choose a doctor, pick a date and a free slot, confirm |
| `/my-appointments` | Upcoming and past visits, cancellation (outside the configured window), prescription PDFs |
| `/my-lab-reports` | Lab test status and completed report PDFs, with abnormal results highlighted |

## Reports and dashboard

| Report | Shows |
|---|---|
| **Doctor Utilisation** | Available slots vs booked, completed, no-show and cancelled per doctor; utilisation %, no-show %, revenue; chart and summary cards |
| **Clinic Revenue** | Net revenue by Day, Month or Doctor, split by Consultation / Lab / Medication / Procedure, with discount spread across lines; collected vs outstanding |
| **Low Stock Medications** | Stock vs reorder level, 30-day dispense rate, days of stock left, suggested order quantity |

The **ClinicFlow** workspace shows:
- **Number cards:** Today's Appointments, Waiting Patients, Pending Lab Tests, New Patients This Month, Revenue This Month, Outstanding Amount
- **Charts:** Appointments Trend, Monthly Revenue, Appointments by Status, Appointments by Department

## Automation

| Job | Schedule | What it does |
|---|---|---|
| `send_appointment_reminders` | every 15 minutes | Emails (and optionally texts) patients whose appointment starts within the reminder window, once each |
| `mark_no_show_appointments` | daily | Past appointments still `Scheduled` become `No Show` |
| `notify_low_stock_medications` | daily | Emails pharmacists and managers the medications at or below reorder level |

Event-driven notifications:
- Booking confirmation email
- Cancellation email
- "Lab report ready" email
- In-app alert to the doctor when a result is abnormal
- Realtime `clinic_queue_updated` event that refreshes every open Clinic Queue

## API

All endpoints are whitelisted methods under `/api/method/`.

| Method | HTTP | Purpose |
|---|---|---|
| `clinic_flow.api.get_slots` | GET | Slots for `doctor` on `date`, each marked `available` with a `reason` |
| `clinic_flow.api.book_appointment` | POST | Portal booking for the logged-in patient |
| `clinic_flow.api.cancel_my_appointment` | POST | Portal cancellation, checked against the cancellation window |
| `clinic_flow.api.get_portal_doctors` | GET | Active doctors for the booking page |
| `clinic_flow.api.get_queue` | GET | Today's queue, grouped counts, linked encounters |
| `clinic_flow.api.get_patient_history` | GET | Vitals, encounters, diagnoses and lab tests for a patient |

Example:

```bash
curl -X GET "https://clinic.example.com/api/method/clinic_flow.api.get_slots?doctor=DR-0001&date=2026-11-03" \
  -H "Authorization: token <api_key>:<api_secret>"
```

## Running tests

```bash
bench --site clinic.localhost set-config allow_tests true
bench --site clinic.localhost run-tests --app clinic_flow
```

The suite covers:
- slot generation, booked-slot blocking, double-booking, out-of-schedule and on-leave rejection
- status transitions, fee calculation, duration and end time
- BMI and vitals flags
- prescription quantity maths
- lab result flagging and the submit guard
- invoice totals, discount, partial/full payment, overpayment and payment cancellation
- pharmacy receipt and dispense, negative-stock protection, cancel reversal, and dispense billing

## Project structure

```
clinic_flow/
├── clinic_flow/
│   ├── hooks.py                 # app wiring: scheduler, permissions, portal, jinja, calendar
│   ├── api.py                   # whitelisted endpoints (portal, queue, history)
│   ├── tasks.py                 # scheduled jobs
│   ├── notifications.py         # email / SMS / in-app alerts
│   ├── install.py               # roles, departments, default settings
│   ├── utils/
│   │   ├── scheduling.py        # slot engine and booking validation
│   │   ├── billing.py           # shared "add to open invoice" logic
│   │   ├── permissions.py       # row-level permission rules
│   │   ├── erpnext_integration.py
│   │   └── jinja.py
│   ├── clinic_setup/            # settings, doctors, schedules, lab templates,
│   │                            # Clinic Queue page, workspace, number cards, charts
│   ├── patient_care/            # patients, appointments, encounters, prescriptions,
│   │                            # lab tests, vitals, Doctor Utilisation report
│   ├── pharmacy/                # medications, stock entries, Low Stock report
│   ├── clinic_billing/          # invoices, payments, Clinic Revenue report
│   ├── www/                     # patient portal pages
│   ├── templates/emails/        # email templates
│   ├── public/                  # desk JS helpers, CSS, logo
│   └── tests/factories.py       # test data builders
├── pyproject.toml
├── license.txt
└── README.md
```

## Technical highlights

- **Domain logic in plain functions.** The slot engine, quantity calculation, result flagging and BMI code are pure functions, so they are easy to unit test and reuse between Desk, portal and API.
- **Explicit state machine.** Appointment status changes go through one `TRANSITIONS` map instead of ad-hoc field writes.
- **Concurrency-safe stock.** `SELECT … FOR UPDATE` before each stock movement.
- **Document chaining.** One consultation submit fans out to a Prescription, Lab Tests and invoice lines. Cancelling it reverses them, with guards when downstream work has already happened.
- **Realtime UI.** Server events push queue updates to every open Clinic Queue board.
- **Row-level security** through Frappe permission hooks, not just role checks.
- **Optional integration.** ERPNext is detected at runtime, and a sync failure is logged without blocking clinic work.

## Roadmap

- [ ] Online payment on the booking page (Stripe / local gateways)
- [ ] WhatsApp reminders
- [ ] Procedures and packages
- [ ] Inpatient admissions and bed management
- [ ] Batch and expiry-wise pharmacy stock
- [ ] Frappe UI (Vue) mobile app for doctors

## Screenshots

> Add screenshots to `docs/screenshots/` and link them here: Clinic Queue, slot picker, consultation, lab report print, booking portal.

## Contributing

Bug reports, ideas and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup, code style and how to run the tests, and use the [issue forms](https://github.com/usama425/clinic_flow/issues/new/choose) to report a bug or request a feature.

Security problems should be reported privately as described in [SECURITY.md](SECURITY.md).

## License

MIT © 2026 Usama Abdullah. See [license.txt](license.txt).
