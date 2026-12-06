"""Procedure content review against SRS v1.3 section 8 (Report 5; ISO 9001:2015 clauses 7.5.2, 7.5.3)."""
import pytest

from quality.models import Procedure

# A step that SRS section 8 requires and that the seeded version 1 did not contain.
REQUIRED_STEPS = {
    "PR-01": "satisfaction survey to the end user (PR-04)",
    "PR-02": "3 or more breaches in a month",
    "PR-03": "Standard changes are pre-approved",
    "PR-04": "rated 1 or 2",
    "PR-05": "After at least one month, the manager checks the related KPI",
    "PR-06": "review minutes and the exported report are stored",
}


@pytest.mark.django_db
@pytest.mark.parametrize("code, step", REQUIRED_STEPS.items())
def test_current_procedure_contains_srs_step(code, step):
    current = Procedure.objects.get(code=code, is_current=True)
    assert step in current.content


@pytest.mark.django_db
@pytest.mark.parametrize("code", ["PR-01", "PR-03", "PR-05", "PR-06"])
def test_revised_procedures_keep_version_1_as_archive(code):
    versions = list(Procedure.objects.filter(code=code).order_by("version"))
    assert [v.version for v in versions] == [1, 2]
    assert versions[0].is_current is False and versions[1].is_current is True
    assert "SRS v1.3 section 8" in versions[1].change_note
