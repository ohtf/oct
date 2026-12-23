# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""R9: compare two representations using synthetic fixtures only. No namespace input."""

import argparse
import hashlib
import json
import os
import subprocess
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

from .namespace_benchmark import synthetic_id

MARKS = {"ar": "ب", "de": "ß", "en-GB": "e\u0301", "es-419": "ñ", "fr": "é",
         "hi": "क्\u200dष", "ja": "あ", "pt-BR": "ç", "zh-Hant-TW": "字"}
PRESENT = ("ar", "en-GB", "fr", "hi", "zh-Hant-TW")
MISSING = tuple(tag for tag in MARKS if tag not in PRESENT)
Files = dict[str, bytes]
Edit = tuple[str, str, str]


def evidence(suffix: str) -> dict:
    return {"kind": "crowdsourced", "contributor": "Test fixture", "evidence": "https://example.org/" + suffix}


def fixture(number: int, languages: tuple[str, ...], *edits: Edit) -> dict:
    """Use two positions, inherited and separate evidence, and a deliberately inactive subset."""
    active = number % 13 != 0
    origin = evidence("fixture")
    descriptions = {tag: [f"Fixture {number} {tag}\u00a0{MARKS[tag]}", f"Alt {number} {tag}"] for tag in languages}
    overrides = {(tag, 2): evidence(tag) for tag in languages}
    for kind, tag, version in edits:
        if kind == "preferred":
            descriptions[tag][0] += " " + version
        elif kind == "alternative":
            descriptions[tag][1] += " " + version
        elif kind == "append":
            descriptions[tag].append("Added " + version)
        elif kind == "translate":
            descriptions[tag] = [f"Fixture {number} {tag} {version}"]
            overrides[tag, 1] = evidence(tag)
        elif kind == "credit":
            overrides[tag, 2] = evidence(version)
        elif kind == "withdraw":
            active = False
        elif kind == "origin":
            origin = evidence(version)
        else:
            raise ValueError("unknown synthetic edit")
    descriptions = dict(sorted(descriptions.items()))
    credits = []
    for tag, lines in descriptions.items():
        for pos, text in enumerate(lines, 1):
            credit = {"language": tag, "position": pos, "sha256": hashlib.sha256(text.encode()).hexdigest()}
            if (tag, pos) in overrides:
                credit["origin"] = overrides[tag, pos]
            credits.append(credit)
    if number % 3 == 0:
        credits.reverse()  # The order must survive independently of language or position.
    return {"active": active, "origin": origin, "credits": credits, "descriptions": descriptions}


def render(key: str, item: dict, joined: bool, pretty: bool) -> Files:
    def encode(data: dict) -> bytes:
        options = {"indent": 2} if pretty else {"separators": (",", ":")}
        return (json.dumps(data, ensure_ascii=False, **options) + "\n").encode()

    if joined:
        return {f"concepts/{key}.json": encode(item)}
    record = item.copy()
    descriptions = record.pop("descriptions")
    if not descriptions or not descriptions.keys() <= MARKS.keys():
        raise ValueError("expected fixture languages")
    files = {f"provenance/{key}.json": encode(record)}
    for tag, lines in descriptions.items():
        files[f"{tag}/{key}.oct"] = ("\n".join(lines) + "\n").encode()
    return files


def git_env(root: Path) -> dict:
    return {"PATH": os.environ["PATH"], "HOME": str(root), "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CEILING_DIRECTORIES": str(root.parent)}


def git_storage(folder: Path, expected: int) -> dict:
    """Measure an index and one packed tree without committing or changing the fixture."""
    storage = folder.parent / (folder.name + ".git")
    storage.mkdir()
    env = git_env(folder.parent)
    subprocess.run(["git", "init", "-q", "--bare", storage], env=env, cwd=folder.parent, check=True)

    def run(*args: str, data: bytes = b"") -> bytes:
        return subprocess.check_output(
            ["git", "--git-dir", storage, "--work-tree", folder, "-c", "core.autocrlf=false",
             "-c", "index.version=2", *args],
            cwd=folder, env=env, input=data,
        )

    run("add", "--all", "--", ".")
    tree = run("write-tree")
    if run("ls-files", "-z").count(b"\0") != expected:
        raise ValueError("missing synthetic files in Git index")
    pack = run("pack-objects", "--stdout", "--revs", "--threads=1", "--compression=6",
               "--window=10", "--depth=50", data=tree)
    if not pack.startswith(b"PACK"):
        raise ValueError("expected packed Git tree")
    return {"index_bytes": (storage / "index").stat().st_size, "pack_bytes": len(pack)}


