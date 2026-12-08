from datetime import date, time
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model

from attendance.models import Record, Session
from billing.models import MonthlyBill, Payment, PaymentAllocation
from notifications.models import Notice, Template
from students.models import AcademicOption, Batch, Guardian, Student
from workspace.models import Centre, Membership

if settings.ENVIRONMENT != "test":
    raise RuntimeError("Use isolated PostgreSQL test settings.")

centre = Centre.objects.create(name="Synthetic Recovery", slug="synthetic-recovery")
second = Centre.objects.create(name="Synthetic Recovery Other", slug="synthetic-recovery-other")
actor = get_user_model().objects.create_user(username="synthetic_recovery_admin")
Membership.objects.create(centre=centre, user=actor, role="administrator")
batch = Batch.objects.create(centre=centre, name="Synthetic Recovery Batch", days="1",
                             start_time=time(16), end_time=time(17))
student = Student.objects.create(centre=centre, batch=batch, full_name="Synthetic Recovery Learner", standard="4",
    board=AcademicOption.objects.get(centre=centre, name="CBSE"), medium=AcademicOption.objects.get(centre=centre, name="Tamil"),
    date_of_birth=date(2016, 1, 1), gender="Not specified", school_name="Synthetic School",
    admission_date=date(2023, 1, 1), address="Synthetic", admission_fingerprint="synthetic-recovery")
guardian = Guardian.objects.create(student=student, name="Synthetic Guardian", relationship="Parent",
                                   phone="+12025550123", position=0)
bill = MonthlyBill.objects.create(student=student, period=date(2024, 1, 1), due_on=date(2024, 1, 15),
                                  academic_year="2023-2024", base_total=Decimal("500.00"))
from uuid import uuid4

payment = Payment.objects.create(centre=centre, student=student, request_id=uuid4(), amount=Decimal("210.25"),
                                 paid_on=date(2024, 1, 8), method="cash", recorded_by=actor)
PaymentAllocation.objects.create(payment=payment, bill=bill, amount=payment.amount)
session = Session.objects.create(batch=batch, date=date(2024, 1, 8), start_time=time(16),
                                 end_time=time(17), batch_name=batch.name)
record = Record.objects.create(session=session, student=student, standard="4", status="absent", marked_by=actor)
Notice.objects.create(centre=centre, student=student, kind="absent", source=str(record.pk), attendance_batch=batch,
                      template=Template.objects.get(centre=centre, category="attendance", language="en"),
                      guardian_id_snapshot=guardian.pk, guardian_name=guardian.name, phone=guardian.phone.lstrip("+"),
                      message="Synthetic attendance reminder", prepared_by=actor)
