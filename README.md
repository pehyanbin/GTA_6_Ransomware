# GTA_6_Ransomware <br>
# Ransomware Simulation — Encryptor & Recovery Tool

> ⚠️ **EDUCATIONAL USE ONLY — DO NOT DEPLOY**
>
> This project was developed as part of a **malware analysis course** to study the mechanics of ransomware at the code level. It is intentionally written to be **inspectable, reversible, and non-deployable against real systems**. Do not run it on any machine other than an isolated lab VM or a disposable sandbox populated with test data.
>
> Running this code against systems or data you do not own or have explicit authorization to modify is **illegal** in most jurisdictions and violates the intent of this project. The author assumes **no liability** for misuse.

---

## Table of Contents

1. [Overview](#overview)
2. [Educational Objectives](#educational-objectives)
3. [Features](#features)
4. [Cryptographic Design](#cryptographic-design)
5. [File Format](#file-format)
6. [Project Structure](#project-structure)
7. [Requirements](#requirements)
8. [Usage](#usage)
   - [Encryptor (`encryptor_v2.py`)](#encryptor-encryptor_v2py)
   - [Recovery (`recover.py`)](#recovery-recoverpy)
9. [Runtime Behavior](#runtime-behavior)
10. [Analysis Notes & Weaknesses](#analysis-notes--weaknesses)
11. [Safety & Lab Setup](#safety--lab-setup)
12. [Limitations](#limitations)
13. [Ethical Statement](#ethical-statement)
14. [References](#references)

---

## Overview

This repository contains two Python tools that together simulate a **complete, self-reversible ransomware flow**:

| Script | Role |
|--------|------|
| `encryptor_v2.py` | Multi-threaded / multi-process file encryptor. Walks user folders, encrypts files with AES-256-GCM, optionally deletes originals, and drops a ransom note on the Desktop. |
| `recover.py` | One-shot decryptor that reverses the encryption using the same password and removes the ransom note. |

The purpose is **not to produce a functional ransomware**, but to **dissect the anatomy of one** — showing how encryption, key derivation, worker parallelism, dependency bootstrapping, and anti-forensic file deletion combine into a realistic attack flow, and — importantly — **how trivial those attacks become when the key material is local**.

---

## Educational Objectives

By reading and running this project, students should be able to:

- Explain the role of **symmetric vs. asymmetric cryptography** in real ransomware (and where this project intentionally falls short).
- Recognize how **AES-GCM authenticated encryption** protects file integrity.
- Understand **key derivation (PBKDF2)** and the purpose of per-file salts and nonces.
- Observe how **parallelism** (threads/processes), **batching**, and **dependency auto-installation** are used to maximize throughput and reliability in an attacker's toolchain.
- Identify **anti-forensic behaviors** (original file deletion, console hiding, ransom note drops) and what forensic artifacts each leaves behind.
- Reverse-engineer a file format and write a **corresponding decryptor** — a core skill in DFIR work.

---

## Features

**Encryptor (`encryptor_v2.py`)**

- AES-256-GCM authenticated encryption
- PBKDF2-HMAC-SHA256 key derivation with **480,000 iterations** and a **per-file salt**
- Per-file random **12-byte nonce**
- Custom, self-describing binary file format (magic + version header)
- Recursive traversal of multiple user directories (`Downloads`, `Documents`, `Desktop`, `OneDrive`, `Pictures`, `Videos`)
- Threaded **or** multiprocess worker pool with configurable batch size (`CHUNK_SIZE = 32`)
- Optional **secure-ish deletion** of originals (`--delete`)
- **Automatic pip installation** of missing dependencies (`cryptography`) — mirrors how real malware bundles its runtime
- Console window **hidden** on Windows (`ShowWindow(hwnd, 0)`)
- Ransom note written to `~/Desktop/README.txt`
- Skips files already ending in `.enc` to avoid double encryption
- Graceful `KeyboardInterrupt` handling with task cancellation

**Recovery (`recover.py`)**

- Reverses the exact file format produced by the encryptor
- Walks the same hardcoded `TARGET_FOLDERS`
- Restores each `.enc` file to its original path
- Removes the ransom note from the Desktop
- Emits a per-folder and final summary (`X decrypted, Y failed`)

---

## Cryptographic Design

| Parameter | Value |
|-----------|-------|
| Cipher | **AES-256-GCM** (`cryptography.hazmat.primitives.ciphers.aead.AESGCM`) |
| Key length | 256 bits (32 bytes) |
| Nonce length | 96 bits (12 bytes) — recommended for GCM |
| KDF | **PBKDF2-HMAC-SHA256** |
| KDF iterations | 480,000 |
| Salt length | 128 bits (16 bytes), **unique per file** |
| Auth tag | 128-bit GCM tag (appended by `AESGCM.encrypt`) |

**Key derivation**

```
key = PBKDF2-HMAC-SHA256(password = "G24k34932_^&@jd",
                         salt     = <16 random bytes>,
                         iterations = 480_000,
                         length   = 32)
```

Each file gets a fresh salt and nonce, so **ciphertext for identical plaintext differs** across files. This is exactly the property we want to teach — and it's why the recovery tool must read the header rather than assume a fixed key.

---

## File Format

Every encrypted file has the following layout:

```
┌────────┬─────────┬──────────┬───────────┬───────────────────────────────┐
│ MAGIC  │ VERSION │  SALT    │  NONCE    │  CIPHERTEXT ‖ GCM TAG         │
│ 4 bytes│ 1 byte  │ 16 bytes │ 12 bytes  │  (variable length)            │
│ "ENCF" │ 0x01    │ random   │ random    │  AES-256-GCM output           │
└────────┴─────────┴──────────┴───────────┴───────────────────────────────┘
```

- **MAGIC** — `b"ENCF"` (a deliberate, findable signature for forensic carving)
- **VERSION** — `b"\x01"` (supports future format changes)
- **SALT** — random per file
- **NONCE** — random per file
- **CIPHERTEXT ‖ TAG** — output of `AESGCM.encrypt(nonce, plaintext, None)`

The original file is renamed with a `.enc` suffix appended to its existing extension (e.g., `report.pdf` → `report.pdf.enc`).

---

## Project Structure

```
.
├── GTA6_PC_port.exe    # Encryptor / attacker-side payload
├── Recovery.exe         # Decryptor / incident-response recovery script
└── README.md
```

---

## Requirements

- **Python 3.9+**
- [`cryptography`](https://cryptography.io/) — the encryptor will attempt to auto-install it if missing; `recover.py` assumes it is already present.

```bash
pip install cryptography
```

> ⚠️ The encryptor's auto-install routine tries several `pip` fallbacks, including `--break-system-packages`. In a lab environment, prefer installing `cryptography` **before** running the encryptor so the auto-install path is not exercised.

---

## Usage

### Encryptor (`encryptor_v2.py`)

**Hardcoded mode** — no arguments, uses `TARGET_FOLDERS` and `PASSWORD` from the source and hides the console on Windows:

```bash
python encryptor_v2.py
```

**CLI mode** — explicit folder and password, no console hiding:

```bash
python encryptor_v2.py <folder> <password> [--delete] [--workers N] [--mode thread|process]
```

| Flag | Description |
|------|-------------|
| `folder` | Root folder to encrypt recursively |
| `password` | Encryption password |
| `--delete` | Delete originals after successful encryption |
| `--workers N` | Number of worker threads/processes (default: `os.cpu_count()`) |
| `--mode {thread,process}` | Backend (default: `thread`) |

**Example — safe, contained test:**

```bash
# Create a sandbox
mkdir -p ~/ransom_lab/victim && \
  for i in $(seq 1 20); do echo "file $i contents" > ~/ransom_lab/victim/file_$i.txt; done

# Encrypt (keep originals for comparison)
python encryptor_v2.py ~/ransom_lab/victim "test-password" --workers 4 --mode thread
```

**Example — full behavior (deletes originals, drops note):**

```bash
python encryptor_v2.py ~/ransom_lab/victim "test-password" --delete
```

### Recovery (`recover.py`)

`recover.py` has `PASSWORD` and `TARGET_FOLDERS` hardcoded to match the encryptor's **hardcoded mode**. To recover a folder you encrypted via CLI with a different password, edit the constants at the top of the file to match.

```bash
python recover.py
```

It will:

1. Walk each target folder for `*.enc` files.
2. Validate magic/version and decrypt.
3. Restore the original filename (strip `.enc`).
4. Delete the `.enc` file.
5. Remove `~/Desktop/README.txt` if present.

---

## Runtime Behavior

A typical hardcoded-mode run performs the following steps:

1. **`hide_console()`** — on Windows, hides the terminal window.
2. **`ensure_dependencies()`** — imports `cryptography`, attempts to install it via `pip` if missing (with several fallbacks: `--user`, `--break-system-packages`).
3. **Target discovery** — expands `~` in each `TARGET_FOLDERS` entry, skips missing/non-directory paths.
4. **Parallel encryption** — files are chunked into batches of 32 and dispatched to a `ThreadPoolExecutor` or `ProcessPoolExecutor`. Each batch:
   - Skips `.enc` files.
   - Generates salt + nonce, derives a key, encrypts, writes `<name>.enc`.
   - Optionally unlinks the original.
5. **Ransom note** — writes `README.txt` to `~/Desktop` with a Bitcoin wallet placeholder and a CTF-style flag.
6. **Summary** — prints `X encrypted, Y skipped, Z failed` per folder and overall.

---

## Analysis Notes & Weaknesses

Real ransomware typically uses **hybrid encryption**: a randomly generated per-victim symmetric key is wrapped with an attacker-held **RSA/ECC public key**, and only the wrapped key is exfiltrated. The victim cannot decrypt without paying.

This project **deliberately does not do that**. The following weaknesses are educational, not bugs:

1. **Single hardcoded password.** Recoverable directly from the script — no key exchange, no exfiltration, no per-victim secret. This is the single biggest weakness and the first thing an analyst looks for.
2. **No key exfiltration channel.** Even if the password were randomly generated at runtime, without a C2 channel the attacker would lose the key — making the attack irreversibly destructive.
3. **No asymmetric key wrapping.** Anyone holding the script can decrypt everything.
4. **Predictable `.enc` extension and `"ENCF"` magic.** Trivial to detect and carve, and trivially reversible.
5. **Whole-file in-memory processing** (`read_bytes()` / `write_bytes()`). Large files (videos, disk images) will cause high memory pressure and may fail — a common limitation real ransomware addresses with chunked I/O.
6. **No persistence, no privilege escalation, no network activity.** The payload is purely local and one-shot.

### Recommended exercises for students

- Add per-victim random keys and **RSA-wrapped key exchange** to see how much harder recovery becomes.
- Trace **what forensic artifacts remain** after a `--delete` run (USN journal, `$MFT` timestamps, file signatures of the encrypted files themselves, the ransom note, process execution telemetry).
- **Carve** decrypted content from the `.enc` container by reconstructing the header — practice with `binwalk` or a custom parser.
- Detect the process via **Sysmon Event ID 11** (file create), **EID 1** (process create), and command-line arguments.

---

## Safety & Lab Setup

Before running either script, **isolate the environment**:

- Use a **disposable virtual machine** (VirtualBox / VMware / Hyper-V snapshot).
- Create a dedicated **test user account** whose home directory contains only synthetic files.
- **Never** run the hardcoded mode while your real `~/Documents`, `~/Downloads`, etc. are reachable — the hardcoded paths will encrypt **everything** in those folders.
- Take a **VM snapshot** before each run so you can roll back without using `recover.py` (which is itself part of the exercise).
- Disable shared folders and network bridging on the VM.
- Do **not** copy the compiled/script payload to any host outside the lab.

---

## Limitations

- Only files reachable from the configured folders are touched; system files, other user profiles, and network shares are out of scope.
- Whole-file loading means very large files may exhaust RAM.
- `recover.py` uses a **hardcoded** password and target list — it will not decrypt files you encrypted via CLI with a different password unless you edit the constants.
- **No cross-platform console-hiding**; `hide_console()` is a no-op on non-Windows.
- The `.enc` extension is appended to the original name (`.pdf.enc`), which most real ransomware avoids in favor of a uniform extension.

---

## Ethical Statement

This code was written **solely** to satisfy an academic malware-analysis assignment. Its purpose is defensive: to help students, analysts, and incident responders **recognize, reverse-engineer, and recover from** ransomware. The author does **not** endorse, support, or take responsibility for any use of this code outside a controlled educational environment.

If you are reading this and considering deploying it: **don't**. Ransomware attacks cause real harm — financial loss, destroyed personal data, and in healthcare or infrastructure contexts, loss of life. Study it in a lab, then go build defenses.

---

## References

- NIST SP 800-38D — *Recommendation for Block Cipher Modes of Operation: Galois/Counter Mode (GCM) and GMAC*
- RFC 8018 — *PKCS #5: Password-Based Cryptography Specification v2.1* (PBKDF2)
- [Python `cryptography` documentation — AES-GCM](https://cryptography.io/en/latest/hazmat/primitives/aead/)
- *The No More Ransom Project* — https://www.nomoreransom.org/
- MITRE ATT&CK — [T1486: Data Encrypted for Impact](https://attack.mitre.org/techniques/T1486/)
- MITRE ATT&CK — [T1490: Inhibit System Recovery](https://attack.mitre.org/techniques/T1490/)

---

*Course project — malware analysis. Use responsibly, in a lab, with test data.*
