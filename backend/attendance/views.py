from django.db import transaction
from django.db.models import F, Q
from django.db.models.functions import TruncMonth
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from students.exports import export_table
from students.models import Batch, STANDARDS, Student
from students.views import CentreStudentsView
from workspace.models import AuditEvent, Membership

from .models import Correction, Record, Session
from .serializers import CorrectionInput, Day, Filters, Marking
from .services import counts, percentage


class Conflict(APIException):
    status_code = 409
    default_detail = "Attendance changed. Reload before retrying."


def timings(start, end):
    return {"start_time": start.isoformat(timespec="minutes"), "end_time": end.isoformat(timespec="minutes")}


def session_data(session):
    return {"id": session.pk, "date": session.date, "batch": session.batch_name,
            **timings(session.start_time, session.end_time)}


def mark_data(record):
    return {"id": record.pk, "status": record.status, "remarks": record.remarks, "version": record.version}


def student_data(student, standard):
    return {"student": student.pk, "full_name": student.full_name, "code": student.code, "standard": standard}


class ScopedAttendance(CentreStudentsView):
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not self.manager and self.role != Membership.Role.TEACHER:
            raise PermissionDenied()

    def batches(self):
        rows = Batch.objects.filter(centre=self.centre)
        if not self.manager:
            rows = rows.filter(teacher__user=self.request.user, teacher__centre=self.centre,
                               teacher__role=Membership.Role.TEACHER)
        return rows

    def records(self):
        rows = Record.objects.filter(session__batch__in=self.batches(), student__centre=self.centre)
        return rows if self.manager else rows.filter(student__batch_id=F("session__batch_id"), student__archived_at__isnull=True)

    def roster(self, batch, date, standard=None):
        students = Student.objects.filter(centre=self.centre, batch=batch, admission_date__lte=date,
                                          status=Student.Status.ACTIVE, archived_at__isnull=True)
        return students.filter(standard=standard) if standard else students


class SetupView(ScopedAttendance):
    def get(self, request, centre_id):
        return Response({"batches": [{"id": b.pk, "name": b.name, "days": b.days,
                                      **timings(b.start_time, b.end_time)} for b in self.batches().order_by("name")],
                         "standards": [value for value, _ in STANDARDS], "today": timezone.localdate()})


class TodayView(ScopedAttendance):
    def get(self, request, centre_id):
        today = timezone.localdate()
        return Response({"date": today,
                         **percentage(self.records().filter(session__date=today).aggregate(**counts()))})