def round_trip(binary: Path, count: int, languages: tuple[str, ...], *, pack: bool = False) -> dict:
    """Restore only this run's joined files. Let the reference tool validate both profile 1 trees."""
    if (not 1 <= count <= 20_000 or not languages or len(set(languages)) != len(languages)
            or not set(languages) <= MARKS.keys()):
        raise ValueError("expected 1-20000 fixtures and distinct languages")
    with TemporaryDirectory(prefix="oct-layout-") as temp:
        root = Path(temp)
        original, joined, restored = (root / name for name in ("original", "joined", "restored"))
        keys = [synthetic_id(n) for n in range(count)]
        log = "\r\n".join(f"2026-01-01T00:00:00Z {key}" for key in keys).encode()
        baseline = root / "baseline"
        baseline.write_bytes(log)
        for folder in (original, joined, restored):
            folder.mkdir()
            for tag in (("concepts",) if folder == joined else ("provenance", *languages)):
                (folder / tag).mkdir()
        (original / "terms").write_bytes(log)
        (joined / "terms").write_bytes((original / "terms").read_bytes())
        counts = {name: Counter(files=1, pretty_bytes=len(log), compact_bytes=len(log))
                  for name in ("separate", "joined")}
        for n, key in enumerate(keys):
            data = fixture(n, languages)
            for name, folder in (("separate", original), ("joined", joined)):
                files = render(key, data, folder == joined, True)
                counts[name]["files"] += len(files)
                counts[name]["compact_bytes"] += sum(map(len, render(key, data, folder == joined, False).values()))
                for path, raw in files.items():
                    counts[name]["pretty_bytes"] += (folder / path).write_bytes(raw)

        def build(folder: Path) -> bytes:
            return subprocess.check_output([binary, "--terms", folder, "build", "--format", "json",
                                            "--baseline-log", baseline])

        before = build(original)
        if not before.endswith(b"\n") or len(json.loads(before)["concepts"]) != count:
            raise ValueError("incomplete original research snapshot")
        incompatible = subprocess.run([binary, "--terms", joined, "build", "--format", "json"], capture_output=True)
        if incompatible.returncode != 1 or incompatible.stdout or b"unsupported namespace" not in incompatible.stderr:
            raise ValueError("the reference reader must reject the joined layout")
        (restored / "terms").write_bytes((joined / "terms").read_bytes())
        if (restored / "terms").read_bytes() != log:
            raise ValueError("changed assignment log")
        for key in keys:
            data = json.loads((joined / "concepts" / f"{key}.json").read_bytes())
            for path, raw in render(key, data, False, True).items():
                if raw != (original / path).read_bytes():
                    raise ValueError("changed profile 1 fixture")
                (restored / path).write_bytes(raw)
        if build(restored) != before:
            raise ValueError("changed research snapshot")
        if pack:
            for name, folder in (("separate", original), ("joined", joined)):
                counts[name].update(git_storage(folder, counts[name]["files"]))
        return {"concepts": count, "languages": len(languages), **counts,
                "log_sha256": hashlib.sha256(log).hexdigest(), "build_sha256": hashlib.sha256(before).hexdigest()}


def cases():
    """Two edits to one concept. The final two groups change the same field incompatibly."""
    for kind in ("preferred", "append", "credit", "translate"):
        for a, b in combinations(MISSING if kind == "translate" else PRESENT, 2):
            yield kind, (kind, a, "left"), (kind, b, "right"), True
    for tag in PRESENT:
        for other in ("alternative", "withdraw", "origin"):
            yield other, ("preferred", tag, "left"), (other, tag, "right"), True
        # Even when both edits merge exactly, a credit can now cover different wording.
        yield "same_credit", ("alternative", tag, "left"), ("credit", tag, "right"), True
        yield "same_line", ("preferred", tag, "left"), ("preferred", tag, "right"), False
    for tag in MISSING:
        yield "same_language", ("translate", tag, "left"), ("translate", tag, "right"), False


def merge(temp: Path, base: Files, left: Files, right: Files) -> Files | None:
    """Three-way text merges on fixed paths, with no renames or deletions."""
    files = {}
    for path in sorted(left.keys() | right.keys()):
        a, b, old = left.get(path), right.get(path), base.get(path)
        if a == b or b == old:
            files[path] = a
        elif a == old:
            files[path] = b
        elif old is None:
            return None  # Both sides added the same file with different contents.
        else:
            for name, data in (("left", a), ("base", old), ("right", b)):
                (temp / name).write_bytes(data)
            run = subprocess.run(["git", "merge-file", "--stdout", "left", "base", "right"],
                                 cwd=temp, capture_output=True, env=git_env(temp))
            if 1 <= run.returncode <= 127 and b"<<<<<<< " in run.stdout:
                return None
            run.check_returncode()
            files[path] = run.stdout
    return files


def edits() -> dict:
    results = {}
    with TemporaryDirectory(prefix="oct-edits-") as temp:
        for joined in (False, True):
            for pretty in (True, False):
                def draw(*changes):
                    return render(synthetic_id(1), fixture(1, PRESENT, *changes), joined, pretty)

                summary = defaultdict(Counter)
                base = draw()
                for group, a, b, compatible in cases():
                    left, right = draw(a), draw(b)
                    expected = draw(a, b) if compatible else None
                    actual = merge(Path(temp), base, left, right)
                    result = summary[group]
                    result["pairs"] += 1
                    result["conflicts"] += actual is None
                    result["clean_exact"] += actual is not None and actual == expected
                    result["unexpected_clean"] += actual is not None and actual != expected
                label = ("joined" if joined else "separate") + ("_pretty" if pretty else "_compact")
                results[label] = dict(summary)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, help="Also test storage and restoration with a built oct executable")
    parser.add_argument("--git-storage", action="store_true", help="With --binary, also measure temporary Git trees")
    parser.add_argument("--count", type=int, default=20_000, help="Synthetic concepts per scale test (1-20000)")
    args = parser.parse_args()
    if not 1 <= args.count <= 20_000:
        parser.error("use 1-20000 fixtures")
    if args.git_storage and not args.binary:
        parser.error("--git-storage requires --binary")
    result = {"synthetic": True, "git": subprocess.check_output(["git", "--version"], text=True).strip(),
              "edits": edits()}
    if args.binary:
        binary = args.binary.expanduser().resolve(strict=True)
        result["round_trips"] = [round_trip(binary, args.count, tags, pack=args.git_storage)
                                 for tags in (("en-GB",), tuple(MARKS))]
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
