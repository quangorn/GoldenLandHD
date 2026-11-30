"""Path/config foundation for the Golden Land HD patch project.

Stdlib only (tomllib, re, subprocess). Every function that returns a path
returns a forward-slash string; spaces are never escaped. Callers pass paths
as single argv elements to subprocess (list form), never as shell strings.

Keys: game.install_dir (the game the checker reads and the installer writes
to only on an explicit --install), game.pristine_archive (your own archive of
the untouched install, the restore source), assets.hd_pack (optional, every
upscale), assets.levels_hd (optional, flat folder of upscaled `<level>.jpg`
level backgrounds), scratch.dir, cache.dir, tools.burutpak (optional pak
manager), check.exclude (optional glob list).

Nothing here writes to the game. Tools that install take an explicit flag and
go through tools/install/ or tools/exe/patch.py --install.
"""

import os
import re
import subprocess
from pathlib import Path
from tomllib import load as _toml_load

ENV_VAR = "GLHD_CONFIG"

# Required keys: dotted key -> [section, key]
REQUIRED_KEYS = {
    "game.install_dir": ["game", "install_dir"],
    "game.pristine_archive": ["game", "pristine_archive"],
    "scratch.dir": ["scratch", "dir"],
    "cache.dir": ["cache", "dir"],
}

# Optional keys. check.exclude is the glob list of paths the checker skips,
# assets.hd_pack is the archive of every upscale (the project keeps no copies),
# tools.burutpak is the pak manager used to rebuild data/*.pak.
OPTIONAL_KEYS = {
    "assets.hd_pack": ["assets", "hd_pack"],
    "assets.levels_hd": ["assets", "levels_hd"],
    "check.exclude": ["check", "exclude"],
    "tools.burutpak": ["tools", "burutpak"],
}

CACHE = {}  # config-path string -> parsed dict


def norm(p):
    """Forward slashes, no escaping (Windows drive letters keep colon).

    UNC paths (`//server/share`) keep their leading double slash; a drive root
    keeps its trailing slash (`C:/`). Everything else is stripped of trailing
    slashes and extra slashes are collapsed.
    """
    s = str(p)
    s = s.replace("\\", "/")
    unc = s.startswith("//")
    while "//" in s:
        s = s.replace("//", "/")
    if unc:
        s = "/" + s  # restore the double leading slash of //server/share
    if s == "//":
        return s
    if s.endswith(":"):
        return s + "/"  # drive root "C:" -> "C:/"
    if len(s) == 3 and s[1] == ":" and s[2] == "/":
        return s  # drive root "C:/" keeps its trailing slash
    return s.rstrip("/")


def project_root():
    return norm(Path(__file__).resolve().parent)


def _config_path():
    env = os.environ.get(ENV_VAR)
    if env:
        return Path(env)
    return Path(__file__).resolve().parent / "config.toml"


def _get(data, dotted):
    node = data
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def load():
    """Load config (cached per config path). Raises FileNotFoundError with a
    clear message if the file is absent, and KeyError listing the missing
    required keys if the file is incomplete."""
    cfg_path = _config_path()
    key = norm(cfg_path)
    if key in CACHE:
        return CACHE[key]
    if not cfg_path.is_file():
        raise FileNotFoundError(
            "config file not found: %s\n"
            "create it (see config.example.toml) or set %s to its path."
            % (key, ENV_VAR)
        )
    with open(cfg_path, "rb") as fh:
        data = _toml_load(fh)
    missing = [d for d, parts in REQUIRED_KEYS.items()
               if _get(data, ".".join(parts)) is None]
    if missing:
        raise KeyError(
            "config %s is missing required keys: %s\n"
            "required keys: %s"
            % (key, ", ".join(sorted(missing)), ", ".join(sorted(REQUIRED_KEYS)))
        )
    CACHE[key] = data
    return data


def win_path(p):
    """Path in Windows form for native Windows binaries. A Cygwin mount path
    (`/cygdrive/C/x`) becomes `C:/x`; a forward-slash drive path (`C:/x`) is
    kept as it is. Anything else is normalized and returned."""
    s = norm(p)
    m = re.match(r"^/cygdrive/([A-Za-z])/(.*)$", s)
    if m:
        return m.group(1).upper() + ":/" + m.group(2)
    return s


def cygwin_path(p):
    """Path in Cygwin mount form (`/cygdrive/c/x`) for cygwin p7zip; a non-drive
    path is returned normalized. Windows 7-Zip does not read this form."""
    s = norm(p)
    m = re.match(r"^([A-Za-z]):/(.*)$", s)
    if m:
        return "/cygdrive/" + m.group(1).lower() + "/" + m.group(2)
    return s


def run7z(prefix, archive, suffix=()):
    """Run `7z` with the archive path in both forms: Windows 7-Zip reads `C:/x`,
    cygwin p7zip reads `/cygdrive/c/x` and fails on `C:/x`. Returns the first
    successful process; if both forms fail, the last process. `prefix` holds the
    switches, `suffix` the entry names."""
    proc = None
    for form in (norm(archive), cygwin_path(archive)):
        proc = subprocess.run(["7z"] + list(prefix) + [form] + list(suffix),
                              capture_output=True)
        if proc.returncode == 0:
            return proc
    return proc