class SessionView(ScopedAttendance):
    def get(self, request, centre_id):
        form = Day(data=request.query_params)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        batch = get_object_or_404(self.batches(), pk=data["batch"])
        date, standard = data["date"], data.get("standard")
        sessions = list(Session.objects.filter(batch=batch, date=date))
        roster = self.roster(batch, date, standard)
        marks = self.records().filter(session__in=sessions).select_related("student")
        if standard:
            marks = marks.filter(Q(standard=standard) | Q(student__in=roster))
        return Response({"instructional": str(date.isoweekday()) in batch.days.split(","),
                         "sessions": [session_data(row) for row in sessions],
                         "roster": [student_data(row, row.standard) for row in roster],
                         "marks": [{"session": row.session_id, **student_data(row.student, row.standard), **mark_data(row)}
                                   for row in marks]})

    def find_session(self, batch, date, data):
        rows = Session.objects.filter(batch=batch, date=date)
        if data.get("session"):
            return get_object_or_404(rows, pk=data["session"])
        start, end = data.get("start_time", batch.start_time), data.get("end_time", batch.end_time)
        if session := rows.filter(start_time=start).first():
            if session.end_time != end:
                raise ValidationError("A session already starts at this time with different timings.")
            return session
        if str(date.isoweekday()) not in batch.days.split(","):
            raise ValidationError("This date is outside the batch tuition days.")
        if rows.filter(start_time__lt=end, end_time__gt=start).exists():
            raise ValidationError("Session timings overlap an existing session.")
        return rows.create(batch=batch, date=date, start_time=start, end_time=end, batch_name=batch.name)

    @transaction.atomic
    def post(self, request, centre_id):
        form = Marking(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        batch = get_object_or_404(self.batches().select_for_update(of=("self",), no_key=True), pk=data["batch"])
        date = data["date"]
        session = self.find_session(batch, date, data)
        existing = {row.student_id: row for row in self.records().filter(session=session)}
        eligible = self.roster(batch, date, data.get("standard")).select_for_update(no_key=True).order_by("pk")
        if data["all_present"]:
            new_rows = [Record(session=session, student=student, status="present", standard=student.standard,
                               marked_by=request.user) for student in eligible.exclude(pk__in=existing)]
        else:
            requested = {row["student"]: row for row in data["marks"]}
            new_ids = requested.keys() - existing.keys()
            roster = {student.pk: student for student in eligible.filter(pk__in=new_ids)}
            if roster.keys() != new_ids:
                raise ValidationError("One or more students are outside this session roster.")
            for pk in requested.keys() & existing.keys():
                row, old = requested[pk], existing[pk]
                if (row["status"], row["remarks"]) != (old.status, old.remarks):
                    raise Conflict("Existing marks must be changed through a correction.")
            new_rows = [Record(session=session, student=student, standard=student.standard, marked_by=request.user,
                               status=requested[pk]["status"], remarks=requested[pk]["remarks"])
                        for pk, student in roster.items()]
        if not new_rows and not existing:
            raise ValidationError("No eligible students for this session.")
        if new_rows:
            Record.objects.bulk_create(new_rows)
            AuditEvent.objects.create(actor=request.user, centre=self.centre, action="attendance.mark")
        return Response({"created": len(new_rows), "session": session_data(session)}, status=201 if new_rows else 200)


class CorrectView(ScopedAttendance):
    @transaction.atomic
    def post(self, request, centre_id, record_id):
        form = CorrectionInput(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        record = get_object_or_404(self.records().select_for_update(of=("self",), no_key=True), pk=record_id)
        if record.version != data["version"]:
            raise Conflict()
        before = {"status": record.status, "remarks": record.remarks}
        after = {"status": data["status"], "remarks": data["remarks"]}
        if before == after:
            raise ValidationError("Change a status or remark before correcting attendance.")
        Correction.objects.create(record=record, actor=request.user, reason=data["reason"], before=before, after=after)
        record.status, record.remarks = after["status"], after["remarks"]
        record.version += 1
        record.save(update_fields=["status", "remarks", "version"])
        AuditEvent.objects.create(actor=request.user, centre=self.centre, action="attendance.correct")
        return Response(mark_data(record))


class CorrectionHistory(ScopedAttendance):
    def get(self, request, centre_id, record_id):
        record = get_object_or_404(self.records(), pk=record_id)
        return Response(list(record.corrections.order_by("-pk").values("reason", "before", "after", "created_at")))


GROUPS = {
    "day": ("session__date",), "month": ("month",),
    "batch": ("session__batch_id", "session__batch__name"), "standard": ("standard",),
    "student": ("student_id", "student__full_name", "student__code"),
}


class ReportsView(ScopedAttendance):
    def post(self, request, centre_id, student_id=None, extension=None):
        form = Filters(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        rows = self.records()
        if student_id:
            students = Student.objects.filter(centre=self.centre)
            if not self.manager:
                students = students.filter(batch__in=self.batches(), archived_at__isnull=True)
            get_object_or_404(students, pk=student_id)
            rows = rows.filter(student_id=student_id)
        for key, lookup in (("date_from", "session__date__gte"), ("date_to", "session__date__lte"),
                            ("batch", "session__batch_id"), ("standard", "standard"), ("status", "status")):
            if key in data:
                rows = rows.filter(**{lookup: data[key]})
        if q := data.get("q"):
            rows = rows.filter(Q(student__full_name__icontains=q) | Q(student__code__icontains=q))
        summary = percentage(rows.aggregate(**counts()))
        if group := data.get("group"):
            fields = GROUPS[group]
            if group == "month":
                rows = rows.annotate(month=TruncMonth("session__date"))
            items = rows.values(*fields).annotate(**counts()).order_by(*fields)
            keys = ["label", *Record.Status.values, "percentage"]
            headers = ["Group", "Present", "Absent", "Late", "Leave", "Percentage"]

            def convert(row):
                label = " · ".join(str(row[field])[:7] if group == "month" else str(row[field])
                                   for field in fields if not field.endswith("_id"))
                return {"label": label, **percentage({key: row[key] for key in Record.Status.values})}
        else:
            items = rows.select_related("session", "student").order_by(
                "-session__date", "session__start_time", "student__full_name", "pk",
            )
            keys = ["date", "batch", "start_time", "end_time", "code", "full_name", "standard", "status", "remarks"]
            headers = ["Date", "Batch", "Start", "End", "Student ID", "Name", "Standard", "Status", "Remarks"]

            def convert(row):
                return {**session_data(row.session), **student_data(row.student, row.standard), **mark_data(row)}
        if extension:
            if extension not in ("csv", "xlsx"):
                raise NotFound()
            serialized = (convert(row) for row in items.iterator(chunk_size=500))
            return export_table(headers, ([str(row[key] if row[key] is not None else "") for key in keys]
                                          for row in serialized), extension, "attendance")
        paginator = PageNumberPagination()
        paginator.page_size = 20
        page = paginator.paginate_queryset(items, request, view=self)
        result = paginator.get_paginated_response([convert(row) for row in page])
        result.data["summary"] = summary
        return result
