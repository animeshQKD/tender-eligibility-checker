r"""
split_sets.py - the fixed rule that splits the new bids into development and held out (DECISIONS.md, D7),
decided before any of them is probed:

    sort the new bids by SHA-256("tec-split-2026-12-07:" + bid number); the first DEV_COUNT are development,
    the rest are held out.

The result depends only on the bid numbers, not on the computer or Python version.

    python split_sets.py          writes documents\sets.json and prints the two lists

IIM Indore and CAG are development bids of Phase 0; ICMR (goods) is a reading test only.
"""
import hashlib
import json
import os
import sys

SALT = "tec-split-2026-12-07:"
DEV_COUNT = 6
PHASE0_DEVELOPMENT = ["GEM/2026/B/7268408", "GEM/2026/B/7559918"]
READING_TEST = ["GEM/2026/B/7885661"]
NEW_BIDS = ["GEM/2026/B/8022385", "GEM/2026/B/8352250", "GEM/2026/B/8352832"] + [
    f"GEM/2026/B/{n}" for n in ("8035522", "8119822", "8142674", "8161865", "8239114", "8273674", "8279637",
                                "8285498", "8294654", "8331477", "8336420", "8343945", "8346883", "8347957",
                                "8348405")]


def split(bids=NEW_BIDS, dev_count=DEV_COUNT):
    if len(set(bids)) != len(bids):
        raise ValueError("a bid is listed twice")
    order = sorted(bids, key=lambda b: hashlib.sha256((SALT + b).encode()).hexdigest())
    return order[:dev_count], order[dev_count:]


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    root = args[0] if args else "documents"
    dev, held = split()
    sets = {"rule": f"sort by SHA-256('{SALT}' + bid number); first {DEV_COUNT} development, the rest held out",
            "development": PHASE0_DEVELOPMENT + dev, "held_out": held, "reading_test": READING_TEST}
    missing = [b for b in NEW_BIDS + PHASE0_DEVELOPMENT + READING_TEST
               if not os.path.isdir(os.path.join(root, b.replace("/", "-")))]
    with open(os.path.join(root, "sets.json"), "w", encoding="utf-8") as f:
        json.dump(sets, f, indent=1)
    print("development (" + str(len(sets["development"])) + "):\n  " + "\n  ".join(sets["development"]))
    print("held out (" + str(len(held)) + "):\n  " + "\n  ".join(held))
    if missing:
        print("folders not found: " + ", ".join(missing))
    return 0


if __name__ == "__main__":
    sys.exit(main())
