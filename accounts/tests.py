import pytest
from django.conf import settings

from accounts.models import User


@pytest.mark.django_db
def test_admin_creates_user_and_first_login(client, admin_user):
    client.force_login(admin_user)
    resp = client.post("/manage/users/new/", {"email": "New@Example.org", "first_name": "N", "last_name": "U", "role": "student"})
    assert resp.status_code == 302
    user = User.objects.get(email="new@example.org")
    assert user.must_complete_setup and user.check_password(settings.INITIAL_PASSWORD)

    client.logout()
    assert client.login(username="NEW@example.org", password=settings.INITIAL_PASSWORD)
    assert client.get("/dashboard/").url == "/setup/"
    resp = client.post("/setup/", {"matriculation_number": "999", "new_password1": "a-much-better-pass-42", "new_password2": "a-much-better-pass-42"})
    assert resp.status_code == 302
    user.refresh_from_db()
    assert not user.must_complete_setup and user.matriculation_number == "999"
    assert client.get("/dashboard/").status_code == 200


@pytest.mark.django_db
def test_matriculation_number_unique(client, admin_user, student):
    other = User.objects.create_user("o@example.org", settings.INITIAL_PASSWORD, first_name="O", last_name="O")
    client.force_login(other)
    resp = client.post("/setup/", {"matriculation_number": student.matriculation_number, "new_password1": "a-much-better-pass-42", "new_password2": "a-much-better-pass-42"})
    assert resp.status_code == 200
    other.refresh_from_db()
    assert other.must_complete_setup


@pytest.mark.django_db
def test_students_cannot_access_admin_pages(client, student):
    client.force_login(student)
    assert client.get("/manage/").status_code == 403
    assert client.get("/manage/settings/").status_code == 403


@pytest.mark.django_db
def test_admin_pages_render(client, admin_user, student, make_contract):
    make_contract(student)
    client.force_login(admin_user)
    for url in ["/manage/", "/manage/?show=admins", f"/manage/users/{student.pk}/", "/manage/settings/", f"/manage/users/{student.pk}/week/", "/manage/exports/"]:
        assert client.get(url).status_code == 200, url
