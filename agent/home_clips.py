"""The robot's recorded lines in the companion's voice: fetch the set MaiPai Home recorded, check it, swap it in whole."""
import hashlib
import json
import os
import re
import shutil
import urllib.error

import clip_rules

BUNDLE_PATH = "/api/devices/me/assets/clip-bundle"
CLIP_PATH = "/api/devices/me/assets/clip:"
SHA_FILE = "bundle.sha"


def home_id(clip_id):
    """Home's name for one of this robot's clip ids: dots and underscores become dashes."""
    return re.sub(r"[._]", "-", clip_id)


def installed_sha(home_dir):
    """The checksum of the set already installed, or "" when nothing is installed yet."""
    path = os.path.join(home_dir, SHA_FILE)
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def resolve(path, bundled_dir, home_dir):
    """Where a bundled line really lives now: Home's copy once a set is installed, the bundled file otherwise."""
    if os.path.dirname(os.path.abspath(path)) != os.path.abspath(bundled_dir):
        return path
    if not installed_sha(home_dir):
        return path
    candidate = os.path.join(home_dir, os.path.basename(path))
    return candidate if os.path.exists(candidate) else path


def sync(get, bundled_dir, home_dir):
    """Fetch the set Home recorded and swap it in whole. Returns a short result string, never raises."""
    staging = home_dir + ".new"
    old = home_dir + ".old"

    def fail(reason):
        shutil.rmtree(staging, ignore_errors=True)
        return f"failed: {reason}"

    try:
        raw = get(BUNDLE_PATH)
        bundle = json.loads(raw)
        clips = bundle["clips"]
        expected = hashlib.sha256("".join(c["sha256"] for c in sorted(clips, key=lambda c: c["id"])).encode()).hexdigest()
        if bundle["bundle_sha256"] != expected:
            return fail("Home's clip list does not match its checksum")
        by_home_id = {c["id"]: c for c in clips}

        with open(os.path.join(bundled_dir, "manifest.json")) as f:
            wanted = json.load(f)["clips"]
        missing = [c["id"] for c in wanted if home_id(c["id"]) not in by_home_id and not clip_rules.VARIANT.match(c["id"])]
        if missing:
            return f"incomplete: Home has not recorded {missing[0]} yet"
        wanted = [c for c in wanted if home_id(c["id"]) in by_home_id]
        moves = [c for c in clips if c["id"].startswith("move-") and re.fullmatch(r"[a-z0-9-]+", c["id"])]
        taken = {c["file"] for c in wanted}
        moves = [c for c in moves if f"{c['id']}.wav" not in taken]
        every = list(wanted) + [{"id": c["id"], "file": f"{c['id']}.wav", "recorded": c} for c in moves]

        if installed_sha(home_dir) == bundle["bundle_sha256"] and all(
                os.path.exists(os.path.join(home_dir, c["file"])) for c in every):
            return "same"

        shutil.rmtree(staging, ignore_errors=True)
        os.makedirs(staging, exist_ok=True)
        for entry in every:
            recorded = entry.get("recorded") or by_home_id[home_id(entry["id"])]
            data = get(CLIP_PATH + recorded["id"])
            if len(data) != recorded["bytes"]:
                return fail(f"{entry['id']} did not match its checksum")
            if hashlib.sha256(data).hexdigest() != recorded["sha256"]:
                return fail(f"{entry['id']} did not match its checksum")
            with open(os.path.join(staging, entry["file"]), "wb") as f:
                f.write(data)

        manifest = {"voice": {"engine": "maipai-home", "name": by_home_id[home_id(wanted[0]["id"])]["voice_id"]},
                    "clips": [{"id": c["id"], "text": (c.get("recorded") or by_home_id[home_id(c["id"])])["text"],
                               "file": c["file"],
                               "sha256": (c.get("recorded") or by_home_id[home_id(c["id"])])["sha256"]} for c in every]}
        with open(os.path.join(staging, "manifest.json"), "w") as f:
            json.dump(manifest, f)
        with open(os.path.join(staging, SHA_FILE), "w") as f:
            f.write(bundle["bundle_sha256"])

        if os.path.exists(home_dir):
            shutil.rmtree(old, ignore_errors=True)
            os.rename(home_dir, old)
        os.rename(staging, home_dir)
        shutil.rmtree(old, ignore_errors=True)
        return "updated"
    except urllib.error.HTTPError as exc:
        shutil.rmtree(staging, ignore_errors=True)       # a 404 part way through a download must not leave half a set behind
        return "none" if exc.code == 404 else fail(f"HTTPError: {exc.code}")
    except Exception as ex:
        return fail(f"{type(ex).__name__}: {ex}")
