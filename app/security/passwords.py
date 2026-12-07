from pwdlib import PasswordHash

password_hasher = PasswordHash.recommended()

DUMMY_HASH = password_hasher.hash("unused-password-for-verification")


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(
    password: str,
    encoded_password: str,
) -> bool:
    return password_hasher.verify(
        password,
        encoded_password,
    )
