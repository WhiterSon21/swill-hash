# SWILL Hash Verifier v1.0.0

Быстрый кроссплатформенный хеш-верификатор: **CLI + GUI**. MD5, SHA-1/2/3, BLAKE2, проверка по `sha256sum`-файлам, параллелизм.

**Автор:** [WhiterSon21](https://github.com/WhiterSon21)
**Дата:** 28.11.2026
**Лицензия:** MIT

## Установка

```bash
pip install swill-hash
# с Qt-интерфейсом:
pip install "swill-hash[qt]"
```

## CLI

```bash
swill-hash hash file.iso dir/ -a sha256 -j 8
swill-hash hash dir/ -o checksums.sha256
swill-hash check checksums.sha256
swill-hash selftest
swill-hash --version
```

## GUI

```bash
swill-hash gui
# или
swill-hash-gui
```

## Возможности

- Алгоритмы: MD5, SHA-1, SHA-224/256/384/512, SHA3, BLAKE2b/2s + всё из `hashlib.algorithms_available`
- `hashlib.file_digest()` на Python 3.11+ (C-скорость), fallback на mmap/chunked
- Параллельное хеширование (`ThreadPoolExecutor`)
- Проверка по `sha256sum`-совместимым файлам
- Экспорт CSV / sums
- Тёмная/светлая тема (Tk), нативный вид (Qt)
- Генерация интеграций с ОС: `.reg` (Windows), `.desktop` (Linux)

## Разработка

```bash
git clone https://github.com/WhiterSon21/swill-hash
cd swill-hash
pip install -e ".[dev]"
pytest -q
```