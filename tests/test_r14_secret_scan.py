from eval.r14_secret_scan import env_path, matches


def test_pattern_inside_binary():
    sample = b"AIza" + b"aB0_-" * 7
    assert matches(b"\x00" + sample + b"\xff", []) == (True, False)


def test_exact_match_without_standard_prefix():
    sample = b"synthetic-local-value"
    assert matches(b"key=" + sample, [sample]) == (False, True)


def test_placeholder_and_short_values():
    assert matches(b"AIza" + b"x" * 34, [b""]) == (False, False)
    assert matches(b"GEMINI_API_KEY=example", []) == (False, False)


def test_env_paths():
    assert env_path(b".env") and env_path(b"nested/.ENV")
    assert not env_path(b".env.example")
