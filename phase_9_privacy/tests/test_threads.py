from amc_nl_privacy.threads import is_valid_thread_id, new_thread_id


def test_thread_uuid_roundtrip():
    tid = new_thread_id()
    assert is_valid_thread_id(tid)


def test_invalid_thread():
    assert is_valid_thread_id("") is False
    assert is_valid_thread_id("not-a-uuid") is False