def archive_stamp(archive):
    """(normalized archive path, size, mtime) — the cache stamp."""
    st = os.stat(archive)
    return (norm(archive), int(st.st_size), int(st.st_mtime))


def _writable(d):
    """Create d if missing, then prove it is writable. Returns a problem string
    or None. The probe file is our own file, created and removed here.

    A drive-relative path (`Z:/nope`) is created as a stray `Z:` directory in
    the current working directory when the drive is not mounted (Cygwin's
    `os.path.splitdrive` does not see Windows drive letters), so an unavailable
    drive is reported instead of attempted.
    """
    m = re.match(r"[A-Za-z]:", str(d))
    if m and not os.path.isdir(m.group(0) + "/"):
        return "drive %s is not available: %s" % (m.group(0), norm(d))
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return "cannot be created: %s (%s)" % (norm(d), exc)
    probe = d / ".write_test"
    try:
        with open(probe, "w") as fh:
            fh.write("ok")
        os.remove(probe)
    except OSError as exc:
        return "is not writable: %s (%s)" % (norm(d), exc)
    return None


def validate_required():
    """Fail fast: load config, check required values are non-empty, that
    install_dir and pristine_archive exist, assets.hd_pack exists when set,
    and that scratch.dir / cache.dir are creatable and writable. Every problem
    found is reported together in one message. Returns the config dict."""
    data = load()
    empty = [d for d in REQUIRED_KEYS if not _get(data, ".".join(REQUIRED_KEYS[d]))]
    if empty:
        raise KeyError("config has empty required values: %s" % ", ".join(sorted(empty)))

    problems = []
    inst = Path(install_dir())
    arch = Path(pristine_archive())
    if not inst.is_dir():
        problems.append("install_dir does not exist: %s" % norm(inst))
    if not arch.is_file():
        problems.append("pristine_archive does not exist: %s" % norm(arch))

    pack = _get(data, "assets.hd_pack")
    if pack and not Path(pack).is_file():
        problems.append("assets.hd_pack does not exist: %s" % norm(pack))

    levels = _get(data, "assets.levels_hd")
    if levels and not Path(levels).is_dir():
        problems.append("assets.levels_hd does not exist: %s" % norm(levels))

    burut = _get(data, "tools.burutpak")
    if burut and not Path(burut).is_file():
        problems.append("tools.burutpak does not exist: %s" % norm(burut))

    for label, dotted in (("scratch.dir", "scratch.dir"), ("cache.dir", "cache.dir")):
        problem = _writable(Path(_get(data, dotted)))
        if problem:
            problems.append("%s %s" % (label, problem))

    if problems:
        raise FileNotFoundError("\n".join(problems))
    return data


def install_dir():
    return norm(load()["game"]["install_dir"])


def pristine_archive():
    """Your own archive of the untouched install (the restore source). The
    project never publishes it."""
    return norm(load()["game"]["pristine_archive"])


def hd_pack():
    """Archive of every upscaled asset (textures, cursors, HD tiles). The
    project stores no upscales: this archive is the only place they live."""
    return norm(load()["assets"]["hd_pack"])


def levels_hd():
    """Flat folder of AI-upscaled level backgrounds, `<level>.jpg`
    (l1_1.jpg, l10_2.jpg, ...). Optional; tools/csx/layer_inject.py reads it
    by default when no folder is given."""
    raw = _get(load(), "assets.levels_hd")
    if not raw:
        raise KeyError("config is missing assets.levels_hd "
                       "(path to the folder with <level>.jpg backgrounds)")
    return norm(raw)


def burutpak():
    """Pak manager (BurutPak.exe) used to rebuild data/*.pak. The engine reads
    `scripts.update.N.pak` on top of `scripts.pak`, so most script edits need
    no repack at all."""
    raw = _get(load(), "tools.burutpak")
    if not raw:
        raise KeyError("config is missing tools.burutpak (path to BurutPak.exe)")
    return norm(raw)


def scratch_dir(session_subdir=None):
    base = Path(load()["scratch"]["dir"])
    p = base / session_subdir if session_subdir else base
    p.mkdir(parents=True, exist_ok=True)
    return norm(p)


def cache_dir(subdir=None):
    base = Path(load()["cache"]["dir"])
    p = base / subdir if subdir else base
    p.mkdir(parents=True, exist_ok=True)
    return norm(p)


def check_exclude():
    """List of glob patterns to skip in checks."""
    raw = _get(load(), "check.exclude")
    if raw is None:
        return []
    return [norm(x) for x in raw]


def release_dir():
    """Committed release data: manifest, allowlist, patch files."""
    return norm(Path(__file__).resolve().parent / "release")


def docs_dir():
    return norm(Path(__file__).resolve().parent / "docs")


def patches_dir():
    """Committed patch sources (configs, scripts, patch definitions)."""
    return norm(Path(__file__).resolve().parent / "patches")
