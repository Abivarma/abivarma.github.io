"""Reproduces every failure in this folder, and then the fix.   python run.py   or   python run.py 7"""
import importlib
import pathlib
import sys

FILES = sorted(p.stem for p in (pathlib.Path(__file__).parent / "failures").glob("f[0-9]*.py"))


def main(wanted):
    for name in FILES:
        number = int(name[1:3])
        if wanted and number not in wanted:
            continue
        m = importlib.import_module(f"failures.{name}")
        print(f"\n{number:>2}  {m.TITLE}")
        print(f"    fails  {m.fails()}   ({m.BUG})")
        print(f"    fixed  {m.fixed()}   ({m.FIX})")
    print()


if __name__ == "__main__":
    main({int(a) for a in sys.argv[1:]})
