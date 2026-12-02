"""What if a category term were removed? Count the items and risks that would change, before editing config/categories.csv.

A checking tool, not part of the weekly run (like check_terms.py). It does not
change any file of config/ or data/clean/; it only reports what a removal would do.

Input: data/clean/items_tagged.csv (from categorize.py; column category_terms)
joined with data/item_topics.csv, filtered as in trends.py and risks.py (items
out of scope by decision are left out), and config/risk_register.csv.

Rules:

- A scenario is one term or all terms removed together, written
  "category=term" as in config/categories.csv (same as check_terms.py).
  Each term given is tested alone, and, when several are given, all together.
- The categories of an item are rebuilt from its category_terms column the way
  categorize.py builds them: a category is kept when it still has at least
  --min-terms different terms (use the same value as in the categorize.py run
  that made the file). The rebuild with nothing removed must reproduce the
  file's `categories` column; if it does not, the run stops.
- An item loses a category when, after the removal, that category has fewer
  than --min-terms terms. An item left with no category gets "none".
- Risks are counted as in risks.py (--match all|any, the register's
  categories and extra_terms), before and after the removal.
- Nothing is judged: the output only says how many items and how much of
  each category or risk would go. Whether a term is worth removing is a
  decision for config/categories.csv.

Outputs (folder --out-dir, default data/what_if/):

- term_effect.csv: scenario, category, items_with_category, items_losing_category,
  share_lost_% (of the category's items), items_with_term, lost_by_source
- risk_effect.csv: scenario, risk_id, risk, items_now, items_after, items_lost, share_lost_%
- lost_items.csv: every item that loses a category, with the scenario and category
  (id, source_type, date, title, url): the trace of the counts

Examples:
    python tools/what_if_terms.py --drop "privacy and data=privacy"
    python tools/what_if_terms.py --drop "screen time and play=sleep" --drop "screen time and play=smartphone*" --match any
    python tools/what_if_terms.py --out-dir /tmp/what_if
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

# The pipeline scripts this tool reuses are in pipeline/ (run from the project folder).
sys.path.insert(0, "pipeline")
from categorize import MIN_TERMS, NO_CATEGORY  # noqa: E402
from check_terms import parse_check  # noqa: E402  (tools/check_terms.py)
from risks import matching_items  # noqa: E402
from trends import load_items  # noqa: E402

# Input files.
ITEMS_FILE = Path("data/clean/items_tagged.csv")
TOPICS_FILE = Path("data/item_topics.csv")
REGISTER_FILE = Path("config/risk_register.csv")
OUT_DIR = Path("data/what_if")
# Name of the scenario that removes every term given together.
ALL_TOGETHER = "all terms together"


def parse_terms(text):
    """Turn 'cat: t1, t2 | cat2: t3' (the category_terms column) into {category: {terms}}."""
    found = {}
    for part in str(text).split(" | "):
        category, _, terms = part.partition(": ")
        if category and terms:
            found[category] = {term.strip() for term in terms.split(", ")}
    return found


def new_categories(found, dropped, min_terms):
    """Return the categories left after removing the (category, term) pairs in `dropped`, as the file writes them."""
    kept = [category for category, terms in found.items()
            if len({term for term in terms if (category, term) not in dropped}) >= min_terms]
    return "; ".join(kept) if kept else NO_CATEGORY


def check_unknown(drops, found_all):
    """Stop when a term to remove is not a term of its category anywhere in the data (typo or wrong spelling)."""
    seen = {(category, term) for found in found_all for category, terms in found.items() for term in terms}
    unknown = [f"{category}={term}" for category, term in drops if (category, term) not in seen]
    if unknown:
        raise SystemExit(f"No item has these terms (spelling must match config/categories.csv): {unknown}")


def scenario_effect(items, found_all, base, scenario, dropped, min_terms):
    """Return (the new categories of every item, the rows of the items that lose a category)."""
    after = pd.Series([new_categories(found, dropped, min_terms) for found in found_all], index=items.index)
    lost = []
    for position, (before_text, after_text) in enumerate(zip(base, after)):
        before_set = set(before_text.split("; ")) - {NO_CATEGORY}
        for category in sorted(before_set - set(after_text.split("; "))):
            lost.append((position, category))
    rows = pd.DataFrame(lost, columns=["position", "category"])
    if rows.empty:
        return after, pd.DataFrame(columns=["category", "scenario", "id", "source_type", "date", "title", "url"])
    rows = rows.assign(scenario=scenario, id=items["id"].iloc[rows["position"]].values,
                       source_type=items["source_type"].iloc[rows["position"]].values,
                       date=items["date"].iloc[rows["position"]].dt.strftime("%Y-%m-%d").values,
                       title=items["title"].iloc[rows["position"]].values, url=items["url"].iloc[rows["position"]].values)
    return after, rows.drop(columns="position")


def main():
    """Read the options, test each removal alone and all together, write the three tables, print a summary."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--in", dest="items", default=str(ITEMS_FILE), help=f"tagged items (default: {ITEMS_FILE})")
    parser.add_argument("--topics", default=str(TOPICS_FILE), help=f"topic of each item (default: {TOPICS_FILE})")
    parser.add_argument("--register", default=str(REGISTER_FILE), help=f"risk register (default: {REGISTER_FILE})")
    parser.add_argument("--out-dir", default=str(OUT_DIR), help=f"output folder (default: {OUT_DIR})")
    parser.add_argument("--drop", action="append", required=True, help="a term to remove, written category=term; repeat for several")
    parser.add_argument("--min-terms", type=int, default=MIN_TERMS, help=f"terms a category needs, as in categorize.py (default: {MIN_TERMS})")
    parser.add_argument("--match", choices=["all", "any"], default="all", help="how risks match categories, as in risks.py (default: all)")
    parser.add_argument("--keep-out-of-scope", action="store_true", help="keep the items that have a value in the `scope` column of the topics file")
    args = parser.parse_args()

    for needed in [args.items, args.topics, args.register]:
        if not Path(needed).exists():
            raise SystemExit(f"File not found: {needed}")
    drops = [parse_check(check) for check in args.drop]
    items, n_out = load_items(args.items, args.topics, args.keep_out_of_scope)
    found_all = [parse_terms(text) for text in items["category_terms"]]
    check_unknown(drops, found_all)
    base = [new_categories(found, set(), args.min_terms) for found in found_all]
    mismatch = int((pd.Series(base, index=items.index) != items["categories"]).sum())
    if mismatch:
        raise SystemExit(f"{mismatch} items: rebuilt categories differ from the file; use the --min-terms of the categorize.py run.")
    register = pd.read_csv(args.register, dtype=str, keep_default_na=False)
    print(f"Items used: {len(items)} ({n_out} out of scope left out); terms to test: {len(drops)}")

    scenarios = {f"{category}={term}": {(category, term)} for category, term in drops}
    if len(drops) > 1:
        scenarios[ALL_TOGETHER] = set(drops)
    risk_now = {risk["risk_id"]: len(matching_items(items, risk, args.match)) for _, risk in register.iterrows()}
    effect_rows, risk_rows, lost_parts = [], [], []
    for name, dropped in scenarios.items():
        after, lost = scenario_effect(items, found_all, base, name, dropped, args.min_terms)
        lost_parts.append(lost)
        have = items["categories"].str.split("; ").explode().value_counts()
        for category in sorted({category for category, _ in dropped}):
            gone = lost[lost["category"] == category] if len(lost) else lost
            terms = {term for cat, term in dropped if cat == category}
            with_term = sum(1 for found in found_all if terms & found.get(category, set()))
            by_source = "; ".join(f"{source} {count}" for source, count in gone["source_type"].value_counts().sort_index().items()) if len(gone) else ""
            effect_rows.append({"scenario": name, "category": category, "items_with_category": int(have.get(category, 0)),
                                "items_losing_category": len(gone), "share_lost_%": round(100 * len(gone) / max(have.get(category, 0), 1), 1),
                                "items_with_term": with_term, "lost_by_source": by_source})
        changed = items.assign(categories=after)
        for _, risk in register.iterrows():
            now, then = risk_now[risk["risk_id"]], len(matching_items(changed, risk, args.match))
            risk_rows.append({"scenario": name, "risk_id": risk["risk_id"], "risk": risk["risk"], "items_now": now, "items_after": then,
                              "items_lost": now - then, "share_lost_%": round(100 * (now - then) / now, 1) if now else 0.0})

    effect, risks = pd.DataFrame(effect_rows), pd.DataFrame(risk_rows)
    lost_items = pd.concat(lost_parts, ignore_index=True)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    effect.to_csv(out / "term_effect.csv", index=False)
    risks.to_csv(out / "risk_effect.csv", index=False)
    lost_items.to_csv(out / "lost_items.csv", index=False)

    pd.set_option("display.width", 220, "display.max_colwidth", 50)
    print("\nItems that would lose the category:")
    print(effect.to_string(index=False))
    print("\nRisks whose item count would change:")
    print(risks[risks["items_lost"] > 0].drop(columns="risk").to_string(index=False))
    print(f"\nWrote {len(effect)} rows -> {out / 'term_effect.csv'}, {len(risks)} rows -> {out / 'risk_effect.csv'}, "
          f"{len(lost_items)} rows -> {out / 'lost_items.csv'}")


if __name__ == "__main__":
    main()
