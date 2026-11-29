"""Генерация файлов интеграции с ОС."""
import os

WIN_REG = r"""Windows Registry Editor Version 5.00

[HKEY_CLASSES_ROOT\*\shell\SwillHash]
@="SWILL Hash Verifier v{ver} by {author}"
"Icon"="{exe},0"

[HKEY_CLASSES_ROOT\*\shell\SwillHash\command]
@="\"{exe}\" gui \"%1\""

[HKEY_CLASSES_ROOT\Directory\shell\SwillHash]
@="SWILL: проверить папку"
"Icon"="{exe},0"

[HKEY_CLASSES_ROOT\Directory\shell\SwillHash\command]
@="\"{exe}\" gui \"%1\""
"""

LINUX_DESKTOP = """[Desktop Entry]
Type=Application
Name=SWILL Hash Verifier
Comment=Проверка контрольных сумм (v{ver} by {author})
Exec=swill-hash gui %F
Icon=utilities-terminal
Terminal=false
Categories=Utility;Security;
MimeType=application/octet-stream;
"""


def write_windows_reg(out_path: str, exe_path: str,
                     ver: str = "1.0.0", author: str = "WhiterSon21") -> str:
    with open(out_path, "w", encoding="utf-16") as f:
        f.write(WIN_REG.format(exe=exe_path, ver=ver, author=author))
    return out_path


def write_linux_desktop(out_dir: str = "~/.local/share/applications",
                        ver: str = "1.0.0", author: str = "WhiterSon21") -> str:
    d = os.path.expanduser(out_dir)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "swill-hash.desktop")
    with open(p, "w", encoding="utf-8") as f:
        f.write(LINUX_DESKTOP.format(ver=ver, author=author))
    os.chmod(p, 0o755)
    return p