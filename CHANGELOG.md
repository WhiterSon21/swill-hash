# Changelog

## 1.0.0 — 2026-11-28
- Первый публичный релиз
- Автор: WhiterSon21
- Ядро: `hashlib.file_digest()` + mmap/chunked fallback
- Параллельное хеширование (`ThreadPoolExecutor`)
- CLI: `hash`, `check`, `selftest`, `gui`
- Qt GUI (PySide6) с fallback на Tkinter
- Генерация интеграций: `.reg` (Windows), `.desktop` (Linux)
- Тесты core + CLI + integrations
- CI: тесты на 3 версиях Python, сборка на 3 ОС