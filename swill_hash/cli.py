"""CLI: swill-hash hash|check|selftest|speedtest|keygen|gui."""
import argparse
import os
import sys
import json
import glob
import time
from . import __version__, __author__
from .core import (
    hash_file, hash_many, parse_sums_file, write_sums_file,
    sign_results, verify_results, filter_paths,
    generate_keypair, load_sig, save_sig,
    HashResult, colored, _OPENSSL_FAST, _HAVE_FADVISE, _HAVE_CRYPTO,
)


EXIT_OK = 0
EXIT_MISMATCH = 1
EXIT_USAGE = 2
EXIT_IO = 3
EXIT_INTERRUPTED = 130


def _collect(paths, excludes, follow, min_size, max_size, dry_run, root):
    raw: list[str] = []
    for p in paths:
        if os.path.isdir(p):
            for r, _, names in os.walk(p, followlinks=follow):
                raw.extend(os.path.join(r, n) for n in names)
        elif os.path.isfile(p):
            raw.append(p)
        else:
            expanded = glob.glob(p, recursive=True)
            if expanded:
                for e in expanded:
                    if os.path.isdir(e):
                        for r, _, names in os.walk(e, followlinks=follow):
                            raw.extend(os.path.join(r, n) for n in names)
                    else:
                        raw.append(e)
            else:
                print(f"skip: {p}", file=sys.stderr)
    filtered = filter_paths(raw, root=root, excludes=excludes,
                            min_size=min_size, max_size=max_size,
                            follow_symlinks=follow)
    if dry_run:
        print(f"[dry-run] Файлов после фильтрации: {len(filtered)}")
        for p in filtered:
            print(f"  {p}")
    return filtered


def _progress_printer():
    start = time.time()

    def cb(r: HashResult):
        sp = r.speed_bps / 1024 / 1024
        tag = "ok" if r.status == "OK" else "bad"
        line = f"\r{colored(r.status, tag):<8} {r.digest[:16]}… {sp:>7.1f} МБ/с {r.path[:60]}"
        sys.stderr.write(line.ljust(120))
        sys.stderr.flush()
    return cb


def cmd_hash(args) -> int:
    paths = _collect(args.paths, args.exclude or [], args.follow_symlinks,
                     args.min_size, args.max_size, args.dry_run, args.root)
    if not paths:
        print("Нет файлов.", file=sys.stderr)
        return EXIT_USAGE
    if args.dry_run:
        return EXIT_OK

    cb = None if args.quiet else _progress_printer()
    results = hash_many(paths, args.algo, workers=args.workers,
                        progress=cb, root=args.root,
                        follow_symlinks=args.follow_symlinks)
    if cb:
        sys.stderr.write("\n")

    if args.output:
        write_sums_file(args.output, results)
        print(f"Записано: {args.output}", file=sys.stderr)
    if args.sign:
        sig = sign_results(results, private_key_path=args.key)
        sig_path = (args.output or "results") + ".sig.json"
        save_sig(sig_path, sig)
        print(f"Подпись ({sig['scheme']}): {sig_path}", file=sys.stderr)

    if args.json:
        data = [{
            "file": r.path, "algo": r.algo, "hash": r.digest,
            "status": r.status, "size": r.size, "time": r.elapsed,
            "speed_bps": r.speed_bps, "error": r.error,
        } for r in results]
        print(json.dumps(data, ensure_ascii=False, indent=2))
    elif not args.quiet:
        for r in results:
            tag = "ok" if r.status == "OK" else "bad"
            print(f"{colored(r.status, tag):<8} {r.digest}  {r.path}")
    return EXIT_OK


def cmd_check(args) -> int:
    try:
        sums = parse_sums_file(args.sums_file)
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return EXIT_IO
    if not sums:
        print("Файл sums пуст или не распознан.", file=sys.stderr)
        return EXIT_USAGE

    paths = list(sums.keys())
    cb = None if args.quiet else _progress_printer()
    results = hash_many(paths, args.algo, workers=args.workers,
                        progress=cb, expected_map=sums,
                        root=args.root, follow_symlinks=args.follow_symlinks)
    if cb:
        sys.stderr.write("\n")

    ok = sum(1 for r in results if r.status == "OK")
    bad = sum(1 for r in results if r.status == "MISMATCH")
    err = sum(1 for r in results if r.status == "ERROR")
    for r in results:
        if r.status != "OK":
            print(f"{colored(r.status, 'bad')}: {r.path}", file=sys.stderr)

    summary = f"OK: {ok} | Несовпадений: {bad} | Ошибок: {err}"
    print(colored(summary, "ok" if bad == 0 and err == 0 else "warn"))

    # Проверка подписи, если запрошена
    if args.verify_sig:
        sig_path = args.sums_file + ".sig.json"
        if not os.path.isfile(sig_path):
            print(f"Подпись не найдена: {sig_path}", file=sys.stderr)
            return EXIT_IO
        sig_data = load_sig(sig_path)
        try:
            valid = verify_results(results, sig_data, public_key_path=args.pub)
        except Exception as e:
            print(f"Ошибка проверки подписи: {e}", file=sys.stderr)
            return EXIT_IO
        if valid:
            print(colored("Подпись: ВЕРНА", "ok"))
        else:
            print(colored("Подпись: ПОДДЕЛАНА", "bad"))
            return EXIT_MISMATCH

    return EXIT_OK if bad == 0 and err == 0 else EXIT_MISMATCH


