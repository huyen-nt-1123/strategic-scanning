"""Test what lies behind a term or a topic that trends.py reported as rising.

A checking tool, run by hand (not part of the weekly run, like check_terms.py
and inspect_topics.py). It measures; it does not decide whether a signal is
real. Give it terms (--term) and/or topics (--topic); each is a "unit".

Input: data/clean/items_tagged.csv and data/item_topics.csv, the same
items, scope rule (--keep-out-of-scope) and windows (--recent-months,
--baseline-months, counted back from the newest item) as trends.py.

Units:

- a term, matched like every word list (whole words, any case, * = any
  ending, a space or hyphen matches either) in the fields of --fields
  (default title,text). "child-safety" also finds "child safety". A term
  as trends.py writes it is also found ("children data" finds "children's data").
- a web address part (--url), e.g. a site or a DOI prefix: the items whose
  url contains it (plain text, any case).
- a topic, by its number in the last cluster.py run (data/topics.csv);
  numbers change when cluster.py is rerun.
- "(all items)" is added as a reference: the same figures for every item.

Outputs (folder --out-dir, default data/signal_check/; distinctive_terms.csv is empty without --distinctive):

1. windows.csv: unit, source_type, window, items, window_items (items of that
   source type in the window), share (% of window_items). Shows whether a
   rise comes from one source type, e.g. abstracts of peer-reviewed items.
2. categories.csv: unit, window, category, items, unit_items, share (% of the
   unit's items in that window that carry the category; an item can have
   several; "none" = no category). Shows whether the known categories
   already cover the unit.
3. clinical.csv: unit, window (baseline, recent, and "all" = every date), items, clinical_in_title (items with a term of
   config/clinical_terms.csv in the title; clean.py rejects those),
   clinical_in_text_only (a term in the text but not in the title).
4. distinctive_terms.csv (only with --distinctive N): for each term, web
   address or topic unit (not the reference), the N words or two-word phrases
   most over-represented in its items compared with all other items. A term
   counts once per item, found by the same word rule as trends.py (fields
   --fields). Columns: unit, term, items_in_unit, share_in_unit (%),
   items_elsewhere, share_elsewhere (%), ratio = share_in_unit divided by
   (items_elsewhere + 1) / (other items + 1) (the +1 keeps a term absent
   elsewhere from dividing by zero), title_items_in_unit and
   title_items_elsewhere (items with the term in the TITLE, which is where
   clean.py applies the clinical rule: they show how many items a title rule
   on that term would reject inside and outside the unit), in_clinical_list
   (a word of the term is matched by the clinical word list). Only terms in at least
   --min-items items of the unit are listed. A list of words, not a verdict:
   whether a word belongs in a word list is a decision for config/.
5. samples.csv: --sample-size items of each unit in the recent window, drawn
   at random with a fixed --seed (the same input gives the same sample), with
   date, source_type, categories, topic_name, title and url, for reading.

Nothing is filtered or judged. Counts per window are small for rare units:
read them as counts, not as proportions you can rely on.

Examples:
    python tools/check_signals.py --term harm,unsafe,child-safety
    python tools/check_signals.py --topic 0,1,27,39 --sample-size 20
    python tools/check_signals.py --term examined,evidence,synthesis --fields title
    python tools/check_signals.py --topic 0 --distinctive 40 --out-dir data/signal_check_topic0
    python tools/check_signals.py --url zenodo --sample-size 20
    python tools/check_signals.py --term unsafe --out-dir /tmp/signal_check
"""

import argparse
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

# The pipeline scripts this tool reuses are in pipeline/ (run from the project folder).
sys.path.insert(0, "pipeline")
import common  # noqa: E402
import trends  # noqa: E402

# Folder the tables are written to.
OUT_DIR = Path("data/signal_check")
# Word list of clinical terms, the one clean.py applies to titles.
CLINICAL_FILE = Path("config/clinical_terms.csv")
# Unit added to every run as a comparison.
REFERENCE = "(all items)"
# Window names in the order they are shown.
WINDOWS = ["baseline", "recent"]


def split_list(value):
    """Turn 'a,b, c' into ['a', 'b', 'c']."""
    return [part.strip() for part in value.split(",") if part.strip()]


