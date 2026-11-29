import os
import hashlib
import tempfile
import pytest
from swill_hash.core import hash_file, hash_many, parse_sums_file, write_sums_file


@pytest.fixture
def tmpfile():
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(b"hello swill")
        p = f.name
    yield p
    os.unlink(p)


def test_hash_file_sha256(tmpfile):
    r = hash_file(tmpfile, "sha256")
    assert r.status == "OK"
    assert r.digest == hashlib.sha256(b"hello swill").hexdigest()


def test_hash_many_parallel(tmpfile):
    results = hash_many([tmpfile] * 3, "md5", workers=2)
    assert len(results) == 3
    assert all(r.status == "OK" for r in results)


def test_sums_roundtrip(tmpfile):
    r = hash_file(tmpfile, "sha256")
    with tempfile.NamedTemporaryFile("w", suffix=".sha256", delete=False) as f:
        sums = f.name
    write_sums_file(sums, [r])
    parsed = parse_sums_file(sums)
    assert parsed[os.path.normpath(tmpfile)] == r.digest
    os.unlink(sums)