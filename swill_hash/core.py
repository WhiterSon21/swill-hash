"""Ядро: быстрое хеширование, параллельность, безопасность."""
from __future__ import annotations
import os
import sys
import mmap
import hmac
import fnmatch
import hashlib
import time
import secrets
import base64
import json
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
from typing import Callable, Iterable, Optional

# ---------- Константы ----------
CHUNK = 8 * 1024 * 1024
MMAP_LIMIT = 1024 * 1024 * 1024
PROCESS_THRESHOLD = 64 * 1024 * 1024
HAS_FILE_DIGEST = sys.version_info >= (3, 11)

try:
    _HAVE_FADVISE = hasattr(os, "posix_fadvise")
except AttributeError:
    _HAVE_FADVISE = False

POSIX_FADV_SEQUENTIAL = getattr(os, "POSIX_FADV_SEQUENTIAL", 2)
POSIX_FADV_NOREUSE = getattr(os, "POSIX_FADV_NOREUSE", 5)

try:
    import _hashlib
    _OPENSSL_FAST = {
        "sha256": getattr(_hashlib, "openssl_sha256", None),
        "sha512": getattr(_hashlib, "openssl_sha512", None),
        "sha1":   getattr(_hashlib, "openssl_sha1", None),
        "md5":    getattr(_hashlib, "openssl_md5", None),
    }
except ImportError:
    _OPENSSL_FAST = {}

try:
    from colorama import init as _colorama_init, Fore, Style
    _colorama_init()
    _C = {"ok": Fore.GREEN, "bad": Fore.RED, "warn": Fore.YELLOW, "reset": Style.RESET_ALL}
except ImportError:
    _C = {"ok": "\033[92m", "bad": "\033[91m", "warn": "\033[93m", "reset": "\033[0m"}

# --- Криптография для подписи (опционально) ---
try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey, Ed25519PublicKey,
    )
    from cryptography.hazmat.primitives import serialization
    _HAVE_CRYPTO = True
except ImportError:
    _HAVE_CRYPTO = False


# ---------- Безопасность путей ----------
def _safe_path(path: str, root: Optional[str] = None,
               follow_symlinks: bool = True) -> str:
    if follow_symlinks:
        real = os.path.realpath(path)
    else:
        real = os.path.abspath(path)
    if root is not None:
        real_root = os.path.realpath(root)
        if not (real == real_root or real.startswith(real_root + os.sep)):
            raise PermissionError(f"Path traversal: {path}")
    return real


def _constant_time_compare(a: str, b: str) -> bool:
    return hmac.compare_digest(a.lower().encode(), b.lower().encode())


def _fadvise_sequential(fd: int) -> None:
    if not _HAVE_FADVISE:
        return
    try:
        os.posix_fadvise(fd, 0, 0, POSIX_FADV_SEQUENTIAL)
        os.posix_fadvise(fd, 0, 0, POSIX_FADV_NOREUSE)
    except OSError:
        pass


@dataclass
class HashResult:
    path: str
    algo: str
    digest: str = ""
    size: int = -1
    elapsed: float = 0.0
    speed_bps: float = 0.0
    status: str = "—"
    expected: str = ""
    error: str = ""


# ---------- Низкоуровневые хешеры ----------
def _hash_file_openssl(path: str, algo: str) -> str:
    ctor = _OPENSSL_FAST.get(algo)
    if ctor is None:
        raise ValueError(f"OpenSSL fast path unavailable for {algo}")
    h = ctor()
    with open(path, "rb") as f:
        _fadvise_sequential(f.fileno())
        size = os.fstat(f.fileno()).st_size
        if 0 < size <= MMAP_LIMIT:
            try:
                with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
                    if hasattr(mm, "madvise"):
                        try:
                            mm.madvise(mmap.MADV_SEQUENTIAL)
                        except (AttributeError, OSError):
                            pass
                    h.update(mm)
                return h.hexdigest()
            except (OSError, ValueError):
                pass
        while True:
            chunk = f.read(CHUNK)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _hash_file_digest(path: str, algo: str) -> str:
    with open(path, "rb") as f:
        _fadvise_sequential(f.fileno())
        return hashlib.file_digest(f, algo).hexdigest()


def _hash_file_mmap(path: str, algo: str) -> str:
    h = hashlib.new(algo)
    size = os.path.getsize(path)
    if size == 0:
        return h.hexdigest()
    with open(path, "rb") as f:
        _fadvise_sequential(f.fileno())
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            if hasattr(mm, "madvise"):
                try:
                    mm.madvise(mmap.MADV_SEQUENTIAL)
                except (AttributeError, OSError):
                    pass
            h.update(mm)
    return h.hexdigest()


