from __future__ import annotations

import os
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app


def _fernet() -> Fernet | None:
    key = str(current_app.config.get("DOCUMENT_ENCRYPTION_KEY", "")).strip()
    return Fernet(key.encode("ascii")) if key else None


def encrypt_document(data: bytes) -> bytes:
    cipher = _fernet()
    return cipher.encrypt(data) if cipher else data


def read_document(path: Path) -> bytes:
    data = path.read_bytes()
    is_encrypted = data.startswith(b"gAAAA")
    cipher = _fernet()
    if is_encrypted and cipher is None:
        raise RuntimeError("DOCUMENT_ENCRYPTION_KEY is required to read this encrypted document")
    if is_encrypted and cipher:
        try:
            return cipher.decrypt(data)
        except InvalidToken as exc:
            raise RuntimeError("Unable to decrypt stored document with configured key") from exc
    if cipher:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(cipher.encrypt(data))
        try:
            os.replace(temporary_path, path)
        finally:
            temporary_path.unlink(missing_ok=True)
    return data
