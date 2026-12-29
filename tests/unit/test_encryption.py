from cryptography.fernet import Fernet

from src.adapters.encryption import FernetCipher


def test_round_trip_and_changed_key():
    cipher = FernetCipher(Fernet.generate_key().decode())
    encrypted = cipher.encrypt("token")
    assert encrypted != "token"
    assert cipher.decrypt(encrypted) == "token"
    assert FernetCipher(Fernet.generate_key().decode()).decrypt(encrypted) is None
