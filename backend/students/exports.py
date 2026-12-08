import csv
from decimal import Decimal

from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

HEADERS = ("Student ID", "Name", "Standard", "Board", "Medium", "Batch",
           "Admission date", "Status", "Archived", "Primary guardian", "Primary phone")


def spreadsheet_text(value):
    if isinstance(value, Decimal):
        return format(value, ".2f")
    if value is None:
        return ""
    value = ILLEGAL_CHARACTERS_RE.sub("", str(value))
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def export_rows(students):
    for student in students.iterator(chunk_size=500):
        guardians = student.guardians.all()
        primary = guardians[0] if guardians else None
        yield (
            student.code, student.full_name, student.standard, student.board.name, student.medium.name,
            student.batch.name, student.admission_date.isoformat(), student.status,
            "Yes" if student.archived_at else "No", primary.name if primary else "", primary.phone if primary else "",
        )


def student_export(students, extension):
    return export_table(HEADERS, export_rows(students), extension, "students")


def export_table(headers, rows, extension, filename):
    if extension == "csv":
        response = HttpResponse("\ufeff", content_type="text/csv; charset=utf-8")
        writer = csv.writer(response)
        writer.writerow(headers)
        for row in rows:
            writer.writerow([spreadsheet_text(value) for value in row])
    else:
        response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        workbook = Workbook(write_only=True)
        sheet = workbook.create_sheet(filename)
        sheet.append(tuple(headers))
        for row in rows:
            sheet.append([spreadsheet_text(value) for value in row])
        workbook.save(response)
    response["Content-Disposition"] = f'attachment; filename="{filename}.{extension}"'
    return response
