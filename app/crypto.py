"""Шифрование хранимых данных (Fernet: AES-128-CBC + HMAC-SHA256).

Ключ берётся из переменной DATA_ENCRYPTION_KEY (ключ Fernet); если её нет,
он выводится из SECRET_KEY приложения. Зашифрованные поля хранятся в БД и
попадают в резервные копии только в виде шифртекста.
"""
import base64
import hashlib
import os

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.types import Text, TypeDecorator

PREFIX = "enc:"


def _fernet() -> Fernet:
    key = os.environ.get("DATA_ENCRYPTION_KEY")
    if not key:
        secret = os.environ.get("SECRET_KEY", "kursovaya-data-governance-secret")
        key = base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest()).decode()
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt(value: str) -> str:
    return PREFIX + _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt(value: str) -> str:
    if not value.startswith(PREFIX):
        return value  # значение, записанное до включения шифрования
    try:
        return _fernet().decrypt(value[len(PREFIX):].encode("ascii")).decode("utf-8")
    except InvalidToken:
        return "[данные нельзя расшифровать: неверный ключ]"


def encrypt_bytes(data: bytes) -> bytes:
    return _fernet().encrypt(data)


def decrypt_bytes(data: bytes) -> bytes:
    return _fernet().decrypt(data)


class EncryptedText(TypeDecorator):
    """Текстовое поле, прозрачно шифруемое при записи в БД."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return encrypt(value) if value else value

    def process_result_value(self, value, dialect):
        return decrypt(value) if value else value
