import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import load_workbook
from PIL import Image
from rest_framework.test import APIClient

from students.models import AcademicOption, Batch, PhotoDeletion, Student
from students.photos import PhotoUnavailable
from workspace.models import Centre, Membership

pytestmark = pytest.mark.django_db


@pytest.fixture
def managed(django_user_model):
    centre = Centre.objects.create(name="Synthetic Centre", slug="synthetic")
    other = Centre.objects.create(name="Other Synthetic Centre", slug="other")
    admin = django_user_model.objects.create_user(username="synthetic_admin")
    teacher = django_user_model.objects.create_user(username="synthetic_teacher")
    accountant = django_user_model.objects.create_user(username="synthetic_accountant")
    foreign_teacher = Membership.objects.create(user=teacher, centre=other, role="teacher")
    assignment = Membership.objects.create(user=teacher, centre=centre, role="teacher")
    Membership.objects.create(user=admin, centre=centre, role="administrator")
    Membership.objects.create(user=accountant, centre=centre, role="accountant")
    client = APIClient()
    client.force_authenticate(admin)
    base = f"/api/centres/{centre.id}/"
    options = {item["name"]: item["id"] for item in client.get(base + "catalog/").json()["options"]}
    result = client.post(base + "catalog/batches/", {
        "name": "Synthetic Evening", "days": "1,3", "start_time": "16:00",
        "end_time": "17:00", "teacher": assignment.id,
    }, format="json")
    assert result.status_code == 201, result.data
    payload = {
        "full_name": "Synthetic Learner", "date_of_birth": "2017-03-07", "gender": "Not specified",
        "school_name": "Synthetic School", "standard": "4", "board": options["CBSE"],
        "medium": options["Tamil"], "batch": result.json()["id"], "admission_date": "2024-06-10",
        "address": "Synthetic address", "remarks": "Synthetic remark", "status": "active",
        "guardians": [{"name": "Synthetic Guardian", "relationship": "Parent", "phone": "+915550001234"}],
    }
    return client, base, payload, centre, other, teacher, accountant, foreign_teacher


def admit(client, base, payload):
    response = client.post(base + "students/", payload, format="json")
    assert response.status_code == 201, response.data
    return response.json()


def test_admission_validation_and_duplicate_protection(managed):
    client, base, payload, centre, other, _, _, foreign_teacher = managed
    foreign_board = AcademicOption.objects.get(centre=other, name="CBSE")
    invalid_values = [
        {"board": foreign_board.id}, {"board": payload["medium"]}, {"standard": "13"},
        {"admission_date": "2010-02-01"}, {"guardians": []},
    ]
    for invalid in invalid_values:
        assert client.post(base + "students/", payload | invalid, format="json").status_code == 400

    first = admit(client, base, payload | {"code": "submitted-code", "centre": str(other.id)})
    assert first["code"].startswith("STU-") and first["code"] != "submitted-code"
    assert Student.objects.get(pk=first["id"]).centre == centre
    duplicate = payload | {"full_name": " synthetic  learner ", "guardians": [
        payload["guardians"][0] | {"phone": "(555)000-1234"},
    ]}
    assert client.post(base + "students/", duplicate, format="json").status_code == 400
    assert client.post(base + "catalog/batches/", {
        "name": "Foreign teacher", "days": "1", "start_time": "16:00", "end_time": "17:00",
        "teacher": foreign_teacher.id,
    }, format="json").status_code == 400
    assert client.patch(base + f"catalog/batches/{payload['batch']}/", {
        "end_time": "15:00",
    }, format="json").status_code == 400


def test_role_and_student_scope(managed):
    client, base, payload, centre, other, teacher, accountant, _ = managed
    first = admit(client, base, payload)
    another_batch = Batch.objects.create(
        centre=centre, name="Unassigned", days="2", start_time="15:00", end_time="17:00",
    )
    hidden = admit(client, base, payload | {"full_name": "Unassigned Learner", "batch": another_batch.pk})
    path = base + f"students/{first['id']}/"
    denied = base + f"students/{hidden['id']}/"
    assert client.get(f"/api/centres/{other.id}/students/{first['id']}/").status_code == 404
    assert client.delete(path).status_code == 405

    client.force_authenticate(teacher)
    assert client.get(base + "students/").json()["count"] == 1
    assert client.post(base + "students/search/", {"q": "5550001234"}, format="json").json()["count"] == 0
    visible = client.get(path).json()
    assert "address" not in visible and "guardians" not in visible and "primary_phone" not in visible
    assert client.get(denied).status_code == 404
    assert client.get(denied + "photo/").status_code == 404
    assert client.patch(path, {"full_name": "Denied"}, format="json").status_code == 403
    assert client.post(base + "students/export/csv/", {}, format="json").status_code == 403

    client.force_authenticate(accountant)
    data = client.get(path).json()
    assert data["primary_phone"] == "+915550001234"
    assert "date_of_birth" not in data and "has_photo" not in data
    assert client.get(path + "photo/").status_code == 403
    assert client.post(path + "archive/").status_code == 403


