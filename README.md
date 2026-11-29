# SWILL Hash Verifier v1.0.0

[![Build](https://github.com/WhiterSon21/swill-hash/actions/workflows/build.yml/badge.svg)](https://github.com/WhiterSon21/swill-hash/actions/workflows/build.yml)
[![Python](https://img.shields.io/badge/python-3.9%20%7C%203.10%20%7C%203.11%20%7C%203.12-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**Fast cross-platform hash verifier: CLI + GUI. MD5, SHA-1/2/3, BLAKE2, sha256sum verification, parallel processing, Ed25519 signatures, EN/RU localization.**

**Author:** [WhiterSon21](https://github.com/WhiterSon21)  
**Date:** 29.11.2026  
**License:** MIT

---

<details open>
<summary>🇷🇺 Русский (Russian)</summary>

### Установка

pip install swill-hash
# С поддержкой Qt-интерфейса:
pip install "swill-hash[qt]"
# Все опциональные зависимости (drag-and-drop, watchdog, colors, crypto):
pip install "swill-hash[dnd,watch,color,sign]"

### Использование CLI

swill-hash hash file.iso dir/ -a sha256 -j 8
swill-hash hash dir/ -o checksums.sha256
swill-hash check checksums.sha256
swill-hash selftest
swill-hash speedtest --size 200
swill-hash keygen my.priv my.pub
swill-hash --version

### Использование GUI

swill-hash gui
# или
swill-hash-gui

### Возможности

- Алгоритмы: MD5, SHA-1, SHA-224/256/384/512, SHA3, BLAKE2b/2s + всё из hashlib.algorithms_available.
- hashlib.file_digest() на Python 3.11+ (C-скорость), fallback на mmap/chunked.
- Параллельное хеширование (ThreadPoolExecutor и ProcessPoolExecutor).
- Проверка по sha256sum-совместимым файлам.
- Экспорт результатов в CSV / sums.
- Подпись результатов (Ed25519) и проверка подписей.
- Двуязычный интерфейс (Русский / English).
- Тёмная/светлая тема (Tk), нативный вид (Qt).
- Генерация интеграций с ОС: .reg (Windows), .desktop (Linux).

### Языки

По умолчанию язык интерфейса определяется автоматически на основе локали вашей ОС (поддерживаются русский и английский).
Чтобы принудительно задать язык, установите переменную окружения SWILL_LANG:

# Windows (CMD)
set SWILL_LANG=en
swill-hash gui

# Windows (PowerShell)
$env:SWILL_LANG="en"
swill-hash gui

# Linux / macOS
export SWILL_LANG=en
swill-hash gui

### Разработка

git clone https://github.com/WhiterSon21/swill-hash
cd swill-hash
pip install -e ".[dev]"
pytest -q

</details>

<details>
<summary>🇬🇧 English (Английский)</summary>

### Installation

pip install swill-hash
# With Qt interface support:
pip install "swill-hash[qt]"
# All optional dependencies (drag-and-drop, watchdog, colors, crypto):
pip install "swill-hash[dnd,watch,color,sign]"

### CLI Usage

swill-hash hash file.iso dir/ -a sha256 -j 8
swill-hash hash dir/ -o checksums.sha256
swill-hash check checksums.sha256
swill-hash selftest
swill-hash speedtest --size 200
swill-hash keygen my.priv my.pub
swill-hash --version

### GUI Usage

swill-hash gui
# or
swill-hash-gui

### Features

- Algorithms: MD5, SHA-1, SHA-224/256/384/512, SHA3, BLAKE2b/2s + all from hashlib.algorithms_available.
- hashlib.file_digest() on Python 3.11+ (C-speed), fallback to mmap/chunked.
- Parallel hashing (ThreadPoolExecutor and ProcessPoolExecutor).
- Verification against sha256sum-compatible files.
- Export results to CSV / sums.
- Result signing (Ed25519) and signature verification.
- Bilingual interface (Russian / English).
- Dark/light theme (Tk), native look (Qt).
- OS integration generation: .reg (Windows), .desktop (Linux).

### Languages

By default, the interface language is detected automatically based on your OS locale (Russian and English are supported).
To force a specific language, set the SWILL_LANG environment variable:

# Windows (CMD)
set SWILL_LANG=ru
swill-hash gui

# Windows (PowerShell)
$env:SWILL_LANG="ru"
swill-hash gui

# Linux / macOS
export SWILL_LANG=ru
swill-hash gui

### Development

git clone https://github.com/WhiterSon21/swill-hash
cd swill-hash
pip install -e ".[dev]"
pytest -q

</details>