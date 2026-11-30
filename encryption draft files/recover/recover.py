#!/usr/bin/env python3
"""One-shot recovery for files encrypted by encryptor_v2.py.

Format: MAGIC(4) ‖ VERSION(1) ‖ SALT(16) ‖ NONCE(12) ‖ AESGCM(ct‖tag)
        key = PBKDF2-HMAC-SHA256(password, salt, 480000, 32)
"""

import sys
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

# ---- copied from encryptor_v2.py ----
PASSWORD = "G24k34932_^&@jd"
TARGET_FOLDERS = [
    r"~/Downloads", r"~/Documents", r"~/Desktop",
    r"~/OneDrive",  r"~/Pictures",  r"~/Videos",
]
# ------------------------------------

SALT_SIZE, NONCE_SIZE, KEY_SIZE = 16, 12, 32
KDF_ITERATIONS = 480_000
MAGIC, VERSION, ENC_EXT = b"ENCF", b"\x01", ".enc"


def derive_key(password: str, salt: bytes) -> bytes:
    return PBKDF2HMAC(
        algorithm=hashes.SHA256(), length=KEY_SIZE,
        salt=salt, iterations=KDF_ITERATIONS,
    ).derive(password.encode("utf-8"))


def decrypt_file(path: Path, delete_original: bool = True) -> Path:
    data = path.read_bytes()
    if data[:4] != MAGIC:
        raise ValueError("bad magic")
    if data[4:5] != VERSION:
        raise ValueError("bad version")
    salt  = data[5:21]
    nonce = data[21:33]
    ct    = data[33:]
    pt = AESGCM(derive_key(PASSWORD, salt)).decrypt(nonce, ct, None)

    out = path.with_suffix("")
    out.write_bytes(pt)
    if delete_original:
        path.unlink()
    return out


def main() -> int:
    ok = err = 0
    for raw in TARGET_FOLDERS:
        folder = Path(raw).expanduser()
        if not folder.is_dir():
            print(f"[skip] {folder} (not present)")
            continue
        files = [p for p in folder.rglob(f"*{ENC_EXT}") if p.is_file()]
        if not files:
            print(f"[skip] {folder} (no .enc files)")
            continue
        print(f"\n>>> {folder}  ({len(files)} file(s))")
        for f in files:
            try:
                out = decrypt_file(f)
                print(f"  [dec] {f.name} -> {out.name}")
                ok += 1
            except Exception as exc:
                print(f"  [err] {f.name}: {type(exc).__name__}: {exc}")
                err += 1

    note = Path("~/Desktop/README.txt").expanduser()
    if note.is_file():
        note.unlink()
        print(f"\n[cleanup] removed ransom note: {note}")

    print(f"\n=== {ok} decrypted, {err} failed ===")
    return 0 if err == 0 else 1


if __name__ == "__main__":
    sys.exit(main())