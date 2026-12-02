"""Measure trends and weak signals: counts per month, and what rises in the recent window.

Inputs: data/clean/items_tagged.csv (from categorize.py: text, tags, source
type, weight) and data/item_topics.csv (from cluster.py: topic and scope of
each item). The two files must hold the same item ids; the run stops if they
don't (it means cluster.py was not rerun after categorize.py).

Items out of scope by decision (a `scope` value in item_topics.csv, recorded
with inspect_topics.py --mark-out-of-scope) are left out and counted, unless
--keep-out-of-scope is given.

With --exclude-url PART (comma-separated, e.g. zenodo), items whose url
contains the text (any case) are also left out. Each one is written, with
the reason, to <prefix>_excluded.csv (id, source_type, date, title, url,
reason); the file is written even when empty. Which sites to leave out is a
decision, not a rule of the script: the default is none.

Three outputs:

1. trends_monthly.csv: one row per month, dimension and value. Dimensions:
   "all", source_type, category, pestle, age_band. An item with two
   categories counts once in each (so categories of one month add up to more
   than the month's items); the same for its PESTLE letters. An item with
   no category gets category "none" and PESTLE "none". Columns:
   items (count), weighted (sum of the source weights, see
   config/source_weights.csv), weighted_share (% of the month's weighted
   total), partial_month (True for the month of the newest item, when that
   month is not over in the file).

2. trends_rising.csv: every unit compared between two windows. A unit is
   - a term: one word, or two words that follow each other, from the fields
     chosen with --fields. Words are lower-cased, a final "'s" removed, and
     scikit-learn's list of common English words (plus --ignore) left out.
     Nothing is done about plurals. A term counts once per item.
   - a category of categorize.py (including "none"),
   - a topic of cluster.py (topic_name; topic -1 is the outliers).
   Windows are measured back from the newest item of the input, not from
   today, so the same input always gives the same output:
   recent = the last --recent-months months; baseline = the --baseline-months
   months before that. Older items are only used for first_seen.
   Columns: items_baseline, items_recent, share_baseline and share_recent
   (weighted: % of the window's weighted total, so a window with more items
   does not rise by itself), change (share points), ratio (share_recent /
   share_baseline, empty when the unit is absent from the baseline),
   status ("new in recent window", "up", "down", "flat"), source_types_recent
   and n_source_types_recent, first_seen (whole file), example_title (the
   newest recent item), months_recent (in how many different months of the
   recent window the unit appears), p_value (one-sided Fisher exact test on
   item counts: the chance of seeing at least this many recent items if the
   unit were as common in the recent window as in the baseline; small = hard
   to explain by chance) and q_value (the p_value corrected for the number of
   units compared, Benjamini-Hochberg; thousands of terms are compared, so
   a q_value near 1 means the rise is within what chance gives). Units in fewer than --min-items items over the two
   windows are left out (categories and topics are always kept).

3. weak_signals.csv: the terms and topics (not categories, not outliers) of
   table 2 that are at the same time
   - still rare: in --weak-min to --weak-max items of the recent window,
   - rising: absent from the baseline, or ratio >= --min-ratio,
   - unlikely to be chance: p_value <= --max-p (not corrected for the number
     of terms compared; --max-p 1 switches this off),
   - lasting: present in at least --min-months different months of the recent
     window (one burst of coverage in a single month is not enough),
   - seen in at least --min-source-types source types in the recent window.
   --weak-term-type limits the terms to two-word phrases (default, decided 2 Dec:
   single words gave noise such as month names and non-English words), to single
   words, or both. Sorted by kind (topics first), then p_value, then recent items.
   A topic is rare by the same item count as a term.

Bias to keep in mind when reading the output (measured, not corrected):
peer-reviewed and preprint items have an abstract, news and policy items only
a headline. With --fields title,text most terms come from abstracts, and a
term needs to fit in a headline to reach a second source type. --fields title
compares every source on headlines only.

Chance check (--null-runs N, default 0 = off): the dates are shuffled among the
items N times (window sizes kept), and the same weak-signal rules are applied
to each shuffled copy. The numbers found are written to <prefix>_null.csv and
summarised in the printout, next to the number found in the real data (each
row also holds the weak-signal settings and the real count; with
--null-runs 0 the file is written empty, so an old check is not left behind): they
show how many weak signals chance alone gives with these rules (--null-seed
fixes the shuffles, so the same input gives the same numbers).

Every threshold (--recent-months, --baseline-months, --min-items, --weak-min,
--weak-max, --min-ratio, --max-p, --min-months, --min-source-types) is a
judgement call. The weak signals are leads to read, not findings: with this
many terms compared, a few pass --max-p by chance alone.

Examples:
    python pipeline/trends.py
    python pipeline/trends.py --exclude-url zenodo --out-prefix data/trends_no_zenodo --weak-out data/weak_signals_no_zenodo.csv
    python pipeline/trends.py --fields title
    python pipeline/trends.py --recent-months 6 --baseline-months 12 --min-ratio 1.5
    python pipeline/trends.py --weak-term-type phrases
    python pipeline/trends.py --max-p 1 --min-months 1
    python pipeline/trends.py --null-runs 20
    python pipeline/trends.py --weak-max 15 --min-source-types 3 --show 30
    python pipeline/trends.py --keep-out-of-scope --out-prefix /tmp/trends --weak-out /tmp/weak.csv
"""

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import fisher_exact
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