def _hash_file_chunked(path: str, algo: str,
                       progress: Optional[Callable[[float], None]] = None) -> str:
    h = hashlib.new(algo)
    total = os.path.getsize(path) or 1
    done = 0
    with open(path, "rb") as f:
        _fadvise_sequential(f.fileno())
        while True:
            chunk = f.read(CHUNK)
            if not chunk:
                break
            h.update(chunk)
            done += len(chunk)
            if progress:
                progress(done / total)
    return h.hexdigest()


# ---------- Точка входа одного файла ----------
def hash_file(path: str, algo: str,
              progress: Optional[Callable[[float], None]] = None,
              root: Optional[str] = None,
              follow_symlinks: bool = True) -> HashResult:
    r = HashResult(path=path, algo=algo)
    try:
        safe = _safe_path(path, root, follow_symlinks)
        r.size = os.path.getsize(safe)
    except (OSError, PermissionError) as e:
        r.status = "ERROR"
        r.error = str(e)
        return r

    if r.size == 0:
        t0 = time.perf_counter()
        try:
            r.digest = hashlib.new(algo).hexdigest()
            r.status = "OK"
        except Exception as e:
            r.status = "ERROR"
            r.error = str(e)
        r.elapsed = time.perf_counter() - t0
        return r

    t0 = time.perf_counter()
    try:
        if progress is None:
            if algo in _OPENSSL_FAST and _OPENSSL_FAST[algo]:
                try:
                    r.digest = _hash_file_openssl(safe, algo)
                except ValueError:
                    r.digest = (_hash_file_digest(safe, algo) if HAS_FILE_DIGEST
                                else _hash_file_mmap(safe, algo))
            elif HAS_FILE_DIGEST:
                r.digest = _hash_file_digest(safe, algo)
            elif r.size <= MMAP_LIMIT:
                r.digest = _hash_file_mmap(safe, algo)
            else:
                r.digest = _hash_file_chunked(safe, algo)
        else:
            r.digest = _hash_file_chunked(safe, algo, progress)
        r.status = "OK"
    except Exception as e:
        r.status = "ERROR"
        r.error = str(e)
        r.digest = f"ERROR: {e}"
    finally:
        r.elapsed = time.perf_counter() - t0
        r.speed_bps = r.size / r.elapsed if r.elapsed > 0 and r.size > 0 else 0
    return r


def _process_hash(args: tuple[str, str, Optional[str], bool]) -> HashResult:
    path, algo, root, follow = args
    return hash_file(path, algo, progress=None, root=root, follow_symlinks=follow)


def _matches_exclude(path: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(path, pat) for pat in patterns)


def filter_paths(paths: Iterable[str], root: Optional[str] = None,
                 excludes: Optional[list[str]] = None,
                 min_size: Optional[int] = None,
                 max_size: Optional[int] = None,
                 follow_symlinks: bool = True) -> list[str]:
    seen = set()
    out: list[str] = []
    for p in paths:
        try:
            safe = _safe_path(p, root, follow_symlinks)
        except PermissionError:
            continue
        if safe in seen:
            continue
        if excludes and _matches_exclude(safe, excludes):
            continue
        try:
            size = os.path.getsize(safe)
        except OSError:
            continue
        if min_size is not None and size < min_size:
            continue
        if max_size is not None and size > max_size:
            continue
        seen.add(safe)
        out.append(safe)
    return out


def hash_many(paths: Iterable[str], algo: str, workers: int = 4,
              progress: Optional[Callable[[HashResult], None]] = None,
              expected_map: Optional[dict[str, str]] = None,
              root: Optional[str] = None,
              follow_symlinks: bool = True) -> list[HashResult]:
    paths = list(paths)
    if not paths:
        return []

    small, large = [], []
    for p in paths:
        try:
            size = os.path.getsize(_safe_path(p, root, follow_symlinks))
        except (OSError, PermissionError):
            size = 0
        (small if size < PROCESS_THRESHOLD else large).append(p)

    results: list[HashResult] = []

    def _handle(r: HashResult):
        if expected_map and r.path in expected_map:
            r.expected = expected_map[r.path].lower()
            if r.status == "OK":
                r.status = "OK" if _constant_time_compare(r.digest, r.expected) else "MISMATCH"
        results.append(r)
        if progress:
            progress(r)

    if small:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(hash_file, p, algo, None, root, follow_symlinks): p
                    for p in small}
            for f in as_completed(futs):
                _handle(f.result())

    if large:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(_process_hash, (p, algo, root, follow_symlinks)): p
                    for p in large}
            for f in as_completed(futs):
                _handle(f.result())

    order = {p: i for i, p in enumerate(paths)}
    results.sort(key=lambda r: order.get(r.path, 0))
    return results


