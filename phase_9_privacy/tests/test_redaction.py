from amc_nl_privacy.redaction import redact_all, redact_for_logging


def test_redact_all_masks():
    t = redact_all("PAN ABCDE1234F email a@b.co")
    assert "PAN redacted" in t
    assert "email redacted" in t


def test_redact_for_logging_respects_flag():
    assert redact_for_logging("secret a@b.co", log_user_content_allowed=True) == "secret a@b.co"
    assert "email redacted" in (redact_for_logging("secret a@b.co", log_user_content_allowed=False) or "")
