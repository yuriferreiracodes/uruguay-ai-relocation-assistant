from app.auth.passwords import hash_password, needs_rehash, verify_password


def test_hash_is_not_the_password_and_verifies() -> None:
    hashed = hash_password("correct horse battery")
    assert "correct horse" not in hashed
    assert hashed.startswith("$argon2id$")
    assert verify_password(hashed, "correct horse battery")


def test_wrong_password_and_garbage_hash_do_not_verify() -> None:
    hashed = hash_password("correct horse battery")
    assert not verify_password(hashed, "wrong")
    assert not verify_password("not-a-hash", "correct horse battery")


def test_same_password_gets_a_different_salt() -> None:
    assert hash_password("same password 123") != hash_password("same password 123")


def test_fresh_hash_does_not_need_rehash() -> None:
    assert not needs_rehash(hash_password("correct horse battery"))
