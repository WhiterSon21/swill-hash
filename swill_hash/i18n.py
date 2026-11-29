"""Локализация: поддержка русского и английского языков."""
import os
import locale

# Глобальная переменная для хранения текущего языка
_current_lang = None

TRANSLATIONS = {
    "ru": {
        "lang_btn": "Язык:",
        "app_title": "SWILL Hash Verifier",
        "algo": "Алгоритм:",
        "threads": "Потоков:",
        "add_files": "+ Файлы",
        "add_folder": "+ Папка",
        "clear": "Очистить",
        "theme": "Тема",
        "expected": "Эталон:",
        "search": "Поиск:",
        "status": "Статус:",
        "all": "все",
        "file": "Файл",
        "size": "Размер",
        "hash": "Хеш",
        "time": "Время",
        "speed": "Скорость",
        "run": "▶ Проверить",
        "pause": "⏸ Пауза",
        "stop": "⏹ Стоп",
        "export_csv": "CSV",
        "export_sums": "Sums",
        "ready": "Готов.",
        "done": "Готово.",
        "ok_count": "OK",
        "mismatch_count": "Несовпадений",
        "error_count": "Ошибок",
        "paused": "Пауза",
        "resumed": "Продолжение…",
        "copied": "Скопировано.",
        "exported": "Экспортировано:",
        "sums_saved": "Sums:",
        "remove": "Удалить",
        "copy_hash": "Копировать хеш",
        "copy_path": "Копировать путь",
        "no_files": "Нет файлов.",
        "written": "Записано:",
        "signature": "Подпись",
        "interrupted": "Прервано.",
        "not_found": "Не найден файл:",
        "no_access": "Нет доступа:",
        "error": "Ошибка:",
    },
    "en": {
        "lang_btn": "Language:",
        "app_title": "SWILL Hash Verifier",
        "algo": "Algorithm:",
        "threads": "Threads:",
        "add_files": "+ Files",
        "add_folder": "+ Folder",
        "clear": "Clear",
        "theme": "Theme",
        "expected": "Expected:",
        "search": "Search:",
        "status": "Status:",
        "all": "all",
        "file": "File",
        "size": "Size",
        "hash": "Hash",
        "time": "Time",
        "speed": "Speed",
        "run": "▶ Start",
        "pause": "⏸ Pause",
        "stop": "⏹ Stop",
        "export_csv": "CSV",
        "export_sums": "Sums",
        "ready": "Ready.",
        "done": "Done.",
        "ok_count": "OK",
        "mismatch_count": "Mismatches",
        "error_count": "Errors",
        "paused": "Paused",
        "resumed": "Resuming…",
        "copied": "Copied.",
        "exported": "Exported:",
        "sums_saved": "Sums:",
        "remove": "Remove",
        "copy_hash": "Copy hash",
        "copy_path": "Copy path",
        "no_files": "No files.",
        "written": "Written:",
        "signature": "Signature",
        "interrupted": "Interrupted.",
        "not_found": "File not found:",
        "no_access": "Access denied:",
        "error": "Error:",
    }
}

def get_lang() -> str:
    global _current_lang
    if _current_lang:
        return _current_lang
        
    env_lang = os.environ.get("SWILL_LANG", "").lower()
    if env_lang.startswith("ru"):
        return "ru"
    if env_lang.startswith("en"):
        return "en"
    
    try:
        sys_lang = locale.getlocale()[0]
        if sys_lang and sys_lang.startswith("ru"):
            return "ru"
    except Exception:
        pass
    return "en"

def set_lang(lang: str):
    """Принудительно устанавливает язык."""
    global _current_lang
    _current_lang = lang

def t(key: str) -> str:
    lang = get_lang()
    return TRANSLATIONS.get(lang, TRANSLATIONS["en"]).get(key, key)