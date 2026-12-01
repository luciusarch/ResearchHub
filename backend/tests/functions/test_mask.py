from procedures.fixtures import execute, fixture_id

from .fixtures import record


def mask(connection, email):
    return execute(connection, "SELECT public.fn_mask_email(:email)", email=email).scalar_one()


def test_mask_is_strict_deterministic_and_handles_unicode_code_points(migrated):
    with migrated.connect() as connection:
        assert mask(connection, None) is None
        valid = {
            "a@sample.example": "a***",
            "First.Last+tag@sub-domain.example": "F***",
            "a.very.long.local.part@sample.example": "a***",
            "Şule@sample.example": "Ş***",
            "é@sample.example": "é***",
            "森林@sample.example": "森***",
            "𐐀da@sample.example": "𐐀***",
            "4@a.b": "4***",
        }
        actual = {email: mask(connection, email) for email in valid}
        assert actual == valid
        assert all(len(value) == 4 and "@" not in value for value in actual.values())
        assert {email: mask(connection, email) for email in valid} == actual
        record("MASK", ascii=actual["First.Last+tag@sub-domain.example"], unicode=actual["Şule@sample.example"],
               supplementary=actual["𐐀da@sample.example"], null=mask(connection, None), characters=4)


def test_mask_applies_grammar_and_octet_bounds_without_input_leakage(migrated):
    with migrated.connect() as connection:
        invalid = (
            "", "a", "@sample.example", "a@", "a@@sample.example", "a@sample.example@x",
            "a..b@sample.example", ".a@sample.example", "a.@sample.example", "a@sample..example",
            "a@-sample.example", "a@sample-.example", "a@sample_example.org", "a@sample",
            "a@127.0.0.1.", "a@[127.0.0.1]", '"a"@sample.example', "a@örnek.example",
            " a@sample.example", "a@sample.example ", "a @sample.example", "a@ sample.example",
            "a\n@sample.example", "a@sample.example\n", "a@sample.example\r\n", "a\t@sample.example",
            "a\u0001@sample.example", "a\u00a0@sample.example", "a\u2066@sample.example", "🙂@sample.example",
            "a" * 65 + "@sample.example", "é" * 33 + "@sample.example", "a@" + "b" * 64 + ".example",
        )
        assert all(mask(connection, email) == "****" for email in invalid)
        at_limit = "a" * 64 + "@" + ".".join(("b" * 63, "c" * 63, "d" * 61))
        assert len(at_limit.encode()) == 254
        assert mask(connection, at_limit) == "a***"
        assert mask(connection, at_limit + "d") == "****"
        assert mask(connection, "é" * 32 + "@sample.example") == "é***"
        record("MASK", unsupported="****", unsupported_cases=len(invalid) + 1,
               max_supported_octets=len(at_limit.encode()))


def test_unicode_classification_works_under_an_ascii_caller_collation(migrated):
    with migrated.connect() as connection:
        classification = execute(connection, """
            SELECT (:local COLLATE pg_catalog."C") ~ '^[[:alnum:]]+$' AS under_c,
                   (:local COLLATE pg_catalog.pg_unicode_fast) ~ '^[[:alnum:]]+$' AS under_unicode,
                   public.fn_mask_email(:email COLLATE pg_catalog."C") AS masked
        """, local="Şule", email="Şule@sample.example").one()
        assert classification == (False, True, "Ş***")
        record("REVIEW", case="unicode_classification", **dict(classification._mapping))


def test_profile_view_masks_the_same_unicode_address_once_and_preserves_null_phone(seeded):
    engine, manifest = seeded
    with engine.begin() as connection:
        student = fixture_id(connection, manifest, "masking_profile", "user_id")
        raw_address = "Şule.kanit@researchhub.example"
        execute(connection, "UPDATE public.users SET email = :email, phone = NULL WHERE id = :u",
                email=raw_address, u=student)
        execute(connection, """
            INSERT INTO public.user_roles (user_id, role_id)
            SELECT :u, id FROM public.roles WHERE code = 'advisor'
        """, u=student)
        profile = execute(connection, """
            SELECT * FROM public.v_masked_student_profiles WHERE user_id = :u
        """, u=student).mappings().one()
        assert tuple(profile) == ("user_id", "display_name", "masked_email", "masked_phone")
        assert profile["masked_email"] == mask(connection, raw_address) == "Ş***"
        assert profile["masked_phone"] is None and raw_address not in profile.values()
        execute(connection, "UPDATE public.users SET is_active = false WHERE id = :u", u=student)
        assert execute(connection, "SELECT user_id FROM public.v_masked_student_profiles WHERE user_id = :u",
                       u=student).scalar_one_or_none() is None
        record("MASK", view="v_masked_student_profiles", masked_email=profile["masked_email"], masked_phone=None,
               active_multirole_rows=1, inactive_rows=0)
