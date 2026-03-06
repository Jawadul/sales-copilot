"""Tests for the experimentation system."""
from app.experiments.attribution import generate_attribution_token, extract_attribution_token
from app.experiments.analysis import _wilson_ci


def test_attribution_token_roundtrip():
    exp_id = "abc-123"
    var_id = "def-456"
    token = generate_attribution_token(exp_id, var_id)
    assert "sc:exp=abc-123" in token
    parsed = extract_attribution_token(token)
    assert parsed is not None
    assert parsed["experiment_id"] == exp_id
    assert parsed["variant_id"] == var_id


def test_attribution_no_match():
    assert extract_attribution_token("no token here") is None


def test_wilson_ci_zero():
    low, high = _wilson_ci(0, 0)
    assert low == 0.0
    assert high == 0.0


def test_wilson_ci_normal():
    low, high = _wilson_ci(10, 100)
    assert 0.0 < low < 0.1
    assert 0.1 < high < 0.2
    assert low < high


def test_wilson_ci_all_success():
    low, high = _wilson_ci(100, 100)
    assert low > 0.9
    assert high <= 1.0