# ---------- sums-файлы ----------
def parse_sums_file(path: str) -> dict[str, str]:
    expected: dict[str, str] = {}
    base = os.path.dirname(os.path.abspath(path))
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.rstrip("\n")
                if not line or line.startswith("#"):
                    continue
                m = line.split("  ", 1)
                if len(m) != 2:
                    m = line.split(" ", 1)
                if len(m) != 2:
                    continue
                digest, fname = m[0].strip(), m[1].strip().lstrip("*\\")
                if not fname:
                    continue
                try:
                    full = _safe_path(
                        fname if os.path.isabs(fname) else os.path.join(base, fname),
                        root=base,
                    )
                except PermissionError:
                    continue
                expected[os.path.normpath(full)] = digest.lower()
    except OSError as e:
        raise RuntimeError(f"Cannot read {path}: {e}") from e
    return expected


def write_sums_file(path: str, results: Iterable[HashResult]) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if not os.path.isdir(parent):
        raise FileNotFoundError(f"Directory does not exist: {parent}")
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            for r in results:
                if r.status in ("OK", "MISMATCH") and r.digest:
                    f.write(f"{r.digest}  {r.path}\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


# ============================================================
# ПОДПИСЬ РЕЗУЛЬТАТОВ — Ed25519 (если cryptography) или HMAC
# ============================================================
def _payload(results: Iterable[HashResult]) -> bytes:
    return b"".join(
        f"{r.path}|{r.algo}|{r.digest}|{r.status}\n".encode()
        for r in results
    )


def generate_keypair(out_priv: str, out_pub: str) -> tuple[str, str]:
    """Ed25519: приватный + публичный ключ в PEM. Требует cryptography."""
    if not _HAVE_CRYPTO:
        raise RuntimeError(
            "Установите cryptography: pip install cryptography"
        )
    priv = Ed25519PrivateKey.generate()
    priv_pem = priv.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    pub_pem = priv.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    with open(out_priv, "wb") as f:
        f.write(priv_pem)
    with open(out_pub, "wb") as f:
        f.write(pub_pem)
    try:
        os.chmod(out_priv, 0o600)
    except OSError:
        pass
    return out_priv, out_pub


def sign_results(results: Iterable[HashResult],
                 private_key_path: Optional[str] = None) -> dict:
    """
    Настоящая подпись:
      - Если cryptography + private_key_path → Ed25519 (асимметрично, безопасно).
      - Иначе → HMAC-SHA256 с ключом из env SWILL_HMAC_KEY (симметрично).
    В обоих случаях результат — dict с полями signature + scheme.
    """
    results = list(results)
    payload = _payload(results)

    if _HAVE_CRYPTO and private_key_path:
        with open(private_key_path, "rb") as f:
            priv = serialization.load_pem_private_key(f.read(), password=None)
        if not isinstance(priv, Ed25519PrivateKey):
            raise TypeError("Private key is not Ed25519")
        sig = priv.sign(payload)
        return {
            "scheme": "ed25519",
            "signature": base64.b64encode(sig).decode(),
            "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }

    # HMAC fallback: ключ ОБЯЗАТЕЛЬНО из env, не рядом с файлом
    env_key = os.environ.get("SWILL_HMAC_KEY")
    if not env_key:
        raise RuntimeError(
            "Для HMAC-подписи установите SWILL_HMAC_KEY в окружение "
            "(экспорт/переменная, НЕ файл рядом с подписью). "
            "Либо используйте --key с Ed25519: "
            "swill-hash keygen key.priv key.pub"
        )
    key = env_key.encode()
    mac = hmac.new(key, payload, hashlib.sha256).hexdigest()
    return {
        "scheme": "hmac-sha256",
        "signature": mac,
        "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def verify_results(results: Iterable[HashResult],
                   sig_data: dict,
                   public_key_path: Optional[str] = None) -> bool:
    """Проверка подписи. Ed25519 при наличии, иначе HMAC через env."""
    results = list(results)
    payload = _payload(results)
    scheme = sig_data.get("scheme")

    if scheme == "ed25519":
        if not _HAVE_CRYPTO:
            raise RuntimeError("Нужен cryptography для проверки Ed25519")
        if not public_key_path:
            raise ValueError("Укажите публичный ключ (--pub)")
        with open(public_key_path, "rb") as f:
            pub = serialization.load_pem_public_key(f.read())
        if not isinstance(pub, Ed25519PublicKey):
            raise TypeError("Public key is not Ed25519")
        try:
            pub.verify(base64.b64decode(sig_data["signature"]), payload)
            return True
        except Exception:
            return False

    if scheme == "hmac-sha256":
        env_key = os.environ.get("SWILL_HMAC_KEY")
        if not env_key:
            raise RuntimeError("Установите SWILL_HMAC_KEY для проверки HMAC")
        expected = hmac.new(env_key.encode(), payload, hashlib.sha256).hexdigest()
        return _constant_time_compare(expected, sig_data["signature"])

    raise ValueError(f"Unknown scheme: {scheme}")


def load_sig(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_sig(path: str, sig_data: dict) -> None:
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(sig_data, f, indent=2)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


# ---------- Утилиты ----------
def colored(text: str, kind: str) -> str:
    return f"{_C.get(kind, '')}{text}{_C['reset']}"