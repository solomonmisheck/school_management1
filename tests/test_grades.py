from decimal import Decimal

import pytest
from django.urls import reverse

from apps.grades.models import Assessment, GradeBand, ReportCard, Score
from apps.grades.services import overall_average, term_results, weighted_average
from apps.school.models import GradeLevel, Stage

pytestmark = pytest.mark.django_db


def test_weighted_average():
    assert weighted_average([(Decimal(80), 1), (Decimal(50), 2)]) == Decimal("60.0")
    assert weighted_average([]) is None


@pytest.mark.parametrize("score,stage,code", [
    (90, Stage.UPPER_PRIMARY, "EE"), (74.9, Stage.UPPER_PRIMARY, "ME"), (10, Stage.LOWER_PRIMARY, "BE"),
    (95, Stage.JUNIOR, "EE1"), (60, Stage.JUNIOR, "ME1"), (41, Stage.JUNIOR, "ME2"), (5, Stage.SENIOR, "BE2"),
])
def test_cbc_bands(school, score, stage, code):
    assert GradeBand.for_score(Decimal(str(score)), stage).code == code


def test_term_results_use_weights_and_band(school):
    section, term, maths, amani = school["section"], school["term"], school["maths"], school["amani"]
    cat = Assessment.objects.create(section=section, subject=maths, term=term, name="CAT", max_score=20, weight=1, date=term.start_date)
    exam = Assessment.objects.create(section=section, subject=maths, term=term, name="Exam", max_score=100, weight=3, date=term.start_date)
    Score.objects.create(assessment=cat, student=amani, score=20)    # 100%
    Score.objects.create(assessment=exam, student=amani, score=60)   # 60%
    results = term_results(amani, term)
    assert len(results) == 1
    assert results[0]["average"] == Decimal("70.0")
    assert results[0]["band"].code == "ME"
    assert overall_average(results) == Decimal("70.0")


def test_gradebook_saves_and_validates_scores(school, login):
    section, term, maths, amani, brian = school["section"], school["term"], school["maths"], school["amani"], school["brian"]
    a = Assessment.objects.create(section=section, subject=maths, term=term, name="CAT", max_score=30, weight=1, date=term.start_date)
    client = login(school["teacher"])
    url = reverse("gradebook", args=[section.pk, maths.pk])
    client.post(url, {"term": term.pk, f"score_{a.id}_{amani.id}": "25", f"score_{a.id}_{brian.id}": "45"})
    assert Score.objects.get(assessment=a, student=amani).score == 25
    assert not Score.objects.filter(assessment=a, student=brian).exists()  # 45 > 30 rejected


def test_parent_cannot_open_unpublished_report_card(school, login):
    term = school["term"]
    client = login(school["parent"])
    url = reverse("report_card", args=[school["amani"].pk, term.pk])
    assert client.get(url).status_code == 403
    ReportCard.objects.filter(student=school["amani"], term=term).update(published=True)
    assert client.get(url).status_code == 200


def test_admin_publishes_report_cards_for_a_class(school, login):
    term = school["term"]
    client = login(school["admin"])
    client.post(reverse("section_reports", args=[school["section"].pk]), {"term": term.pk, "action": "publish"})
    assert ReportCard.objects.filter(term=term, published=True).count() == 2


def test_grade_levels_follow_kenyan_cbc(school):
    names = list(GradeLevel.objects.values_list("name", flat=True))
    assert names[:3] == ["PP1", "PP2", "Grade 1"]
    assert names[-1] == "Grade 12"
