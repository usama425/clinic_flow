app_name = "clinic_flow"
app_title = "ClinicFlow"
app_publisher = "Usama Abdullah"
app_description = (
	"Clinic and patient management: appointments, consultations, prescriptions, lab, pharmacy and billing"
)
app_email = "uabdullah425@gmail.com"
app_license = "MIT"
required_apps = ["frappe"]

# Apps screen / desk
add_to_apps_screen = [
	{
		"name": "clinic_flow",
		"logo": "/assets/clinic_flow/images/clinicflow-logo.svg",
		"title": "ClinicFlow",
		"route": "/desk/clinicflow",
		"has_permission": "clinic_flow.utils.permissions.has_app_permission",
	}
]

# Assets
app_include_css = "/assets/clinic_flow/css/clinic_flow.css"
app_include_js = "/assets/clinic_flow/js/clinic_flow.js"
web_include_css = "/assets/clinic_flow/css/clinic_flow_portal.css"

# Calendar view for appointments
calendars = ["Patient Appointment"]

# Installation
after_install = "clinic_flow.install.after_install"
before_uninstall = "clinic_flow.install.before_uninstall"

# Portal
portal_menu_items = [
	{"title": "Book Appointment", "route": "/book-appointment", "role": "Patient"},
	{"title": "My Appointments", "route": "/my-appointments", "role": "Patient"},
	{"title": "My Lab Reports", "route": "/my-lab-reports", "role": "Patient"},
]

website_route_rules = []

# Users with the Patient role land on the portal, not the desk
role_home_page = {"Patient": "my-appointments"}

# Row-level permissions: doctors see their own records, patients see only their own
permission_query_conditions = {
	"Patient Appointment": "clinic_flow.utils.permissions.appointment_query",
	"Patient Encounter": "clinic_flow.utils.permissions.encounter_query",
	"Prescription": "clinic_flow.utils.permissions.patient_owned_query",
	"Lab Test": "clinic_flow.utils.permissions.patient_owned_query",
	"Clinic Invoice": "clinic_flow.utils.permissions.patient_owned_query",
}

has_permission = {
	"Patient Appointment": "clinic_flow.utils.permissions.has_patient_record_permission",
	"Prescription": "clinic_flow.utils.permissions.has_patient_record_permission",
	"Lab Test": "clinic_flow.utils.permissions.has_patient_record_permission",
	"Clinic Invoice": "clinic_flow.utils.permissions.has_patient_record_permission",
}

# Document events on core doctypes
doc_events = {
	"User": {
		"on_trash": "clinic_flow.utils.permissions.unlink_user_on_delete",
	},
}

# Scheduled tasks
scheduler_events = {
	"cron": {
		# every 15 minutes: send reminders for upcoming appointments
		"*/15 * * * *": ["clinic_flow.tasks.send_appointment_reminders"],
	},
	"daily": [
		"clinic_flow.tasks.mark_no_show_appointments",
		"clinic_flow.tasks.notify_low_stock_medications",
	],
}

# Jinja helpers available in print formats and web pages
jinja = {
	"methods": [
		"clinic_flow.utils.jinja.get_clinic_settings",
		"clinic_flow.utils.jinja.format_time_12h",
	],
}

# Fixtures exported with `bench export-fixtures`
fixtures = [
	{
		"dt": "Role",
		"filters": [
			[
				"name",
				"in",
				[
					"Clinic Manager",
					"Doctor",
					"Receptionist",
					"Lab Technician",
					"Pharmacist",
					"Patient",
				],
			]
		],
	},
]

# Test setup
before_tests = "clinic_flow.install.before_tests"

# Exempt linked docs from cancel cascades where we manage it ourselves
auto_cancel_exempted_doctypes = ["Clinic Payment"]
