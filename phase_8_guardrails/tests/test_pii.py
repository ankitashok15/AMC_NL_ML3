from amc_nl_guardrails.pii import scan_for_pii_patterns, strip_sensitive_patterns


def test_scan_pan_like():
    assert "possible_pan_like" in scan_for_pii_patterns("My PAN is ABCDE1234F here.")


def test_strip():
    t = strip_sensitive_patterns("Call +919876543210")
    assert "redacted" in t
