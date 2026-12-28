#!/usr/bin/env python3
"""Linux-only black-box tests. All writes occur in a fresh disposable temp directory.

Run: python3 test_integration.py --blood ./pebble-repo [--go /path/to/pinned/pebble]
"""
from argparse import ArgumentParser
from pathlib import Path
import os
import stat
import subprocess
import tempfile

FMT = b"pebble-format 2\n"
FSFMT = FMT + b"requires filesystem-v1\n"
STFMT = FMT + b"requires staging-v1\n"
FSSTFMT = FSFMT + b"requires staging-v1\n"
HEAD = b"ref: heads/main\n"
IGNORE = b"# Git-compatible ignore patterns; loaded after .gitignore in this directory\n.pebble/\n.git/\n*.log\n"


def run(exe, path, *args):
    return subprocess.run([exe, *args], cwd=path, capture_output=True, timeout=5)


def ok(exe, path, *args):
    r = run(exe, path, *args)
    assert r.returncode == 0, (args, r.returncode, r.stdout, r.stderr)
    return r.stdout


def fails(exe, path, *args):
    r = run(exe, path, *args)
    assert r.returncode != 0, (args, r.returncode, r.stdout, r.stderr)
    return r.stderr


def snapshot(root):
    out = {}
    for p in root.rglob("*"):
        st = p.lstat()
        if stat.S_ISLNK(st.st_mode):
            val = os.readlink(p)
        elif stat.S_ISREG(st.st_mode):
            val = p.read_bytes()
        else:
            val = None
        out[str(p.relative_to(root))] = (st.st_mode, val)
    return out


def expect_discover(exe, root, cwd, head="heads/main"):
    assert ok(exe, cwd, "discover") == f"{root.resolve()}\n{head}\n".encode()


