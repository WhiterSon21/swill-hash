import os
import sys
from swill_hash.core import hash_file, sign_results, save_sig

def main():
    # Ищем все файлы в папке dist, которые создал PyInstaller
    dist_dir = "dist"
    if not os.path.exists(dist_dir):
        print("Папка dist не найдена. Сборка не удалась?")
        sys.exit(1)

    files_to_sign = []
    for f in os.listdir(dist_dir):
        # Игнорируем служебные файлы и архивы, подписываем только бинарники
        if os.path.isfile(os.path.join(dist_dir, f)) and not f.endswith(('.sha256', '.sig.json', '.zip')):
            files_to_sign.append(os.path.join(dist_dir, f))

    if not files_to_sign:
        print("Нет файлов для подписи.")
        sys.exit(0)

    # Хешируем все бинарники
    print(f"Хеширование {len(files_to_sign)} файлов...")
    results = [hash_file(f, "sha256") for f in files_to_sign]

    # Подписываем результаты
    print("Подписание...")
    key_path = "my.priv"
    if not os.path.exists(key_path):
        print(f"Ошибка: ключ {key_path} не найден!")
        sys.exit(1)

    sig = sign_results(results, private_key_path=key_path)

    # Сохраняем хеши и подпись в папку dist
    sums_path = os.path.join(dist_dir, "checksums.sha256")
    with open(sums_path, "w", encoding="utf-8") as f:
        for r in results:
            f.write(f"{r.digest}  {os.path.basename(r.path)}\n")
    
    sig_path = sums_path + ".sig.json"
    save_sig(sig_path, sig)

    print(f"Успешно подписано! Созданы файлы:")
    print(f"  - {sums_path}")
    print(f"  - {sig_path}")

if __name__ == "__main__":
    main()