"""Measure how the collectors may shape the items-per-month counts (collection bias).

A checking tool, run by hand (not part of the weekly run). It measures; it
does not decide whether the growth in the volume chart is real.

Two ways a collector can make volume look like it is growing:

1. Capped academic queries. collect_academic.py fetches at most
   --max-per-query results per (source, query), NEWEST FIRST. A capped query
   therefore stops at a cut-off date and misses its older results, so its
   items pile up in recent months. Earlier query versions (still in the
   progress file and in data/raw/academic.csv) ran with a lower cap.
   Rule: a query is "capped" when its fetched count (last line of
   data/raw/academic_progress.csv for that source and query) is at most
   --cap-margin below one of the --academic-caps values (a judgement call:
   a few rows are skipped, so a capped query can end at 498 or 499).
   Limit of this rule: the progress file counts the rows KEPT, after the
   collector skipped some (paratext, retracted, books), so a query that hit
   the cap with many rows skipped is not flagged. The collector's own test
   (fetched + skipped against the API total) is in data/run_log.csv: its
   "N queries capped" figures are printed at the end as the reference.
2. Search windows that hit the RSS limit. Google News returns about 100 items
   per search (--rss-cap); a (query, window) at that limit may miss items.
   Rule: n_items >= --rss-cap in data/raw/news_progress.csv or
   data/raw/policy_progress.csv. A policy (query, window) is searched once
   per group of institution sites (`sites` column), so each search is one row.
   Only the queries now in config/queries.csv for that collector are counted;
   how many searches of older query versions are left out is printed.

Each raw row keeps only the FIRST query that found it (raw ids are unique), so
"items of a capped query" are the items whose recorded query is capped. Two
growth figures are given, as bounds:
  - all items (as in the dashboard): capped queries add recent items, so this
    can overstate growth;
  - without the items of capped queries: some recent items were found first
    by a capped query and skipped later by the uncapped ones, so this can
    understate growth.

Input: data/clean/items_tagged.csv + data/item_topics.csv (items in scope, as
in trends.py and report.py), data/raw/{academic,news,policy}.csv (query of
each id), the three progress files, config/queries.csv (which queries are
current).

Outputs (folder --out-dir, default data/collection_check/):
  queries.csv       collector, source, query, current (in config/queries.csv),
                    fetched (progress file), capped, raw_rows, items_in_scope,
                    first_date, last_date (of the items in scope)
  rss_windows.csv   collector, query, sites (policy only), window_start,
                    window_end, n_items, at_cap (current queries only)
  monthly.csv       month, group (academic, uncapped query / academic, capped
                    query / news / policy), items in scope
  growth.csv        measure, items per month in the recent window and in the
                    baseline window (--recent-months, --baseline-months, back
                    from the newest item, as trends.py), ratio; and the same
                    for the last --year-months months against the ones before

Examples:
    python tools/check_collection.py
    python tools/check_collection.py --academic-caps 500,1500 --cap-margin 5
    python tools/check_collection.py --recent-months 6 --out-dir /tmp/collection_check
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

# The pipeline scripts this tool reuses are in pipeline/ (run from the project folder).
sys.path.insert(0, "pipeline")
import trends  # noqa: E402

# Raw collector files: their id and query columns say which query found each item first.
RAW_FILES = {"academic": Path("data/raw/academic.csv"), "news": Path("data/raw/news.csv"), "policy": Path("data/raw/policy.csv")}
# Progress files: how many results each query (academic) or each (query, window) (news, policy) returned.
PROGRESS_FILES = {"academic": Path("data/raw/academic_progress.csv"), "news": Path("data/raw/news_progress.csv"),
                  "policy": Path("data/raw/policy_progress.csv")}
# The queries in use now (older versions stay in the raw files and the progress files).
QUERIES_FILE = Path("config/queries.csv")
OUT_DIR = Path("data/collection_check")
# --max-per-query values the academic collector has been run with (500 in the first runs of 22 Nov, 1500 now).
ACADEMIC_CAPS = "500,1500"
# A capped query can end a few rows under the cap (rows skipped); this many rows below still counts as capped.
CAP_MARGIN = 2
# Google News RSS returns at most about this many items per search.
RSS_CAP = 100
# Windows as in trends.py (same defaults there), so the growth figures match the dashboard.
RECENT_MONTHS, BASELINE_MONTHS = 3, 12
# Second comparison: the last N months against the N before (a year against the year before).
YEAR_MONTHS = 12
# config/queries.csv collector names of the academic sources (the progress file names the source instead).
ACADEMIC_COLLECTORS = {"academic_openalex": "OpenAlex", "academic_pubmed": "PubMed", "academic_arxiv": "arXiv"}
RUN_LOG_FILE = Path("data/run_log.csv")


def read_csv(path):
    """Read a CSV as text, or stop saying it is missing."""
    if not Path(path).exists():
        raise SystemExit(f"{path} not found")
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def first_query(raw_files):
    """Return id -> (collector, source, query) from the raw files."""
    frames = []
    for collector, path in raw_files.items():
        raw = read_csv(path)[["id", "source", "query"]]
        frames.append(raw.assign(collector=collector))
    return pd.concat(frames, ignore_index=True)


def current_queries(path):
    """Return the (collector, query) pairs in config/queries.csv; academic collectors named by their source (OpenAlex...)."""
    table = read_csv(path)
    return {(ACADEMIC_COLLECTORS.get(c, c), q) for c, q in zip(table["collector"], table["query"])}


def academic_queries(progress, caps, margin, current):
    """One row per (source, query) of the academic progress file: last fetched count, capped or not, current or not."""
    last = progress.groupby(["source", "query"], sort=False).tail(1).copy()
    last["fetched"] = last["n_items"].astype(int)
    last["capped"] = [any(cap - margin <= n <= cap for cap in caps) for n in last["fetched"]]
    last["current"] = [(source, query) in current for source, query in zip(last["source"], last["query"])]
    return last[["source", "query", "current", "fetched", "capped"]].assign(collector="academic")


def rss_windows(progress, collector, cap, current):
    """Last line of each search (query, sites, window) of a news or policy progress file, current queries only; return (rows, searches left out)."""
    if "sites" not in progress.columns:
        progress = progress.assign(sites="")
    key = ["query", "sites", "window_start", "window_end"]
    rows = progress.groupby(key, sort=False).tail(1)
    keep = [(collector, query) in current for query in rows["query"]]
    dropped = len(rows) - sum(keep)
    rows = rows[keep].copy()
    rows["n_items"] = rows["n_items"].astype(int)
    rows["at_cap"] = rows["n_items"] >= cap
    return rows[key + ["n_items", "at_cap"]].assign(collector=collector), dropped


def ratio(a, b):
    """a divided by b, rounded; empty (NaN) when b is 0."""
    return round(a / b, 2) if b else float("nan")


def collector_caps(log_path):
    """The academic collector's own 'N queries capped' messages from the run log (last run of each source), or none."""
    if not Path(log_path).exists():
        return []
    log = read_csv(log_path)
    rows = log[(log["collector"] == "academic") & log["message"].str.contains("queries capped")]
    return list(rows.groupby("target").tail(1)[["time", "target", "message"]].itertuples(index=False))