# Input files, written by categorize.py and cluster.py.
ITEMS_FILE = Path("data/clean/items_tagged.csv")
TOPICS_FILE = Path("data/item_topics.csv")
# Output files: <prefix>_monthly.csv and <prefix>_rising.csv, then the weak signals.
OUT_PREFIX = "data/trends"
WEAK_FILE = Path("data/weak_signals.csv")
# The tag columns counted per month. Categories are "; "-separated; PESTLE is a string of letters.
DIMENSIONS = ["source_type", "category", "pestle", "age_band"]
# Common English words that say nothing about a subject (a general list, not built from this data).
STOPWORDS = set(ENGLISH_STOP_WORDS)
# A word starts with a letter and can hold figures, apostrophes and hyphens ("k-12", "gpt-4").
WORD = r"[a-z][a-z0-9'-]*"
# Two words only make a term when none of this is between them (same rule as scan_topics.py).
CHUNK_BREAK = r"[.!?;:,|()\[\]\"“”]|\s[-–—]\s"
# cluster.py's topic number for the outliers: not a topic, so never a weak signal.
OUTLIER_TOPIC = "-1"


def load_items(items_path, topics_path, keep_out_of_scope):
    """Join the tagged items with their topic; return (items kept, number of out-of-scope items left out)."""
    items = pd.read_csv(items_path, dtype=str, keep_default_na=False)
    topics = pd.read_csv(topics_path, dtype=str, keep_default_na=False)
    missing = set(items["id"]) ^ set(topics["id"])
    if missing:
        raise SystemExit(f"{len(missing)} ids are in only one of {items_path} and {topics_path}: rerun cluster.py first.")
    items = items.merge(topics[["id", "topic", "topic_name", "label", "scope"]], on="id", how="left")
    items["weight"] = items["weight"].astype(float)
    items["date"] = pd.to_datetime(items["date"])
    out = items["scope"] != ""
    if keep_out_of_scope:
        return items, 0
    return items[~out].reset_index(drop=True), int(out.sum())


def assign_windows(items, recent_months, baseline_months):
    """Add the `month` and `window` columns (baseline, recent or empty); return (newest date, recent start, baseline start)."""
    latest = items["date"].max()
    recent_start = latest - pd.DateOffset(months=recent_months)
    baseline_start = recent_start - pd.DateOffset(months=baseline_months)
    items["month"] = items["date"].dt.strftime("%Y-%m")
    items["window"] = ""
    items.loc[items["date"] > baseline_start, "window"] = "baseline"
    items.loc[items["date"] > recent_start, "window"] = "recent"
    return latest, recent_start, baseline_start


def exclude_urls(items, parts):
    """Split off the items whose url contains one of `parts`; return (kept items, excluded items with a reason)."""
    reason = pd.Series("", index=items.index)
    for part in parts:
        hit = items["url"].str.contains(part, case=False, regex=False) & (reason == "")
        reason[hit] = f"url contains: {part}"
    excluded = items[reason != ""].assign(reason=reason[reason != ""])
    columns = ["id", "source_type", "date", "title", "url", "reason"]
    return items[reason == ""].reset_index(drop=True), excluded[columns].assign(date=excluded["date"].dt.strftime("%Y-%m-%d"))