def test_search_pagination_profile_update_archive_and_exports(managed):
    client, base, payload, *_ = managed
    first = admit(client, base, payload | {"full_name": "=Synthetic Name"})
    path = base + f"students/{first['id']}/"
    assert client.patch(path, {"status": "inactive", "school_name": "Updated School"}, format="json").json()["school_name"] == "Updated School"
    assert client.post(base + "students/search/", {"q": "5550001234", "standard": "4", "status": "inactive", "batch": payload["batch"]}, format="json").json()["count"] == 1
    assert client.post(base + "students/search/", {"q": first["code"]}, format="json").json()["count"] == 1
    for index in range(20):
        admit(client, base, payload | {"full_name": f"Learner {index}"})
    second_page = client.get(base + "students/?page=2").json()
    assert second_page["count"] == 21 and len(second_page["results"]) == 1

    csv = client.post(base + "students/export/csv/", {"status": "inactive"}, format="json")
    assert csv.status_code == 200 and b"'=Synthetic Name" in csv.content and b"Learner 1" not in csv.content
    xlsx = client.post(base + "students/export/xlsx/", {"status": "inactive"}, format="json")
    rows = list(load_workbook(io.BytesIO(xlsx.content), read_only=True).active.values)
    assert len(rows) == 2 and rows[1][1] == "'=Synthetic Name"

    assert client.post(path + "archive/").status_code == 204
    assert client.post(path + "archive/").status_code == 204
    assert client.get(base + "students/?status=inactive").json()["count"] == 0
    assert client.get(base + "students/?archived=true").json()["count"] == 1
    assert client.get(path).json()["status"] == "discontinued"
    assert client.patch(path, {"status": "active"}, format="json").status_code == 400
    assert Student.objects.get(pk=first["id"]).guardians.count() == 1


def jpeg_upload():
    photo = io.BytesIO()
    Image.new("RGB", (20, 15), "navy").save(photo, "JPEG", comment=b"metadata")
    return SimpleUploadedFile("synthetic.jpg", photo.getvalue(), content_type="image/jpeg")


def test_photo_validation_and_private_replacement(managed, settings, tmp_path, django_capture_on_commit_callbacks):
    settings.STUDENT_PHOTO_STORAGE = "local"
    settings.STUDENT_PHOTO_ROOT = tmp_path
    client, base, payload, _, other, _, _, _ = managed
    student = admit(client, base, payload)
    path = base + f"students/{student['id']}/photo/"
    wrong = SimpleUploadedFile("untrusted.jpg", b"invalid", content_type="image/jpeg")
    assert client.post(path, {"photo": wrong}, format="multipart").status_code == 400
    assert client.post(path, {"photo": jpeg_upload()}, format="multipart").status_code == 201
    original_key = Student.objects.get(pk=student["id"]).photo_key
    content = client.get(path)
    assert content.status_code == 200 and "no-store" in content.headers["Cache-Control"]
    with Image.open(io.BytesIO(content.content)) as image:
        assert image.size == (20, 15) and "comment" not in image.info
    assert APIClient().get(path).status_code == 401
    assert client.get(f"/api/centres/{other.id}/students/{student['id']}/photo/").status_code == 404

    with django_capture_on_commit_callbacks(execute=True):
        assert client.post(path, {"photo": jpeg_upload()}, format="multipart").status_code == 201
    assert not (tmp_path / original_key).exists() and not PhotoDeletion.objects.exists()
    with django_capture_on_commit_callbacks(execute=True):
        assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404


def test_failed_photo_replacement_preserves_current_key(managed, settings, tmp_path, monkeypatch):
    settings.STUDENT_PHOTO_STORAGE = "local"
    settings.STUDENT_PHOTO_ROOT = tmp_path
    client, base, payload, *_ = managed
    student = admit(client, base, payload)
    path = base + f"students/{student['id']}/photo/"
    assert client.post(path, {"photo": jpeg_upload()}, format="multipart").status_code == 201
    original = Student.objects.get(pk=student["id"]).photo_key

    from students.photos import LocalPhotos

    def failed(*args):
        raise PhotoUnavailable()

    monkeypatch.setattr(LocalPhotos, "upload", failed)
    assert client.post(path, {"photo": jpeg_upload()}, format="multipart").status_code == 503
    assert Student.objects.get(pk=student["id"]).photo_key == original
