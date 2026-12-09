from __future__ import annotations

from app.schemas.client import ClientCreate, ClientPatch
from app.schemas.common import cleared_fields, unset_fields
from app.schemas.workspace import WorkspacePatch


def test_client_create_normalises_email_currency_country_and_tax_id():
    payload = ClientCreate(
        name="  Acme  ",
        email="Billing@ACME.Example",
        tax_id=" ro 123.456-789 ",
        country_code="ro",
        default_currency="ron",
    )
    assert payload.name == "Acme"
    assert payload.email == "billing@acme.example"
    assert payload.tax_id == "RO123456789"
    assert payload.country_code == "RO"
    assert payload.default_currency == "RON"


def test_client_create_rejects_unknown_field_and_bad_currency():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        ClientCreate(name="Acme", unknown_field="typo")
    with pytest.raises(ValidationError):
        ClientCreate(name="Acme", default_currency="EURO")
    with pytest.raises(ValidationError):
        ClientCreate(name="Acme", payment_terms_days=400)


def test_merge_patch_distinguishes_absent_from_null():
    patch = ClientPatch.model_validate({"city": None, "notes": "net 30"})
    data = patch.model_dump(exclude_unset=True)

    assert cleared_fields(data) == {"city"}
    assert unset_fields(data) == {"notes"}
    # fields never sent are simply not in the payload
    assert "phone" not in data


def test_merge_patch_rejects_null_for_required_fields():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        ClientPatch.model_validate({"name": None})
    with pytest.raises(ValidationError):
        WorkspacePatch.model_validate({"base_currency": None})


def test_workspace_fiscal_year_day_is_capped_at_28():
    import pytest
    from pydantic import ValidationError

    assert WorkspacePatch(fiscal_year_start_day=28).fiscal_year_start_day == 28
    with pytest.raises(ValidationError):
        WorkspacePatch(fiscal_year_start_day=29)


def test_iban_is_compacted_and_validated():
    import pytest
    from pydantic import ValidationError

    assert (
        WorkspacePatch(iban="ro49 aaaa 1b31 0075 9384 0000").iban == "RO49AAAA1B31007593840000"
    )
    with pytest.raises(ValidationError):
        WorkspacePatch(iban="not-an-iban")
