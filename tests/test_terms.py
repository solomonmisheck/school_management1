import pytest
from django.urls import reverse

from apps.accounts.models import Role, User
from apps.school.models import Term

pytestmark = pytest.mark.django_db


@pytest.fixture
def bursar_no_terms(db):
    Term.objects.all().delete()
    return User.objects.create_user(email="b@t.test", password="x", role=Role.BURSAR)


def test_fee_pages_without_terms_explain_instead_of_crashing(bursar_no_terms, client):
    client.force_login(bursar_no_terms)
    assert client.get(reverse("fees_home")).status_code == 200
    response = client.get(reverse("fee_structure"))
    assert response.status_code == 404
    assert b"No term has been set up yet" in response.content


def test_non_numeric_term_is_not_found(school, login):
    response = login(school["bursar"]).get(reverse("invoice_list") + "?term=abc")
    assert response.status_code == 404
