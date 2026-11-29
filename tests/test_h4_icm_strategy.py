from decimal import Decimal

from training.ai_strategy import _calculate_icm_call_ev


def test_icm_call_ev_uses_exact_payout_model_for_small_fields():
    value = _calculate_icm_call_ev(
        {"hero": Decimal("100"), "villain": Decimal("100"), "third": Decimal("100")},
        (Decimal("50"), Decimal("30"), Decimal("20")),
        "hero",
        Decimal("20"),
        Decimal("10"),
        0.50,
        0.10,
        0.40,
        0.55,
    )
    assert isinstance(value, float)


def test_icm_call_ev_is_skipped_for_fields_above_exact_icm_limit():
    stacks = {f"P{i}": Decimal("100") for i in range(10)}
    value = _calculate_icm_call_ev(
        stacks, (Decimal("50"), Decimal("30"), Decimal("20")),
        "P0", Decimal("20"), Decimal("10"),
        0.5, 0.1, 0.4, 0.55,
    )
    assert value is None


def test_icm_call_ev_returns_none_for_missing_hero_or_invalid_payouts():
    assert _calculate_icm_call_ev(
        {"villain": Decimal("100"), "third": Decimal("100")},
        (Decimal("50"), Decimal("30")),
        "hero", Decimal("20"), Decimal("10"),
        0.5, 0.1, 0.4, 0.55,
    ) is None