def cmd_selftest(args) -> int:
    import tempfile, hashlib
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(b"SWILL self-test payload")
        tmp = f.name
    try:
        r = hash_file(tmp, "sha256")
        assert r.status == "OK", r.error
        assert r.digest == hashlib.sha256(b"SWILL self-test payload").hexdigest()
        print(colored(
            f"selftest: OK | openssl_fast={bool(_OPENSSL_FAST)} | "
            f"fadvise={_HAVE_FADVISE} | crypto={_HAVE_CRYPTO}",
            "ok"))
        return EXIT_OK
    finally:
        os.unlink(tmp)


def cmd_speedtest(args) -> int:
    import tempfile
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(os.urandom(args.size * 1024 * 1024))
        tmp = f.name
    try:
        print(f"Размер: {args.size} МБ | CPU: {os.cpu_count()} | "
              f"openssl_fast={bool(_OPENSSL_FAST)}\n")
        print(f"{'Алгоритм':<12} {'Время':>10} {'Скорость':>14}")
        print("-" * 42)
        for algo in ["md5", "sha1", "sha256", "sha512", "sha3_256", "blake2b", "blake2s"]:
            r = hash_file(tmp, algo)
            print(f"{algo:<12} {r.elapsed:>8.3f} с {r.speed_bps/1024/1024:>10.1f} МБ/с")
        return EXIT_OK
    finally:
        os.unlink(tmp)


def cmd_keygen(args) -> int:
    try:
        priv, pub = generate_keypair(args.priv, args.pub)
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return EXIT_USAGE
    print(colored(f"Приватный: {priv} (хранить секретно)", "warn"))
    print(colored(f"Публичный: {pub} (можно распространять)", "ok"))
    return EXIT_OK


def _launch_gui(*a, **kw):
    try:
        from .gui_qt import run as run_qt
        run_qt()
    except ImportError:
        from .gui_tk import run as run_tk
        run_tk()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="swill-hash",
        description=f"SWILL Hash Verifier v{__version__} by {__author__}",
    )
    p.add_argument("--version", action="version", version=f"swill-hash {__version__}")
    sub = p.add_subparsers(dest="cmd", required=False)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-a", "--algo", default="sha256")
    common.add_argument("-j", "--workers", type=int, default=os.cpu_count() or 4)
    common.add_argument("-r", "--root", default=None)
    common.add_argument("--follow-symlinks", action="store_true")
    common.add_argument("--exclude", action="append", default=[])
    common.add_argument("--min-size", type=int, default=None)
    common.add_argument("--max-size", type=int, default=None)
    common.add_argument("--dry-run", action="store_true")
    common.add_argument("-q", "--quiet", action="store_true")
    common.add_argument("--json", action="store_true")

    ph = sub.add_parser("hash", help="Вычислить хеши", parents=[common])
    ph.add_argument("paths", nargs="+")
    ph.add_argument("-o", "--output")
    ph.add_argument("-s", "--sign", action="store_true")
    ph.add_argument("--key", default=None,
                    help="Путь к приватному ключу Ed25519 (если установлен cryptography)")
    ph.set_defaults(func=cmd_hash)

    pc = sub.add_parser("check", help="Проверить по sums-файлу", parents=[common])
    pc.add_argument("sums_file")
    pc.add_argument("--verify-sig", action="store_true",
                    help="Проверить подпись sums-файла")
    pc.add_argument("--pub", default=None,
                    help="Публичный ключ Ed25519 для проверки подписи")
    pc.set_defaults(func=cmd_check)

    pt = sub.add_parser("selftest", help="Встроенный тест")
    pt.set_defaults(func=cmd_selftest)

    ps = sub.add_parser("speedtest", help="Бенчмарк")
    ps.add_argument("--size", type=int, default=100)
    ps.set_defaults(func=cmd_speedtest)

    pk = sub.add_parser("keygen", help="Сгенерировать Ed25519 пару ключей")
    pk.add_argument("priv", help="Путь для приватного ключа (PEM)")
    pk.add_argument("pub", help="Путь для публичного ключа (PEM)")
    pk.set_defaults(func=cmd_keygen)

    pg = sub.add_parser("gui", help="Запустить GUI")
    pg.set_defaults(func=lambda a: _launch_gui())

    try:
        args = p.parse_args(argv)
    except SystemExit:
        return EXIT_USAGE

    if not hasattr(args, "func"):
        _launch_gui()
        return EXIT_OK

    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\nПрервано.", file=sys.stderr)
        return EXIT_INTERRUPTED
    except FileNotFoundError as e:
        print(f"Не найден файл: {e}", file=sys.stderr)
        return EXIT_IO
    except PermissionError as e:
        print(f"Нет доступа: {e}", file=sys.stderr)
        return EXIT_IO
    except Exception as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        return EXIT_IO