def values_of(items, dimension):
    """Return one row per item and value of a tag column (an item can have several categories or letters)."""
    if dimension == "category":
        values = items["categories"].str.split("; ")
    elif dimension == "pestle":
        values = items["pestle"].apply(lambda letters: list(letters) if letters else ["none"])
    else:
        values = items[dimension].apply(lambda value: [value])
    table = items[["id", "month", "weight", "source_type"]].join(values.rename("value"))
    table = table.explode("value")
    return table[table["value"].notna() & (table["value"] != "")]


def monthly(items, partial):
    """Count items and weighted items per month for every dimension and value."""
    totals = items.groupby("month")["weight"].sum()
    parts = []
    for dimension in ["all"] + DIMENSIONS:
        table = items.assign(value="all") if dimension == "all" else values_of(items, dimension)
        counts = table.groupby(["month", "value"]).agg(items=("id", "size"), weighted=("weight", "sum")).reset_index()
        counts.insert(1, "dimension", dimension)
        parts.append(counts)
    result = pd.concat(parts, ignore_index=True)
    result["weighted_share"] = (100 * result["weighted"] / result["month"].map(totals)).round(1)
    result["weighted"] = result["weighted"].round(2)
    result["partial_month"] = result["month"] == partial
    return result.sort_values(["dimension", "value", "month"], kind="stable").reset_index(drop=True)


def terms_of(text, ignore):
    """Return the set of terms of a text: its words and its pairs of words."""
    terms = set()
    text = str(text).lower().replace("’", "'").replace("‘", "'")
    for chunk in re.split(CHUNK_BREAK, text):
        words = [word.removesuffix("'s").strip("'-") for word in re.findall(WORD, chunk)]
        keep = [len(word) >= 2 and word not in STOPWORDS and word not in ignore for word in words]
        for i, word in enumerate(words):
            if not keep[i]:
                continue
            terms.add(word)
            if i + 1 < len(words) and keep[i + 1]:
                terms.add(f"{word} {words[i + 1]}")
    return terms


def unit_table(items, fields, ignore):
    """Return one row per item and unit (term, category, topic), with the item's window, date, source and weight."""
    columns = ["id", "date", "window", "weight", "source_type", "title"]
    text = items[fields].agg(" . ".join, axis=1)
    terms = text.apply(lambda value: sorted(terms_of(value, ignore)))
    parts = [
        items[columns].join(terms.rename("unit")).explode("unit").assign(kind="term"),
        items[columns].join(items["categories"].str.split("; ").rename("unit")).explode("unit").assign(kind="category"),
        items[columns].join(items["topic_name"].rename("unit")).assign(kind="topic"),
    ]
    table = pd.concat(parts, ignore_index=True)
    return table[table["unit"].notna() & (table["unit"] != "")]


def benjamini_hochberg(p_values):
    """Correct a series of p-values for the number of tests (Benjamini-Hochberg false discovery rate)."""
    values = p_values.to_numpy()
    order = np.argsort(values, kind="stable")
    ranked = values[order] * len(values) / np.arange(1, len(values) + 1)
    corrected = np.minimum.accumulate(ranked[::-1])[::-1].clip(max=1)
    result = np.empty(len(values))
    result[order] = corrected
    return pd.Series(result, index=p_values.index)


