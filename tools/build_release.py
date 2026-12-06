"""Архив релиза, его sha256 и манифест с версиями программ: python3 tools/build_release.py ТЕГ КАТАЛОГ"""
import hashlib, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "n.ui"))
from nui import suite  # noqa: E402


def main(tag: str, out: str) -> None:
    os.makedirs(out, exist_ok=True)
    name = f"n.suite-{tag}.tar.gz"
    path = os.path.join(out, name)
    subprocess.run(["git", "archive", "--format=tar.gz", f"--prefix=n.suite-{tag}/", "-o", path, "HEAD"], cwd=ROOT, check=True)
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    with open(path + ".sha256", "w", encoding="utf-8") as f:
        f.write(f"{digest}  {name}\n")
    versions = {c: suite.source_version(ROOT, c) for c in suite.components()}
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"tag": tag, "archive": name, "sha256": digest, "suite_version": open(os.path.join(ROOT, "VERSION"), encoding="utf-8").read().strip(), "versions": versions}, f, indent=2)


if __name__ == "__main__":
    main(*sys.argv[1:3])
