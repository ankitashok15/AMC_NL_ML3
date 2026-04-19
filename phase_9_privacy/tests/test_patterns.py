from amc_nl_privacy.patterns import detect_sensitive_codes


def test_detects_pan():
    assert "pan_like" in detect_sensitive_codes("PAN ABCDE1234F ok")


def test_detects_phone():
    assert "phone_like" in detect_sensitive_codes("Call +919876543210")


def test_detects_email():
    assert "email_like" in detect_sensitive_codes("reach me at a@b.co")


def test_clean_query():
    assert detect_sensitive_codes("What is expense ratio for HDFC Mid Cap?") == []