def find_units(items, terms, topics, urls, fields):
    """Return {unit name: table of the items in it}, the reference first."""
    units = {REFERENCE: items}
    text = items[fields].agg(" . ".join, axis=1)
    for term in terms:
        pattern = common.terms_pattern([term])
        # Also find the term the way trends.py writes it ("children's data" -> "children data"), so its terms can be checked.
        units[f"term: {term}"] = items[text.apply(lambda value: bool(pattern.search(value)) or term.lower() in trends.terms_of(value, set()))]
    for part in urls:
        units[f"url: {part}"] = items[items["url"].str.contains(part, case=False, regex=False)]
    for number in topics:
        selected = items[items["topic"] == number]
        names = ", ".join(sorted(set(selected["topic_name"]))) or "no item"
        units[f"topic {number}: {names}"] = selected
    return units


def window_table(units, window_sizes):
    """Count each unit's items per source type and window."""
    rows = []
    for unit, table in units.items():
        counts = table.groupby(["source_type", "window"]).size()
        for (source_type, window), size in window_sizes.items():
            if window in WINDOWS:
                items = int(counts.get((source_type, window), 0))
                rows.append((unit, source_type, window, items, size, round(100 * items / size, 1)))
    return pd.DataFrame(rows, columns=["unit", "source_type", "window", "items", "window_items", "share"])


def category_table(units):
    """Count each unit's items per category and window."""
    rows = []
    for unit, table in units.items():
        for window in WINDOWS:
            selected = table[table["window"] == window]
            counts = selected["categories"].str.split("; ").explode().value_counts().sort_index()
            for category, items in counts.items():
                rows.append((unit, window, category, items, len(selected), round(100 * items / len(selected), 1)))
    return pd.DataFrame(rows, columns=["unit", "window", "category", "items", "unit_items", "share"])


def clinical_table(units, pattern):
    """Count each unit's items with a clinical term in the title, or in the text only."""
    rows = []
    for unit, table in units.items():
        in_title = table["title"].apply(lambda value: bool(pattern.search(value))).astype(bool)
        in_text = table["text"].apply(lambda value: bool(pattern.search(value))).astype(bool)
        for window in WINDOWS + ["all"]:
            here = pd.Series(True, index=table.index) if window == "all" else table["window"] == window
            rows.append((unit, window, int(here.sum()), int((here & in_title).sum()), int((here & in_text & ~in_title).sum())))
    return pd.DataFrame(rows, columns=["unit", "window", "items", "clinical_in_title", "clinical_in_text_only"])


def distinctive_table(items, units, n, min_items, fields, clinical_pattern):
    """List, for each unit, the n terms most over-represented in its items compared with all the other items."""
    text = items[fields].agg(" . ".join, axis=1).apply(lambda value: trends.terms_of(value, set()))
    titles = items["title"].apply(lambda value: trends.terms_of(value, set()))
    rows = []
    for unit, table in units.items():
        if unit == REFERENCE:
            continue
        inside = items["id"].isin(table["id"])
        n_in, n_out = int(inside.sum()), int((~inside).sum())
        in_count = Counter(term for terms in text[inside] for term in terms)
        out_count = Counter(term for terms in text[~inside] for term in terms)
        title_in = Counter(term for terms in titles[inside] for term in terms)
        title_out = Counter(term for terms in titles[~inside] for term in terms)
        found = []
        for term, count in in_count.items():
            if count >= min_items:
                ratio = (count / n_in) / ((out_count[term] + 1) / (n_out + 1))
                found.append((ratio, count, term))
        for ratio, count, term in sorted(found, key=lambda row: (-row[0], -row[1], row[2]))[:n]:
            rows.append((unit, term, count, round(100 * count / n_in, 1), out_count[term], round(100 * out_count[term] / n_out, 1),
                         round(ratio, 1), title_in[term], title_out[term], bool(clinical_pattern.search(term))))
    columns = ["unit", "term", "items_in_unit", "share_in_unit", "items_elsewhere", "share_elsewhere", "ratio",
               "title_items_in_unit", "title_items_elsewhere", "in_clinical_list"]
    return pd.DataFrame(rows, columns=columns)


def sample_table(units, size, seed):
    """Draw a fixed random sample of each unit's recent items."""
    columns = ["date", "source_type", "categories", "topic_name", "title", "url"]
    parts = []
    for unit, table in units.items():
        if unit == REFERENCE:
            continue
        recent = table[table["window"] == "recent"].sort_values("id")
        chosen = recent.sample(n=min(size, len(recent)), random_state=seed).sort_values(["date", "id"])
        parts.append(chosen[columns].assign(unit=unit))
    if not parts:
        return pd.DataFrame(columns=["unit"] + columns)
    result = pd.concat(parts, ignore_index=True)
    result["date"] = result["date"].dt.strftime("%Y-%m-%d")
    return result[["unit"] + columns]