def main():
    parser = ArgumentParser()
    parser.add_argument("--blood", type=Path, default=Path("./pebble-repo"))
    parser.add_argument("--go", type=Path)
    args = parser.parse_args()
    blood = args.blood.resolve()
    go = args.go.resolve() if args.go else None
    count = 0
    with tempfile.TemporaryDirectory(prefix="pebble-blood-init-test-") as tmp:
        root = Path(tmp)

        def case(name):
            nonlocal count
            count += 1
            p = root / f"{count:02d}-{name}"
            p.mkdir()
            return p

        p = case("nonempty")
        (p / "asset.bin").write_bytes(b"\x00\xffdata")
        (p / ".git").mkdir()
        ok(blood, p, "init")
        assert (p / "asset.bin").read_bytes() == b"\x00\xffdata"
        assert (p / ".git").is_dir()
        assert (p / ".pebble" / "format").read_bytes() == FSFMT
        assert (p / ".pebble" / "HEAD").read_bytes() == HEAD
        assert (p / ".pebble" / "write.guard").read_bytes() == b""
        assert (p / ".pebble" / "refs").is_dir()
        assert (p / ".pebble" / "objects").is_dir()
        assert (p / ".pebbleignore").read_bytes() == IGNORE
        assert not list(p.glob(".pebble-init*"))
        sub = p / "nested" / "child"
        sub.mkdir(parents=True)
        before = snapshot(p)
        expect_discover(blood, p, sub)
        fails(blood, p, "init")
        assert snapshot(p) == before

        for existing in ("file", "directory", "dangling", "fifo"):
            p = case("metadata-" + existing)
            m = p / ".pebble"
            if existing == "file":
                m.write_bytes(b"sentinel")
            elif existing == "directory":
                m.mkdir()
            elif existing == "fifo":
                os.mkfifo(m)
            else:
                m.symlink_to(p / "missing")
            before = snapshot(p)
            fails(blood, p, "init")
            fails(blood, p, "discover")
            assert snapshot(p) == before

        for alias in (".PEBBLE", ".pebble-init.lock", ".PEBBLE-INIT-other", ".PEBBLE-İNIT-old"):
            p = case("reserved")
            (p / alias).write_bytes(b"sentinel")
            before = snapshot(p)
            fails(blood, p, "init")
            assert snapshot(p) == before

        for kind in ("file", "directory", "dangling"):
            p = case("ignore-" + kind)
            ignore = p / ".pebbleignore"
            if kind == "file":
                ignore.write_bytes(b"custom\n")
            elif kind == "directory":
                ignore.mkdir()
            else:
                ignore.symlink_to(p / "target")
            original = snapshot(p)[".pebbleignore"]
            ok(blood, p, "init")
            assert snapshot(p)[".pebbleignore"] == original
            assert not (p / "target").exists()

        p = case("nearest-malformed")
        ok(blood, p, "init")
        sub = p / "inner"
        sub.mkdir()
        (sub / ".pebble").mkdir()
        before = snapshot(p)
        fails(blood, sub, "discover")
        assert snapshot(p) == before

        for marker in (FMT, FSFMT, STFMT, FSSTFMT):
            p = case("supported-marker")
            ok(blood, p, "init")
            (p / ".pebble" / "format").write_bytes(marker)
            expect_discover(blood, p, p)

        for marker in (b"", b"pebble-format 1\n", FMT + b"requires unknown\n",
                       b"\xff", FMT + b" " * 5000):
            p = case("unsupported-marker")
            ok(blood, p, "init")
            (p / ".pebble" / "format").write_bytes(marker)
            before = snapshot(p)
            fails(blood, p, "discover")
            assert snapshot(p) == before

        for bad_head in (b"", b"heads/main\n", b"ref: tags/main\n",
                         b"ref: heads/../x\n", b"ref: heads/branch.lock\n",
                         b"ref: heads/x", b"ref: heads/x\n\n",
                         b"ref: heads/" + b"x" * 4100 + b"\n"):
            p = case("bad-head")
            ok(blood, p, "init")
            (p / ".pebble" / "HEAD").write_bytes(bad_head)
            before = snapshot(p)
            fails(blood, p, "discover")
            assert snapshot(p) == before

        for leaf in ("format", "HEAD", "objects", "refs"):
            p = case("linked-metadata")
            ok(blood, p, "init")
            old = p / ".pebble" / leaf
            moved = p / "outside"
            old.rename(moved)
            old.symlink_to(moved)
            before = snapshot(p)
            fails(blood, p, "discover")
            assert snapshot(p) == before

        p = case("metadata-fifo")
        ok(blood, p, "init")
        f = p / ".pebble" / "HEAD"
        f.unlink()
        os.mkfifo(f)
        fails(blood, p, "discover")  # no hanging on FIFO

        p = case("concurrent-init")
        processes = [subprocess.Popen([blood, "init"], cwd=p,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                     for _ in range(12)]
        statuses = []
        for proc in processes:
            proc.communicate(timeout=10)
            statuses.append(proc.returncode)
        assert statuses.count(0) == 1, statuses
        assert not list(p.glob(".pebble-init*"))
        expect_discover(blood, p, p)

        p = case("not-found")
        fails(blood, p, "discover")
        assert snapshot(p) == {}

        if go is not None:
            b = case("blood-v2")
            g = case("go-v2")
            for p in (b, g):
                (p / "asset.bin").write_bytes(b"\x00\xffdata")
            ok(blood, b, "init")
            ok(go, g, "init")
            assert snapshot(b) == snapshot(g), (snapshot(b), snapshot(g))
            expect_discover(blood, g, g)
            assert ok(go, b, "branch") == b"* main\n"
            assert b"Verified 0 stored objects" in ok(go, b, "fsck")
            assert b"On branch main" in ok(go, b, "status")
            ok(go, b, "config", "user.name", "Synthetic Test")
            ok(go, b, "config", "user.email", "test@example.invalid")
            ok(go, b, "add", "asset.bin")
            ok(go, b, "commit", "-m", "Synthetic fixture")
            ok(go, b, "branch", "feature/one")
            ok(go, b, "checkout", "feature/one")
            expect_discover(blood, b, b, "heads/feature/one")
            assert b"Verified " in ok(go, b, "fsck")
    print(f"PASS: {count} disposable scenarios; " + ("pinned Go cross-tool parity enabled" if go else "Go cross-tool tests skipped"))


if __name__ == "__main__":
    main()
