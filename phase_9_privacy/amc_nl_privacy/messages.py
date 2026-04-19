"""User-facing privacy copy."""

PRIVACY_BLOCKED_MESSAGE = (
    "For your privacy and security, please do not share PAN, Aadhaar, bank/card numbers, "
    "OTP codes, phone numbers, or email addresses in chat. Ask about HDFC scheme facts "
    "(e.g. expense ratio, loads) using the scheme name only."
)


def privacy_redacted_notice() -> str:
    return "[Some personal identifiers were removed from your message before processing.]"
