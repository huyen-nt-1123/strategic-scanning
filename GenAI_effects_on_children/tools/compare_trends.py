"""Compare two runs of trends.py (e.g. with and without --exclude-url) and say what changed.

A checking tool, run by hand (not part of the weekly run). It only compares
the files; it does not say which run is right.

Inputs: the weak-signal file and the rising file of run A and of run B
(defaults: the normal run and the run written with the prefix in the
examples of trends.py).

Prints and writes:

1. weak signals in both runs, only in A, only in B (counts and the lists).
2. category shares in the recent window in A and B, and the difference.
3. for the --top terms of A's rising table (biggest change), their share
   change and rank in A and in B (rank empty when B no longer has the term).

Output files in --out-dir (default data/signal_check/): weak_compare.csv
(unit, kind, in_a, in_b) and rising_compare.csv (kind, unit, change_a,
rank_a, change_b, rank_b).

Examples:
    python tools/compare_trends.py
    python tools/compare_trends.py --b-prefix data/trends_zenodo_out --b-weak data/weak_zenodo_out.csv --top 30
"""

import argparse
from pathlib import Path

import pandas as pd

# Run A: the normal run of trends.py. Run B: a second run to compare with.
A_PREFIX, A_WEAK = "data/trends", "data/weak_signals.csv"
B_PREFIX, B_WEAK = "data/trends_no_zenodo", "data/weak_signals_no_zenodo.csv"


def ranked(rising, kind):
    """Return the change and rank (1 = biggest change) of every unit of one kind, indexed by unit."""
    table = rising[rising["kind"] == kind].set_index("unit")[["change"]].copy()
    table["rank"] = table["change"].rank(ascending=False, method="first").astype(int)
    return table


def main():
    """Read the two runs, compare weak signals, categories and top terms, write two tables."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--a-prefix", default=A_PREFIX, help=f"run A: start of the trend file names (default: {A_PREFIX})")
    parser.add_argument("--a-weak", default=A_WEAK, help=f"run A: weak signals file (default: {A_WEAK})")
    parser.add_argument("--b-prefix", default=B_PREFIX, help=f"run B: start of the trend file names (default: {B_PREFIX})")
    parser.add_argument("--b-weak", default=B_WEAK, help=f"run B: weak signals file (default: {B_WEAK})")
    parser.add_argument("--out-dir", default="data/signal_check", help="folder for the two tables (default: data/signal_check)")
    parser.add_argument("--top", type=int, default=20, help="terms of A's table to follow, biggest change first (default: 20)")
    args = parser.parse_args()

    weak_a, weak_b = pd.read_csv(args.a_weak), pd.read_csv(args.b_weak)
    rising_a, rising_b = pd.read_csv(f"{args.a_prefix}_rising.csv"), pd.read_csv(f"{args.b_prefix}_rising.csv")

    key = lambda table: set(zip(table["kind"], table["unit"]))
    in_a, in_b = key(weak_a), key(weak_b)
    weak = pd.DataFrame(sorted(in_a | in_b), columns=["kind", "unit"])
    weak["in_a"] = [row in in_a for row in zip(weak["kind"], weak["unit"])]
    weak["in_b"] = [row in in_b for row in zip(weak["kind"], weak["unit"])]
    print(f"Weak signals: {len(in_a)} in A, {len(in_b)} in B, {len(in_a & in_b)} in both, {len(in_a - in_b)} only in A, {len(in_b - in_a)} only in B")
    for label, mask in [("only in A", weak["in_a"] & ~weak["in_b"]), ("only in B", ~weak["in_a"] & weak["in_b"])]:
        print(f"\n{label}:\n  " + ", ".join(weak.loc[mask, "unit"]))

    cats = pd.DataFrame({
        "share_recent_a": rising_a[rising_a["kind"] == "category"].set_index("unit")["share_recent"],
        "share_recent_b": rising_b[rising_b["kind"] == "category"].set_index("unit")["share_recent"],
    })
    cats["difference"] = (cats["share_recent_b"] - cats["share_recent_a"]).round(2)
    print("\nCategory share in the recent window (%):\n" + cats.to_string())

    terms_a, terms_b = ranked(rising_a, "term"), ranked(rising_b, "term")
    follow = terms_a.sort_values("rank").head(args.top)
    compare = pd.DataFrame({"kind": "term", "change_a": follow["change"], "rank_a": follow["rank"],
                            "change_b": terms_b["change"].reindex(follow.index), "rank_b": terms_b["rank"].reindex(follow.index)})
    compare = compare.rename_axis("unit").reset_index()
    print(f"\nTop {args.top} terms of A, in A and in B:\n" + compare.to_string(index=False))

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    weak.to_csv(out_dir / "weak_compare.csv", index=False)
    compare.to_csv(out_dir / "rising_compare.csv", index=False)
    print(f"\nWrote {len(weak)} rows -> {out_dir}/weak_compare.csv, {len(compare)} rows -> {out_dir}/rising_compare.csv")


if __name__ == "__main__":
    main()
