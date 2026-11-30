# shoot.py — один прогон игры: старт, сейв, снимки, закрытие.
#
# Зачем: измерительный прогон должен быть атомарным. Скрипт сам поднимает
# игру, при необходимости выравнивает окно, загружает сейв slot0 изнутри
# процесса (game_load 0), делает снимки в заданные моменты и в любом случае
# закрывает игру — в том числе при ошибке или Ctrl+C.
#
# Запуск (из корня репозитория):
#   python3 tools/measure/shoot.py
#   python3 tools/measure/shoot.py --game-dir "D:/tmp/cygwin/opencode/gl_scratch/gl4k" \
#       --shots 4,10 --out-dir scratch/shots
#   python3 tools/measure/shoot.py --no-load --shots 3
#   python3 tools/measure/shoot.py --slot 1 --shots 20   # другой сейв
#
# Зависимости: frida (python), ранее проверенный контур
# tools/measure/force_window.ps1, tools/measure/snap_screen.ps1,
# tools/frida/gl_load.js.
#
# Пишет: PNG-снимки; установку не трогает (только запускает и читает).

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MEASURE = ROOT / "tools" / "measure"
LOAD_JS = ROOT / "tools" / "frida" / "gl_load.js"


def _winpath(p):
    """Cygwin-путь → Windows-путь (Windows-python не понимает /cygdrive/...)."""
    s = str(p)
    if s.startswith("/cygdrive/") and len(s) > 10:
        drive = s[10]
        rest = s[11:]
        return f"{drive.upper()}:/{rest.lstrip('/')}"
    return s


def _has_frida(exe, prefix):
    try:
        r = subprocess.run([exe] + prefix + ["-c", "import frida"], capture_output=True, timeout=60)
        return r.returncode == 0
    except Exception:
        return False


def ensure_frida(argv):
    """Cygwin-python часто без frida; перезапускаемся интерпретатором, где он есть."""
    try:
        import frida  # noqa: F401
        return None
    except ImportError:
        pass
    if os.environ.get("GL_SHOOT_REEXEC") == "1":
        print("frida не найден ни в одном интерпретаторе (pip install frida)", file=sys.stderr)
        return 3
    for name, prefix in (("python", []), ("py", ["-3"]), ("python3.13", []),
                         ("python3.12", []), ("python3.11", [])):
        exe = shutil.which(name)
        if not exe:
            continue
        if Path(exe).resolve() == Path(sys.executable).resolve():
            continue
        if _has_frida(exe, prefix):
            env = dict(os.environ, GL_SHOOT_REEXEC="1")
            print(f"frida найден в {exe}; перезапуск", flush=True)
            return subprocess.run([exe] + prefix + [_winpath(Path(__file__).resolve())] +
                                  [_winpath(a) for a in argv[1:]], env=env).returncode
    print("frida не найден: нужен Windows-python с 'pip install frida'", file=sys.stderr)
    return 3


def default_game_dir():
    cfg = ROOT / "config.toml"
    try:
        import tomllib
        with open(cfg, "rb") as fh:
            return tomllib.load(fh)["game"]["install_dir"]
    except Exception:
        return None


def ps(script, *args, check=False):
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)]
    cmd += [str(a) for a in args]
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          check=check)


def kill_game():
    ps(MEASURE / "kill_game.ps1")
    for _ in range(20):
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-Command",
                                  "Get-Process GoldenLand -ErrorAction SilentlyContinue | "
                                  "ForEach-Object { $_.Id }"],
                                 capture_output=True, text=True, timeout=20)
        except Exception:
            return
        if not out.stdout.strip():
            return
        time.sleep(0.25)


def main():
    ap = argparse.ArgumentParser(description="запуск игры, сейв, снимки, закрытие")
    ap.add_argument("--game-dir", default=default_game_dir(),
                    help="папка установки/копии (по умолчанию game.install_dir из config.toml)")
    ap.add_argument("--shots", default="5", help="моменты снимков в секундах после загрузки, через запятую")
    ap.add_argument("--out-dir", default=str(ROOT / "scratch" / "shots"), help="куда писать PNG")
    ap.add_argument("--prefix", default="run", help="префикс имён снимков")
    ap.add_argument("--startup", type=float, default=11.0, help="сколько ждать окно до attach")
    ap.add_argument("--no-load", action="store_true", help="не загружать сейв")
    ap.add_argument("--slot", type=int, default=0, help="номер сейва для game_load (по умолчанию 0)")
    ap.add_argument("--load-retries", type=int, default=4, help="попыток game_load 0 при ошибке")
    ap.add_argument("--no-force", action="store_true", help="не выравнивать окно до полного экрана")
    ap.add_argument("--keep", action="store_true", help="не закрывать игру в конце (для отладки)")
    args = ap.parse_args()

    if not args.game_dir:
        print("не задана папка игры (--game-dir или game.install_dir в config.toml)", file=sys.stderr)
        return 2
    game_dir = Path(args.game_dir)
    exe = game_dir / "GoldenLand.exe"
    if not exe.is_file():
        print(f"не найдено: {exe}", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    shoot_at = sorted(float(x) for x in args.shots.split(",") if x.strip())

    import frida  # внешняя зависимость

    proc = None
    session = None
    rc = 1
    try:
        kill_game()  # на случай зависшего прошлого прогона
        proc = subprocess.Popen([str(exe)], cwd=str(game_dir))
        print(f"started pid={proc.pid} dir={game_dir}", flush=True)

        time.sleep(args.startup)
        if not args.no_force:
            r = ps(MEASURE / "force_window.ps1", "-Seconds", "4")
            print(r.stdout.strip() or r.stderr.strip(), flush=True)

        if not args.no_load:
            js = LOAD_JS.read_text(encoding="utf-8")
            if args.slot:
                js = js.replace("game_load 0", f"game_load {args.slot}")
            session = frida.attach(proc.pid)

            loaded = {}

            def on_message(msg, _data):
                if msg.get("type") == "send":
                    payload = msg["payload"]
                    if isinstance(payload, dict):
                        loaded.update(payload)
                    print("frida:", payload, flush=True)

            # Исполнитель команд может быть ещё не готов сразу после attach —
            # пробуем несколько раз, пересоздавая скрипт.
            for attempt in range(1, args.load_retries + 1):
                loaded.clear()
                script = session.create_script(js)
                script.on("message", on_message)
                script.load()
                time.sleep(1.0)
                if loaded.get("load") is not None or "error" not in loaded:
                    break
                print(f"load retry {attempt}/{args.load_retries}", flush=True)
                time.sleep(1.5)
            print(f"surface: {loaded.get('w')}x{loaded.get('h')} load={loaded.get('load')}", flush=True)

        t0 = time.time()
        for at in shoot_at:
            delay = at - (time.time() - t0)
            if delay > 0:
                time.sleep(delay)
            name = out_dir / f"{args.prefix}_{int(at):02d}s.png"
            r = ps(MEASURE / "snap_screen.ps1", "-OutFile", str(name))
            print((r.stdout.strip().splitlines() or [""])[-1], flush=True)

        rc = 0
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
    finally:
        if session is not None:
            try:
                session.detach()
            except Exception:
                pass
        if not args.keep:
            kill_game()
            if proc is not None and proc.poll() is None:
                try:
                    proc.kill()
                except Exception:
                    pass
            print("game closed", flush=True)
    return rc


if __name__ == "__main__":
    code = ensure_frida(sys.argv)
    if code is not None:
        sys.exit(code)
    sys.exit(main())
