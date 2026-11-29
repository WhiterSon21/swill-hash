import os
from swill_hash.integrations import write_windows_reg, write_linux_desktop


def test_write_windows_reg(tmp_path):
    out = tmp_path / "ctx.reg"
    write_windows_reg(str(out), r"C:\Tools\swill-hash.exe", "1.0.0", "WhiterSon21")
    text = out.read_text(encoding="utf-16")
    assert "SwillHash" in text
    assert r"C:\Tools\swill-hash.exe" in text
    assert "WhiterSon21" in text


def test_write_linux_desktop(tmp_path):
    p = write_linux_desktop(out_dir=str(tmp_path), ver="1.0.0", author="WhiterSon21")
    assert os.path.exists(p)
    text = open(p, encoding="utf-8").read()
    assert "[Desktop Entry]" in text
    assert "swill-hash gui" in text
    assert "WhiterSon21" in text
    assert os.access(p, os.X_OK)