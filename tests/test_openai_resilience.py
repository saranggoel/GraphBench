import infragraph.agents.openai_resilience as res

from infragraph.agents.openai_resilience import parse_retry_after_seconds_from_message


def test_parse_try_again_in_message():
    msg = "Please try again in 1.546s. Visit https://platform.openai.com/account/rate-limits"
    assert parse_retry_after_seconds_from_message(msg) == 1.546


def test_parse_missing_returns_none():
    assert parse_retry_after_seconds_from_message("no hint here") is None


def test_rate_limit_delay_respects_minimum_floor():
    """API often says 'try again in 120ms' while TPM is still saturated."""
    exc = Exception("Please try again in 0.12s. Rate limit reached")
    delay = res._delay_after_error(exc, 0, is_rate_limit=True)
    assert delay >= 4.0
