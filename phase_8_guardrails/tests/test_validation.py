"""§8 validation rules."""

from amc_nl_guardrails.validation import validate_reply, urls_in_body


def test_footer_requires_parseable_date():
    w = validate_reply(
        "One. Two. Three.",
        "https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
        footer_line="Last updated from sources: not-a-date",
    )
    assert "footer_date_unparseable" in w


def test_multiple_urls_in_body():
    body = "See https://a.com and https://b.com."
    w = validate_reply(
        body,
        "https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth",
        footer_line="Last updated from sources: 2026-01-01",
    )
    assert "multiple_urls_in_body" in w


def test_urls_in_body_helper():
    assert len(urls_in_body("https://groww.in/x and https://y.com")) == 2
