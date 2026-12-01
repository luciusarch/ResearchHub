import pytest

from authorization.conftest import actor


@pytest.mark.parametrize(("value", "expected"), [
    (None, None), ("1234542", "****42"), ("+123456789012342", "****42"),
    ("555 123 45 42", "****42"), ("+90 555-123.45-42", "****42"),
    ("123456", "****"), ("1234567890123456", "****"),
    ("+90 (555) 123 45 42", "****"), ("12a34542", "****"),
    ("+90+5551234542", "****"), ("+90\t5551234542", "****"),
    ("5551234542\n", "****"), (" 5551234542", "****"),
    ("555\u00a01234542", "****"), ("１２３４５４２", "****"), ("123--4542", "****"),
    ("9" * 10000, "****"),
])
def test_phone_grammar(privacy_dataset, value, expected):
    engine, _ = privacy_dataset
    with engine.begin() as db:
        actor(db, None)
        assert db.exec_driver_sql("SELECT public.fn_mask_phone(%s)", (value,)).scalar_one() == expected


def test_canonical_email_is_reused(privacy_dataset):
    engine, _ = privacy_dataset
    with engine.begin() as db:
        actor(db, None)
        for value, expected in ((None, None), ("test@example.invalid", "t***"),
                                ("Şehir@example.invalid", "Ş***"), ("𐐀lab@example.invalid", "𐐀***")):
            actual = db.exec_driver_sql("SELECT public.fn_mask_email(%s)", (value,)).scalar_one()
            assert actual == expected
            print(f"MASK email={actual!r}")
        for value in ("+90 555-123.45-42", "bad-format", None):
            print("MASK phone=" + repr(db.exec_driver_sql("SELECT public.fn_mask_phone(%s)", (value,)).scalar_one()))