def compare_windows(units, window_totals, window_sizes, min_items, topic_labels):
    """Compare each unit's weighted share in the two windows; return (table, number of terms below min_items)."""
    first_seen = units.groupby(["kind", "unit"])["date"].min()
    units = units[units["window"] != ""]
    keys = ["kind", "unit"]
    counts = units.pivot_table(index=keys, columns="window", values="id", aggfunc="size", fill_value=0)
    weighted = units.pivot_table(index=keys, columns="window", values="weight", aggfunc="sum", fill_value=0)
    counts = counts.reindex(columns=["baseline", "recent"], fill_value=0)
    weighted = weighted.reindex(columns=["baseline", "recent"], fill_value=0)
    result = pd.DataFrame({
        "items_baseline": counts["baseline"],
        "items_recent": counts["recent"],
        "share_baseline": 100 * weighted["baseline"] / window_totals["baseline"],
        "share_recent": 100 * weighted["recent"] / window_totals["recent"],
    })
    keep = (result["items_baseline"] + result["items_recent"] >= min_items) | (result.index.get_level_values("kind") != "term")
    n_left_out = int((~keep).sum())
    result = result[keep].copy()
    result["change"] = result["share_recent"] - result["share_baseline"]
    result["ratio"] = result["share_recent"] / result["share_baseline"].where(result["share_baseline"] > 0)
    n_baseline, n_recent = window_sizes["baseline"], window_sizes["recent"]
    result["p_value"] = [fisher_exact([[r, n_recent - r], [b, n_baseline - b]], alternative="greater")[1]
                         for r, b in zip(result["items_recent"], result["items_baseline"])]
    result["q_value"] = benjamini_hochberg(result["p_value"])
    result["status"] = "flat"
    result.loc[result["change"] > 0, "status"] = "up"
    result.loc[result["change"] < 0, "status"] = "down"
    result.loc[(result["items_baseline"] == 0) & (result["items_recent"] > 0), "status"] = "new in recent window"

    recent = units[units["window"] == "recent"].sort_values(["date", "id"], kind="stable")
    by_unit = recent.groupby(keys)
    result["source_types_recent"] = by_unit["source_type"].agg(lambda s: "; ".join(sorted(set(s))))
    result["n_source_types_recent"] = by_unit["source_type"].nunique()
    result["first_seen"] = first_seen.dt.strftime("%Y-%m-%d")
    result["example_title"] = by_unit["title"].last()
    result["months_recent"] = recent.assign(month=recent["date"].dt.strftime("%Y-%m")).groupby(keys)["month"].nunique()
    result = result.reset_index()
    # Shares, change and ratio are computed unrounded (thresholds are tested on them in
    # weak_signals); they are rounded here only to keep the file readable.
    result["n_source_types_recent"] = result["n_source_types_recent"].fillna(0).astype(int)
    result["source_types_recent"] = result["source_types_recent"].fillna("")
    result["months_recent"] = result["months_recent"].fillna(0).astype(int)
    result.insert(2, "topic_label", result["unit"].map(topic_labels).where(result["kind"] == "topic", ""))
    result = result.sort_values(["kind", "change", "unit"], ascending=[True, False, True], kind="stable").reset_index(drop=True)
    return result, n_left_out


def round_shares(table):
    """Round the share, change and ratio columns for writing and printing."""
    columns = ["share_baseline", "share_recent", "change", "ratio"]
    return table.assign(**{column: table[column].round(2) for column in columns},
                        **{column: table[column].round(4) for column in ["p_value", "q_value"]})


def weak_signals(rising, outlier_names, weak_min, weak_max, min_ratio, min_source_types, max_p, min_months, term_type):
    """Keep the terms and topics that are rare, rising, unlikely to be chance, lasting and seen in enough source types."""
    outliers = (rising["kind"] == "topic") & rising["unit"].isin(outlier_names)
    candidates = rising[rising["kind"].isin(["term", "topic"]) & ~outliers]
    is_phrase = candidates["unit"].str.contains(" ")
    wanted_type = {"both": True, "phrases": is_phrase, "words": ~is_phrase}[term_type]
    candidates = candidates[(candidates["kind"] != "term") | wanted_type]
    is_rising = (candidates["status"] == "new in recent window") | (candidates["ratio"] >= min_ratio)
    result = candidates[
        candidates["items_recent"].between(weak_min, weak_max)
        & is_rising
        & (candidates["n_source_types_recent"] >= min_source_types)
        & (candidates["p_value"] <= max_p)
        & (candidates["months_recent"] >= min_months)
    ]
    return result.sort_values(["kind", "p_value", "items_recent", "unit"],
                              ascending=[False, True, False, True], kind="stable").reset_index(drop=True)


def null_weak_counts(units, items, runs, seed, min_items, topic_labels, outlier_names, weak_args):
    """Count the weak signals found in copies of the data whose dates are shuffled among the items (what chance gives)."""
    ids = items["id"].to_numpy()
    counts = []
    for run in range(runs):
        order = np.random.default_rng(seed + run).permutation(len(items))
        windows = pd.Series(items["window"].to_numpy()[order], index=ids)
        dates = pd.Series(items["date"].to_numpy()[order], index=ids)
        shuffled = units.assign(window=units["id"].map(windows), date=units["id"].map(dates))
        totals = items.assign(window=windows.reindex(ids).to_numpy()).groupby("window")["weight"].sum()
        table, _ = compare_windows(shuffled, totals, windows.value_counts(), min_items, topic_labels)
        counts.append(len(weak_signals(table, outlier_names, *weak_args)))
    return counts


