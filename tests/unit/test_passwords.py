from app.security.passwords import (
    hash_password,
    verify_password,
)


def test_password_is_not_stored_as_plaintext() -> None:
    password = "local-test-password"
    encoded = hash_password(password)

    assert encoded != password
    assert encoded.startswith("$argon2id$")


def test_correct_password_is_accepted() -> None:
    password = "local-test-password"
    encoded = hash_password(password)

    assert verify_password(password, encoded)


def test_incorrect_password_is_rejected() -> None:
    encoded = hash_password("local-test-password")

    assert not verify_password(
        "incorrect-password",
        encoded,
    )


def test_password_hashes_use_unique_salts() -> None:
    password = "local-test-password"

    assert hash_password(password) != hash_password(password)
