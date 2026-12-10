import re
import tomllib
from pathlib import Path

DEFAULT_PATH = Path(__file__).with_name("patterns.toml")


def _read(path):
    with open(path, "rb") as f:
        return tomllib.load(f)


def load_config(path=None) -> dict:
    """Defaults first, then the user's file overrides key by key."""
    cfg = _read(DEFAULT_PATH)
    if path:
        for section, values in _read(path).items():
            cfg.setdefault(section, {}).update(values)
    return cfg


def rx(patterns, where):
    """Compile regexes, naming the config key if one is broken."""
    out = []
    for p in patterns:
        try:
            out.append(re.compile(p))
        except re.error as e:
            raise ValueError(f"Bad regex in patterns [{where}]: {p!r} ({e})") from None
    return out


def first_match(compiled, line):
    for r in compiled:
        m = r.match(line)
        if m:
            return m
    return None


def group1(m, default=""):
    return (m.group(1) or "").strip() if m.lastindex else default