def per_month_ratio(items, recent_start, baseline_start, latest, recent_months, baseline_months, year_months):
    """Items per month in the recent and the baseline window, and the ratio; plus the last `year_months` months against the ones before."""
    recent = (items["date"] > recent_start).sum() / recent_months
    base = ((items["date"] > baseline_start) & (items["date"] <= recent_start)).sum() / baseline_months
    year = (items["date"] > latest - pd.DateOffset(months=year_months)).sum() / year_months
    before = ((items["date"] > latest - pd.DateOffset(months=2 * year_months)) & (items["date"] <= latest - pd.DateOffset(months=year_months))).sum() / year_months
    return dict(recent_per_month=round(recent, 1), baseline_per_month=round(base, 1), ratio_windows=ratio(recent, base),
                last12_per_month=round(year, 1), previous12_per_month=round(before, 1), ratio_years=ratio(year, before))


def main():
    """Read the inputs, measure caps and growth bounds, write the four tables and print a summary."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--in", dest="items", default=str(trends.ITEMS_FILE), help=f"tagged items (default: {trends.ITEMS_FILE})")
    parser.add_argument("--topics", default=str(trends.TOPICS_FILE), help=f"topic of each item, for the scope rule (default: {trends.TOPICS_FILE})")
    parser.add_argument("--queries", default=str(QUERIES_FILE), help=f"current queries (default: {QUERIES_FILE})")
    parser.add_argument("--out-dir", default=str(OUT_DIR), help=f"folder for the tables (default: {OUT_DIR})")
    parser.add_argument("--academic-caps", default=ACADEMIC_CAPS, help=f"--max-per-query values used by the academic collector, comma-separated (default: {ACADEMIC_CAPS})")
    parser.add_argument("--cap-margin", type=int, default=CAP_MARGIN, help=f"rows below a cap still counted as capped - a judgement call (default: {CAP_MARGIN})")
    parser.add_argument("--rss-cap", type=int, default=RSS_CAP, help=f"items per search at which a news or policy window counts as full (default: {RSS_CAP})")
    parser.add_argument("--recent-months", type=int, default=RECENT_MONTHS, help=f"recent window, as in trends.py - a judgement call (default: {RECENT_MONTHS})")
    parser.add_argument("--baseline-months", type=int, default=BASELINE_MONTHS, help=f"baseline window, as in trends.py - a judgement call (default: {BASELINE_MONTHS})")
    parser.add_argument("--year-months", type=int, default=YEAR_MONTHS, help=f"second comparison: the last N months against the N before (default: {YEAR_MONTHS})")
    parser.add_argument("--run-log", default=str(RUN_LOG_FILE), help=f"collection log, for the collector's own capped counts (default: {RUN_LOG_FILE})")
    args = parser.parse_args()

    caps = [int(value) for value in args.academic_caps.split(",") if value.strip()]
    current = current_queries(args.queries)
    items, n_out = trends.load_items(args.items, args.topics, False)
    latest, recent_start, baseline_start = trends.assign_windows(items, args.recent_months, args.baseline_months)
    found = first_query(RAW_FILES)
    items = items.drop(columns=["query", "source"], errors="ignore").merge(found, on="id", how="left")
    if items["collector"].isna().any():
        raise SystemExit(f"{items['collector'].isna().sum()} items in scope are in no raw file")

    # 1. academic queries: capped or not
    queries = academic_queries(read_csv(PROGRESS_FILES["academic"]), caps, args.cap_margin, current)
    raw_rows = found.groupby(["source", "query"]).size().rename("raw_rows")
    in_scope = items.groupby(["source", "query"]).agg(items_in_scope=("id", "size"), first_date=("date", "min"), last_date=("date", "max"))
    queries = queries.join(raw_rows, on=["source", "query"]).join(in_scope, on=["source", "query"])
    queries["raw_rows"] = queries["raw_rows"].fillna(0).astype(int)
    queries["items_in_scope"] = queries["items_in_scope"].fillna(0).astype(int)
    for column in ["first_date", "last_date"]:
        queries[column] = pd.to_datetime(queries[column]).dt.strftime("%Y-%m-%d").fillna("")
    capped = set(zip(queries.loc[queries["capped"], "source"], queries.loc[queries["capped"], "query"]))
    items["capped_query"] = [(s, q) in capped for s, q in zip(items["source"], items["query"])]

    # 2. news and policy windows at the RSS limit
    searched = {c: rss_windows(read_csv(PROGRESS_FILES[c]), c, args.rss_cap, current) for c in ["news", "policy"]}
    windows = pd.concat([rows for rows, _ in searched.values()], ignore_index=True)

    # 3. monthly items in scope per group
    items["group"] = items["collector"]
    items.loc[items["collector"] == "academic", "group"] = ["academic, capped query" if c else "academic, uncapped query"
                                                            for c in items.loc[items["collector"] == "academic", "capped_query"]]
    monthly = items.groupby(["month", "group"]).size().rename("items").reset_index()

    # 4. growth bounds
    window_args = (recent_start, baseline_start, latest, args.recent_months, args.baseline_months, args.year_months)
    measures = [("all items (as in the dashboard)", items), ("without the items of capped queries", items[~items["capped_query"]])]
    measures += [(f"{collector} only", items[items["collector"] == collector]) for collector in ["academic", "news", "policy"]]
    measures += [("academic, uncapped queries only", items[(items["collector"] == "academic") & ~items["capped_query"]])]
    growth = pd.DataFrame([dict(measure=name, items=len(rows), **per_month_ratio(rows, *window_args)) for name, rows in measures])

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    queries[["collector", "source", "query", "current", "fetched", "capped", "raw_rows", "items_in_scope", "first_date", "last_date"]].to_csv(out / "queries.csv", index=False)
    windows[["collector", "query", "sites", "window_start", "window_end", "n_items", "at_cap"]].to_csv(out / "rss_windows.csv", index=False)
    monthly.to_csv(out / "monthly.csv", index=False)
    growth.to_csv(out / "growth.csv", index=False)

    print(f"Items in scope: {len(items)} ({n_out} out of scope left out); newest {latest:%Y-%m-%d}")
    print(f"Academic queries: {len(queries)} ({int(queries['current'].sum())} current), {int(queries['capped'].sum())} capped; "
          f"{int(items['capped_query'].sum())} items in scope were recorded under a capped query")
    for row in queries[queries["capped"]].itertuples():
        print(f"  capped: {row.source}, fetched {row.fetched}, {row.items_in_scope} in scope from {row.first_date} to {row.last_date}"
              f"{' (current)' if row.current else ''}: {row.query[:70]}")
    print("  (rule on kept rows: a query capped with many rows skipped is missed; the collector's own count, last run per source:)")
    for time, target, message in collector_caps(args.run_log):
        print(f"    {time} {target}: {message}")
    for collector, group in windows.groupby("collector"):
        print(f"{collector}: {len(group)} searches of current queries, {int(group['at_cap'].sum())} at the {args.rss_cap}-item limit, "
              f"items per search: {group['n_items'].mean():.1f} on average; {searched[collector][1]} searches of older query versions left out")
    print(f"Items per month (recent / baseline window, and last {args.year_months} / previous {args.year_months} months):")
    for row in growth.itertuples():
        print(f"  {row.measure}: {row.recent_per_month} / {row.baseline_per_month} = x{row.ratio_windows}; "
              f"{row.last12_per_month} / {row.previous12_per_month} = x{row.ratio_years}  ({row.items} items)")
    print(f"Wrote queries.csv, rss_windows.csv, monthly.csv, growth.csv in {out}/")


if __name__ == "__main__":
    main()
