import hashlib
import pytest
from swill_hash.cli import main


@pytest.fixture
def sample(tmp_path):
    p = tmp_path / "hello.txt"
    p.write_bytes(b"hello swill cli")
    return str(p)


def test_cli_hash_prints_digest(sample, capsys):
    rc = main(["hash", sample, "-q"])
    assert rc == 0
    out = capsys.readouterr().out
    expected = hashlib.sha256(b"hello swill cli").hexdigest()
    # Ищем хеш в выводе, игнорируя префиксы статуса
    assert expected in out


def test_cli_hash_writes_sums(sample, tmp_path):
    sums = tmp_path / "out.sha256"
    rc = main(["hash", sample, "-o", str(sums), "-q"])
    assert rc == 0
    assert sums.exists()
    assert hashlib.sha256(b"hello swill cli").hexdigest() in sums.read_text()


def test_cli_check_ok(sample, tmp_path):
    sums = tmp_path / "out.sha256"
    main(["hash", sample, "-o", str(sums), "-q"])
    rc = main(["check", str(sums)])
    assert rc == 0


def test_cli_check_mismatch(sample, tmp_path):
    sums = tmp_path / "bad.sha256"
    sums.write_text(f"{'0' * 64}  {sample}\n")
    rc = main(["check", str(sums)])
    assert rc == 1


def test_cli_selftest():
    assert main(["selftest"]) == 0


def test_cli_no_files(tmp_path):
    rc = main(["hash", str(tmp_path / "nope.txt"), "-q"])
    assert rc == 2
