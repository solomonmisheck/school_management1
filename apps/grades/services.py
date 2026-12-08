from decimal import ROUND_HALF_UP, Decimal

from .models import Assessment, GradeBand, Score


def weighted_average(pairs):
    """pairs: iterable of (percentage, weight). Returns the weighted mean as a Decimal, or None."""
    total_weight = Decimal(0)
    total = Decimal(0)
    for percentage, weight in pairs:
        total += Decimal(percentage) * Decimal(weight)
        total_weight += Decimal(weight)
    if not total_weight:
        return None
    return (total / total_weight).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def term_results(student, term, section=None):
    """Per-subject results for one student in one term.

    Each item: subject, scores (assessment, score), average percentage and CBC band.
    Only assessments the student has a score for count towards the average.
    """
    if section is None:
        enrollment = (
            student.enrollments.filter(academic_year=term.academic_year)
            .select_related("section__grade_level").first()
        )
        if enrollment is None:
            return []
        section = enrollment.section
    stage_section = section
    stage = section.grade_level.stage

    scores = (
        Score.objects.filter(student=student, assessment__term=term, assessment__section=stage_section)
        .select_related("assessment", "assessment__subject")
        .order_by("assessment__subject__name", "assessment__date")
    )
    by_subject = {}
    for s in scores:
        by_subject.setdefault(s.assessment.subject, []).append(s)

    # Include subjects that have assessments but no scores yet, so gaps are visible.
    for a in Assessment.objects.filter(section=stage_section, term=term).select_related("subject"):
        by_subject.setdefault(a.subject, [])

    results = []
    for subject in sorted(by_subject, key=lambda x: x.name):
        subject_scores = by_subject[subject]
        average = weighted_average((s.percentage, s.assessment.weight) for s in subject_scores)
        results.append({
            "subject": subject,
            "scores": subject_scores,
            "average": average,
            "band": GradeBand.for_score(average, stage),
        })
    return results


def overall_average(results):
    averages = [r["average"] for r in results if r["average"] is not None]
    if not averages:
        return None
    return (sum(averages) / len(averages)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