def main():
    """Read the options, measure each unit, write the tables and print them."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--in", dest="items", default=str(trends.ITEMS_FILE), help=f"tagged items (default: {trends.ITEMS_FILE})")
    parser.add_argument("--topics", default=str(trends.TOPICS_FILE), help=f"topic of each item (default: {trends.TOPICS_FILE})")
    parser.add_argument("--out-dir", default=str(OUT_DIR), help=f"folder for the tables (default: {OUT_DIR})")
    parser.add_argument("--term", default="", help="terms to check, comma-separated")
    parser.add_argument("--url", default="", help="parts of a web address to check, comma-separated (e.g. zenodo)")
    parser.add_argument("--topic", default="", help="topic numbers to check, comma-separated (from data/topics.csv)")
    parser.add_argument("--fields", default="title,text", help="fields a term is searched in (default: title,text)")
    parser.add_argument("--keep-out-of-scope", action="store_true", help="keep the items that have a value in the `scope` column of the topics file")
    parser.add_argument("--recent-months", type=int, default=3, help="recent window, as in trends.py (a judgement call, default: 3)")
    parser.add_argument("--baseline-months", type=int, default=12, help="baseline window, as in trends.py (a judgement call, default: 12)")
    parser.add_argument("--clinical", default=str(CLINICAL_FILE), help=f"clinical word list (default: {CLINICAL_FILE})")
    parser.add_argument("--distinctive", type=int, default=0, help="also list the N most distinctive terms of each unit (default: 0 = off)")
    parser.add_argument("--min-items", type=int, default=5, help="distinctive terms: fewest items of the unit holding the term - a judgement call (default: 5)")
    parser.add_argument("--sample-size", type=int, default=10, help="recent items drawn per unit (default: 10)")
    parser.add_argument("--seed", type=int, default=0, help="seed of the random sample (default: 0)")
    args = parser.parse_args()

    terms, topics, urls = split_list(args.term), split_list(args.topic), split_list(args.url)
    if not terms and not topics and not urls:
        raise SystemExit("Give at least one --term, --topic or --url.")
    items, n_out = trends.load_items(args.items, args.topics, args.keep_out_of_scope)
    latest, recent_start, baseline_start = trends.assign_windows(items, args.recent_months, args.baseline_months)
    items["categories"] = items["categories"].replace("", "none")
    print(f"{len(items)} items used ({n_out} out of scope left out); newest {latest:%Y-%m-%d}; "
          f"recent window after {recent_start:%Y-%m-%d}, baseline after {baseline_start:%Y-%m-%d}")

    units = find_units(items, terms, topics, urls, split_list(args.fields))
    window_sizes = items.groupby(["source_type", "window"]).size()
    tables = {
        "windows": window_table(units, window_sizes),
        "categories": category_table(units),
        "clinical": clinical_table(units, common.terms_pattern(common.load_terms(args.clinical))),
        "samples": sample_table(units, args.sample_size, args.seed),
    }
    for unit, table in units.items():
        if unit != REFERENCE and table.empty:
            print(f"{unit}: no item in scope (items out of scope by decision are left out; --keep-out-of-scope keeps them)")
    tables["distinctive_terms"] = pd.DataFrame()  # written empty without --distinctive, so an old file is not left behind
    if args.distinctive > 0:
        tables["distinctive_terms"] = distinctive_table(items, units, args.distinctive, args.min_items, split_list(args.fields),
                                                        common.terms_pattern(common.load_terms(args.clinical)))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pd.set_option("display.width", 220)
    for name, table in tables.items():
        table.to_csv(out_dir / f"{name}.csv", index=False)

    print("\n1. Items per source type and window (share = % of that source type's items in the window)")
    print(tables["windows"].pivot_table(index=["unit", "source_type"], columns="window", values=["items", "share"])
          .reindex(columns=["items", "share"], level=0).to_string(max_colwidth=60))
    print("\n2. Share (%) of each unit's items that carry each category")
    wide = tables["categories"].pivot_table(index="unit", columns=["window", "category"], values="share", fill_value=0)
    for window in WINDOWS:
        if window in wide.columns.get_level_values(0):
            print(f"-- {window}")
            print(wide[window].T.to_string(max_colwidth=40))
    print("\n3. Clinical terms (config/clinical_terms.csv)")
    print(tables["clinical"].to_string(index=False, max_colwidth=60))
    if args.distinctive > 0:
        print(f"\n4. Most distinctive terms ({args.distinctive} per unit, in at least {args.min_items} items of the unit)")
        print(tables["distinctive_terms"].to_string(index=False, max_colwidth=40))
    print(f"\nWrote {len(tables)} tables to {out_dir}/ (samples.csv has {len(tables['samples'])} items to read)")


if __name__ == "__main__":
    main()
