from manuscripts.build_contract_reference import (
    constraints_tex,
    contract_identifier_voice_marker,
    field_path_tex,
    unit_hint,
)


def test_field_path_breaks_only_at_separator_without_losing_identifier() -> None:
    rendered = field_path_tex("cases[].historical_amended_receipt.declared_sha256")

    assert rendered == (
        r"\texttt{cases[].\allowbreak{}historical\_\allowbreak{}amended\_\allowbreak{}"
        r"receipt.\allowbreak{}declared\_\allowbreak{}sha256}"
    )


def test_camel_case_field_path_breaks_without_changing_spelling() -> None:
    rendered = field_path_tex("fixedPolicyExpectedNpv")

    assert rendered == r"\texttt{fixed\allowbreak{}Policy\allowbreak{}Expected\allowbreak{}Npv}"


def test_reserved_voice_word_in_exact_schema_identifier_is_marked_as_machine_data() -> None:
    assert contract_identifier_voice_marker("frontierPolicy.replanningReceipts") == (
        " % voice-ok: literal schema field identifier"
    )
    assert contract_identifier_voice_marker("historical_amended_receipt") == (
        " % voice-ok: literal schema field identifier"
    )
    assert contract_identifier_voice_marker("frontierPolicy.trainingReceiptSha256") == (
        " % voice-ok: literal schema field identifier"
    )
    assert contract_identifier_voice_marker("frontierPolicy.trainingRuns") == ""


def test_numeric_enum_is_rendered_as_breakable_values() -> None:
    rendered = constraints_tex({"enum": [101, 103, 107, 109]})

    assert rendered == (
        r"enum: \path{[}\path{101},\allowbreak{} \path{103},\allowbreak{} "
        r"\path{107},\allowbreak{} \path{109}\path{]}"
    )


def test_string_enum_keeps_breakable_path_tokens() -> None:
    rendered = constraints_tex({"enum": ["published", "declared", "synthetic"]})

    assert rendered == (
        r"enum: \path{published},\allowbreak{} \path{declared},\allowbreak{} \path{synthetic}"
    )


def test_grid_dimensions_are_counts_not_milliseconds() -> None:
    assert unit_hint("instance.dims[]", {"type": "integer"}) == "block-grid dimension (count)"


def test_millisecond_suffixes_require_a_real_field_boundary() -> None:
    assert unit_hint("solver.runtimeMs", {"type": "number"}) == "milliseconds"
    assert unit_hint("bound.algorithm4_ms", {"type": "number"}) == "milliseconds"