def main():
    """Read the options, load the items, compute the three tables, write them and print a summary."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--in", dest="items", default=str(ITEMS_FILE), help=f"tagged items (default: {ITEMS_FILE})")
    parser.add_argument("--topics", default=str(TOPICS_FILE), help=f"topic of each item (default: {TOPICS_FILE})")
    parser.add_argument("--out-prefix", default=OUT_PREFIX, help=f"start of the two trend file names (default: {OUT_PREFIX})")
    parser.add_argument("--weak-out", default=str(WEAK_FILE), help=f"weak signals file (default: {WEAK_FILE})")
    parser.add_argument("--fields", default="title,text", help="fields the terms are read from, comma-separated (default: title,text)")
    parser.add_argument("--ignore", default="", help="words to leave out on top of the common English words, comma-separated")
    parser.add_argument("--exclude-url", default="", help="leave out items whose url contains one of these texts, comma-separated (default: none)")
    parser.add_argument("--keep-out-of-scope", action="store_true", help="keep the items that have a value in the `scope` column of the topics file")
    parser.add_argument("--recent-months", type=int, default=3, help="length of the recent window, back from the newest item - a judgement call (default: 3)")
    parser.add_argument("--baseline-months", type=int, default=12, help="length of the baseline window, just before the recent one - a judgement call (default: 12)")
    parser.add_argument("--min-items", type=int, default=5, help="table 2: a term must be in at least this many items of the two windows - a judgement call (default: 5)")
    parser.add_argument("--weak-min", type=int, default=3, help="weak signals: fewest items in the recent window - a judgement call (default: 3)")
    parser.add_argument("--weak-max", type=int, default=10, help="weak signals: most items in the recent window, i.e. 'still rare' - a judgement call (default: 10)")
    parser.add_argument("--min-ratio", type=float, default=2.0, help="weak signals: smallest share_recent / share_baseline - a judgement call (default: 2.0)")
    parser.add_argument("--max-p", type=float, default=0.05, help="weak signals: largest p_value (uncorrected; 1 = no test) - a judgement call (default: 0.05)")
    parser.add_argument("--min-months", type=int, default=2, help="weak signals: fewest different months of the recent window - a judgement call (default: 2)")
    parser.add_argument("--weak-term-type", choices=["both", "phrases", "words"], default="phrases", help="weak signals: two-word phrases, single words or both - a judgement call (default: phrases, decided 2 Dec)")
    parser.add_argument("--null-runs", type=int, default=0, help="chance check: number of shuffled copies of the data to test (default: 0 = off)")
    parser.add_argument("--null-seed", type=int, default=0, help="chance check: first seed of the shuffles (default: 0)")
    parser.add_argument("--min-source-types", type=int, default=2, help="weak signals: fewest source types in the recent window - a judgement call (default: 2)")
    parser.add_argument("--show", type=int, default=15, help="rows of each table to print (default: 15)")
    args = parser.parse_args()

    fields = [name.strip() for name in args.fields.split(",") if name.strip()]
    ignore = {word.strip().lower() for word in args.ignore.split(",") if word.strip()}
    items, n_out = load_items(args.items, args.topics, args.keep_out_of_scope)
    items, excluded = exclude_urls(items, [part.strip() for part in args.exclude_url.split(",") if part.strip()])
    print(f"Loaded {len(items) + len(excluded) + n_out} items; {n_out} out of scope and {len(excluded)} by --exclude-url left out; {len(items)} used")

    # Months and windows, measured back from the newest item
    latest, recent_start, baseline_start = assign_windows(items, args.recent_months, args.baseline_months)
    partial = latest.strftime("%Y-%m") if latest != latest + pd.offsets.MonthEnd(0) else ""
    window_totals = items.groupby("window")["weight"].sum()
    window_sizes = items["window"].value_counts()
    print(f"Newest item: {latest:%Y-%m-%d}")
    print(f"Baseline window: {baseline_start:%Y-%m-%d} (excluded) to {recent_start:%Y-%m-%d}: {window_sizes.get('baseline', 0)} items")
    print(f"Recent window:   {recent_start:%Y-%m-%d} (excluded) to {latest:%Y-%m-%d}: {window_sizes.get('recent', 0)} items")
    if window_sizes.get("baseline", 0) == 0 or window_sizes.get("recent", 0) == 0:
        raise SystemExit("One window has no item: change --recent-months or --baseline-months.")
    print(pd.crosstab(items["source_type"], items["window"]).drop(columns="", errors="ignore").to_string())

    month_table = monthly(items, partial)
    topic_labels = dict(zip(items["topic_name"], items["label"]))
    units = unit_table(items, fields, ignore)
    rising, n_left_out = compare_windows(units, window_totals, window_sizes, args.min_items, topic_labels)
    outlier_names = set(items.loc[items["topic"] == OUTLIER_TOPIC, "topic_name"])
    weak_args = (args.weak_min, args.weak_max, args.min_ratio, args.min_source_types, args.max_p, args.min_months, args.weak_term_type)
    weak = weak_signals(rising, outlier_names, *weak_args)
    rising, weak = round_shares(rising), round_shares(weak)

    outputs = {
        f"{args.out_prefix}_monthly.csv": month_table,
        f"{args.out_prefix}_rising.csv": rising,
        args.weak_out: weak,
        f"{args.out_prefix}_excluded.csv": excluded,
    }
    # The chance-check file is always written (empty when --null-runs is 0), so an old one is never left behind,
    # and each row carries the weak-signal settings and the real count, so a reader can check they match.
    settings = dict(weak_found=len(weak), weak_min=args.weak_min, weak_max=args.weak_max, min_ratio=args.min_ratio,
                    max_p=args.max_p, min_months=args.min_months, min_source_types=args.min_source_types,
                    weak_term_type=args.weak_term_type, null_seed=args.null_seed)
    null = None
    columns = ["run", "weak_signals"] + list(settings)
    outputs[f"{args.out_prefix}_null.csv"] = pd.DataFrame(columns=columns)
    if args.null_runs > 0:
        null = pd.DataFrame({"run": range(args.null_runs), "weak_signals": null_weak_counts(
            units, items, args.null_runs, args.null_seed, args.min_items, topic_labels, outlier_names, weak_args)}).assign(**settings)
        outputs[f"{args.out_prefix}_null.csv"] = null
    for path, table in outputs.items():
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(path, index=False)

    # Printed summary
    pd.set_option("display.width", 200)
    shown = ["unit", "items_baseline", "items_recent", "share_baseline", "share_recent", "change", "ratio", "n_source_types_recent", "p_value", "q_value"]
    print("\nCategories, weighted share of each window (%), biggest change first:")
    print(rising.loc[rising["kind"] == "category", shown].to_string(index=False))
    print(f"\nTopics, biggest change first (top {args.show}):")
    topics = rising[rising["kind"] == "topic"]
    print(topics[["topic_label"] + shown].head(args.show).to_string(index=False, max_colwidth=45))
    terms = rising[rising["kind"] == "term"]
    print(f"\nTerms, biggest change first (top {args.show} of {len(terms)} terms in at least {args.min_items} items; "
          f"{n_left_out} rarer terms left out):")
    print(terms[shown].head(args.show).to_string(index=False))
    print(f"\nWeak signals: {args.weak_min}-{args.weak_max} recent items, absent from baseline or ratio >= {args.min_ratio}, "
          f">= {args.min_source_types} source types in the recent window, p_value <= {args.max_p}, >= {args.min_months} months, {args.weak_term_type}")
    counts = weak["kind"].value_counts()
    print(f"{len(weak)} found ({counts.get('term', 0)} terms, {counts.get('topic', 0)} topics); first {args.show}:")
    print(weak[shown + ["source_types_recent"]].head(args.show).to_string(index=False) if len(weak) else "(none)")

    if null is not None:
        found = null["weak_signals"]
        print(f"Chance check: with the dates shuffled among the items ({args.null_runs} copies), the same rules found "
              f"{found.mean():.1f} weak signals on average (smallest {found.min()}, largest {found.max()}); the real data gave {len(weak)}")
    print("\nWrote:")
    for path, table in outputs.items():
        print(f"  {len(table)} rows -> {path}")


if __name__ == "__main__":
    main()
