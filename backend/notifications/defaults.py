# Keep this initial seed stable for migration 0002.
DEFAULTS = [
    ("English fee reminder", "fee", "en", "Hello {guardian_name}, {student_name}'s fee balance for {billing_month} is {pending_amount}, due {due_date}. {tuition_centre_name}"),
    ("Tamil fee reminder", "fee", "ta", "வணக்கம் {guardian_name}, {student_name} மாணவரின் {billing_month} மாதக் கட்டண நிலுவை {pending_amount}. கடைசி தேதி {due_date}. {tuition_centre_name}"),
    ("English attendance notification", "attendance", "en", "Hello {guardian_name}, attendance for {student_name} ({standard}): {attendance_status}. {tuition_centre_name}"),
    ("Tamil attendance notification", "attendance", "ta", "வணக்கம் {guardian_name}, {student_name} ({standard}) வருகைப் பதிவு: {attendance_status}. {tuition_centre_name}"),
    ("Payment confirmation", "payment", "en", "Hello {guardian_name}, {tuition_centre_name} recorded a payment of {payment_amount} for {student_name}. Reference: {payment_reference}."),
    ("Custom announcement", "announcement", "en", "Hello {guardian_name}, {tuition_centre_name} has an announcement for {student_name}."),
]


def seed_for(Template, centre_ids, alias):
    for centre_id in centre_ids:
        Template.objects.using(alias).bulk_create([
            Template(centre_id=centre_id, name=name, category=category, language=language, body=body)
            for name, category, language, body in DEFAULTS
        ], ignore_conflicts=True)
