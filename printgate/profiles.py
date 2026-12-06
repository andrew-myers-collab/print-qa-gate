"""Load and validate device profiles (rules PRO001..PRO004)."""

import json
import os

BUILTIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "profiles.json")
REQUIRED = ("name", "description", "max_size", "min_size", "min_wall", "warn_wall", "max_shells")
DEFAULT_SAMPLES = 2000


class ProfileError(Exception):
    """A profile file fails validation. `code` is the PRO rule ID."""

    def __init__(self, code, text):
        super().__init__("[%s] %s" % (code, text))
        self.code = code


def _is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _triple(p, key):
    val = p[key]
    if not (isinstance(val, list) and len(val) == 3 and all(_is_number(x) and x > 0 for x in val)):
        raise ProfileError("PRO002", "%s: %s must be a list of 3 positive numbers" % (p["name"], key))
    return sorted((float(x) for x in val), reverse=True)


def validate(p):
    """Return a clean copy of one profile dict, or raise ProfileError."""
    if not isinstance(p, dict):
        raise ProfileError("PRO002", "each profile must be a JSON object")
    for key in REQUIRED:
        if key not in p:
            raise ProfileError("PRO001", "%s: missing field '%s'" % (p.get("name", "?"), key))
    if not isinstance(p["name"], str) or not p["name"]:
        raise ProfileError("PRO002", "name must be non-empty text")
    if not isinstance(p["description"], str):
        raise ProfileError("PRO002", "%s: description must be text" % p["name"])
    max_size, min_size = _triple(p, "max_size"), _triple(p, "min_size")
    if not (_is_number(p["min_wall"]) and p["min_wall"] > 0):
        raise ProfileError("PRO002", "%s: min_wall must be a number > 0" % p["name"])
    if not (_is_number(p["warn_wall"]) and p["warn_wall"] > 0):
        raise ProfileError("PRO002", "%s: warn_wall must be a number > 0" % p["name"])
    if not (_is_int(p["max_shells"]) and p["max_shells"] >= 1):
        raise ProfileError("PRO002", "%s: max_shells must be an integer >= 1" % p["name"])
    samples = p.get("wall_samples", DEFAULT_SAMPLES)
    if not (_is_int(samples) and samples >= 1):
        raise ProfileError("PRO002", "%s: wall_samples must be an integer >= 1" % p["name"])
    share = p.get("max_overhang_share")
    if "max_overhang_share" in p and not (_is_number(share) and 0 <= share <= 1):
        raise ProfileError("PRO002", "%s: max_overhang_share must be a number from 0 to 1" % p["name"])
    for axis in range(3):
        if min_size[axis] > max_size[axis]:
            raise ProfileError("PRO003", "%s: min_size %g > max_size %g on sorted axis %d"
                               % (p["name"], min_size[axis], max_size[axis], axis + 1))
    if p["warn_wall"] < p["min_wall"]:
        raise ProfileError("PRO004", "%s: warn_wall %g < min_wall %g"
                           % (p["name"], p["warn_wall"], p["min_wall"]))
    clean = {
        "name": p["name"], "description": p["description"],
        "max_size": max_size, "min_size": min_size,
        "min_wall": float(p["min_wall"]), "warn_wall": float(p["warn_wall"]),
        "max_shells": p["max_shells"], "wall_samples": samples,
    }
    if "max_overhang_share" in p:
        clean["max_overhang_share"] = float(share)
    return clean


def load(path=None):
    """Load a profile file. Return {name: profile}. Raise ProfileError or OSError/ValueError."""
    with open(path or BUILTIN, encoding="utf-8") as fh:
        data = json.load(fh)
    items = data.get("profiles") if isinstance(data, dict) else data
    if not isinstance(items, list):
        raise ProfileError("PRO002", "the file must hold a list of profiles")
    out = {}
    for item in items:
        prof = validate(item)
        out[prof["name"]] = prof
    return out
