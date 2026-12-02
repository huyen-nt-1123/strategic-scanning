"""Write the scan report (Markdown) and the dashboard (HTML) from the measured tables.

Inputs, all written by earlier steps (this script measures nothing new except
the comparison with the previous snapshot and a few counts):
  data/clean/items_tagged.csv  (categorize.py) + data/item_topics.csv (cluster.py),
      joined and filtered as in trends.py: items out of scope by decision are
      left out and counted
  data/topics.csv and data/topic_groups.csv  (cluster.py)
  data/trends_monthly.csv, data/trends_rising.csv, data/weak_signals.csv  (trends.py)
  data/risk_evidence.csv  (risks.py)
  data/run_log.csv  (the collectors; the lines of run_scan.py, which record
      each step of a run with its time, are left out, so a rerun on the same
      data still gives the same report)
A missing input stops the run and names the script to run first.

Outputs (no date or time of the run is written, so the same inputs give the
same files):
  reports/<date>.md      the weekly report: key numbers, five charts and the
                         weak-signal table with one line each, what is new, then
                         an appendix of every detail table
  reports/charts/<date>/<n>_<chart>.png  the five chart pictures linked by the report
                         (the folder's older pictures are removed first)
  reports/dashboard.html one page to read top to bottom: what the scan is, what it
                         measured (the "findings" list below), then the six
                         sections, each with its tables under "Show the numbers",
                         then how the scan works (glossary, topics, log)
  with --save-snapshot: data/snapshots/<date>/ (items.csv, topics.csv,
      weak_signals.csv, risk_evidence.csv), the base of the next comparison.

<date> is --date, by default the date of the newest item (not today's date,
so a rerun on the same data gives the same file name).

The seven sections (charts drawn by report_charts.py, wording in report_labels.csv, kind "chart"):
  1. Effects: per area of a child's life (config/effect_areas.csv, group
     child_life_area), of the items that state a direction (effect_direction of
     categorize.py: benefit, harm or both), the % framed as harm, both and
     benefit; n and the items stating none are written beside each bar. An item
     counts in every area it covers. --effect-months N keeps the last N months
     (default: all dates).
  2. Framing: per quarter, of the items that state a direction, % framed as harm
     and % as benefit (items framed as both count in both). Quarters with fewer
     than --min-quarter-items such items are left out (a judgement call); the
     newest quarter is dotted when it is not over.
  3. Attention: weighted share of each category in the baseline and recent
     windows (trends_rising.csv); context categories (product, adults'
     response) in italics below the areas.
  4. Risks: impact x likelihood (the analyst's rating) as bubbles sized by the
     items of the recent window, labelled with the short_name of
     config/risk_register.csv and the item counts (in the dashboard: numbers on
     the bubbles, names and counts in a list beside them).
  5. Evidence: share of items per source type (plus a "children" row: none are
     collected) and per age group.
  6. Rising topics: the topics of cluster.py (not the leftovers, not out of
     scope) with at least --min-topic-recent items in the recent window, ranked
     by growth in weighted share (trends_rising.csv; a topic absent from the
     baseline ranks first), the first --topics-rising drawn as baseline share
     (hollow) against recent share (filled). Names from config/topic_names.csv
     (--topic-names, the analyst's names keyed by the topic_name of cluster.py);
     a topic without a name is shown by its typical words and listed at the end
     of the run.
     Names carried over: cluster.py renumbers the topics each time it runs, so
     a topic whose topic_name is not in the names file takes the name of the
     named topic of an earlier snapshot that holds the largest share of its
     items, when that share is at least --name-overlap (a judgement call,
     default 0.5). Snapshots are searched newest first (only those dated
     before <date>), so a name follows the newest clustering that had it. An
     earlier topic's name goes to one topic only: the one sharing the most
     items with it (a topic that split keeps the name on its larger part).
     Each carried name is listed in --name-matches (topic, name, snapshot,
     earlier topic, shared items, share) and counted at the end of the run.
  7. Weak signals: a table (not a chart) of the first --signals-shown rows of
     weak_signals.csv: the phrase, items in the baseline and the recent window,
     growth, the source types, and the newest example linked to its item (the
     url is found by matching the example title in the items). Which terms are
     weak signals is decided by trends.py and its options, not here.
  Attention up / down (charts 3 and 4): a share change within --flat-change
  points is drawn as "about the same" (a judgement call).

The chart pictures are made with kaleido, which needs a Chrome it can start. If
it fails, the report says so in place of each picture and the run goes on
(the dashboard does not need them); --no-png skips them.

"What the scan measured" (top of the dashboard and of the report): one sentence
per section, each a count or share read from the same tables as the charts:
the direction shares; the area with the highest harm share and the one with
the highest benefit share; harm and benefit share in the first and the last
complete quarter drawn; the area whose share rose most and fell most; the
risk(s) with the highest analyst score and the risk with the most recent items;
the share of items naming an age in 0-8 and naming 0-2; the number of weak
signals against the chance check. The sentences state numbers, not causes.

Appendix (also under "Show the numbers" in the dashboard): the tables behind each chart; the
topic table (one row per topic, not the leftovers, not out of scope: items,
both windows, growth, source types, its --examples newest items as links; the
--topics-shown topics with the most recent items plus every possible new
theme); groups of topics; items per month; the risk register with the
--risk-examples newest items of each risk; the collection log; the glossary.
The headlines are examples of what is published, not proof of an effect.

The weak-signal chart and table quote the chance check of trends.py
(data/trends_null.csv, written when trends.py runs with --null-runs); without
that file they say the check was not run.

"New since the last snapshot": the previous snapshot is the latest folder of
--snapshots dated before <date>. New items = ids not in it. A new topic = a
topic (not the outliers, not out of scope) with more than --new-topic-share
of its items new (a judgement call; topic numbers change between runs, so
topics are not matched by number). A new weak signal = a (kind, unit) not in
its weak_signals.csv. With no previous snapshot the report says so and lists
nothing as new.

The windows (--recent-months, --baseline-months) are used here only for the
source-type counts; use the same values as in trends.py, because the shares
of the category table come from trends.py's file.

The dashboard draws its charts with plotly. By default the plotly script is
loaded from the internet (--plotly-js cdn); with --plotly-js inline it is
copied into the file (about 4 MB), so the page works offline. Its look follows
the "Civic Sage" design system (docs/civic_sage_design_system.md):
Crimson Pro titles, PT Sans text, PT Mono numbers (loaded from Google Fonts,
system fonts when offline), warm paper background, white cards with a thin
outline, a left rail linking to each section (hidden on narrow screens),
big numbers coloured by meaning (benefit green, harm terracotta, weak signals
ochre), numbers right-aligned. Dark mode follows the computer's setting, or the
button at the top (the choice is remembered by the browser); the charts then
take the dark colours of report_charts.DARK.

Most wording for readers (section titles, chart titles, captions, legend and
axis names, one-line explanations of each table, column headings, the plain
names of coded values such as source types, age groups and responses, and the
glossary) is read from config/report_labels.csv (--labels), so it can be
edited without touching the code; the sentences that carry counts are written
in the code. Topic and group
names are turned into their typical words by one rule (the number prefix is
dropped). Anything not found in the labels file is shown as written and listed
at the end of the run.

Printed and written text only describes counts, shares and labels written by
other scripts; the "Source bias" paragraph states how the sources were
collected, not what the data means.

Examples:
    python pipeline/report.py
    python pipeline/report.py --save-snapshot
    python pipeline/report.py --date 2026-11-29 --show 20 --months 18
    python pipeline/report.py --topics-shown 25 --examples 5 --risk-examples 8
    python pipeline/report.py --plotly-js inline
    python pipeline/report.py --out-dir /tmp/reports --snapshots /tmp/snapshots
    python pipeline/report.py --effect-months 15 --signals-shown 8 --flat-change 1
    python pipeline/report.py --no-png
"""

import argparse
import html
import json
import os
import re
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

import report_charts as charts
from trends import OUTLIER_TOPIC, assign_windows, load_items

# Input files and the script that writes each one (named in the error when it is missing).
INPUTS = {
    "items": (Path("data/clean/items_tagged.csv"), "categorize.py"),
    "topics_items": (Path("data/item_topics.csv"), "cluster.py"),
    "topics": (Path("data/topics.csv"), "cluster.py"),
    "groups": (Path("data/topic_groups.csv"), "cluster.py"),
    "monthly": (Path("data/trends_monthly.csv"), "trends.py"),
    "rising": (Path("data/trends_rising.csv"), "trends.py"),
    "weak": (Path("data/weak_signals.csv"), "trends.py"),
    "risks": (Path("data/risk_evidence.csv"), "risks.py"),
    "risk_items": (Path("data/risk_items.csv"), "risks.py"),
}
RUN_LOG_FILE = Path("data/run_log.csv")
# Written by trends.py --null-runs N (optional): weak signals found in shuffled copies of the data.
NULL_FILE = Path("data/trends_null.csv")
OUT_DIR = Path("reports")
# Pictures of the charts for the Markdown report: <out-dir>/charts/<date>/<n>_<chart>.png (one folder per report, so old reports keep theirs).
CHART_SUBDIR = "charts"
# Width and height in pixels of each chart picture (before --png-scale).
PNG_SIZE = {"effects": (900, 420), "framing": (900, 380), "volume": (900, 380), "attention": (900, 460), "topics": (900, 400), "risks": (900, 520)}
# The seven sections of the report and the dashboard, in reading order; every key but "signals" has a chart.
SECTIONS = ["effects", "framing", "volume", "attention", "topics", "signals", "risks"]
# Dashboard weak-signal card: longest example title shown, in characters (the full table is in the report).
DASHBOARD_EXAMPLE_WIDTH = 70
# Dashboard grid: columns (out of 12) and plot height in pixels of each section's card, two cards per row.
DASHBOARD_GRID = {"effects": (7, 380), "framing": (5, 380), "volume": (5, 400), "attention": (7, 400),
                  "topics": (6, 400), "signals": (6, 400), "risks": (12, 440)}
# The analyst's plain names of the topics, keyed by the topic_name written by cluster.py.
TOPIC_NAMES_FILE = Path("config/topic_names.csv")
# Trace of the topic names carried over from an earlier snapshot (rebuilt each run).
NAME_MATCHES_FILE = Path("data/topic_name_matches.csv")
# Which areas of a child's life each category is, and its short name (decided 2 Dec, see categorize.py).
EFFECT_AREAS_FILE = Path("config/effect_areas.csv")
# The analyst's risk register: its optional short_name column labels the risk chart.
RISK_REGISTER_FILE = Path("config/risk_register.csv")
# Source types collected as a headline only (no abstract), as the collectors write them.
HEADLINE_SOURCES = ["news", "policy"]
# The values of effect_direction written by categorize.py, in a fixed order.
DIRECTIONS = ["benefit", "harm", "both", "none"]
SNAPSHOT_DIR = Path("data/snapshots")
# Name of run_scan.py in the run log: its lines are about the run, not the collection, and are left out.
RUN_SCAN_NAME = "run_scan"
# The source types in a fixed order (their colours are in report_charts.SOURCE_TONES).
SOURCE_COLORS = {"peer_reviewed": "#257de0", "preprint": "#f47230", "policy": "#00b894", "news": "#f2a600"}
# Age bands that give an age inside 0-8 (see categorize.py).
AGE_GIVEN = ["0-2", "3-5", "6-8"]
# Plain-language names and explanations of every heading, column and coded value (edited by the analyst).
LABELS_FILE = Path("config/report_labels.csv")
# Columns whose coded values are replaced by plain names, and the kind of name used (see report_labels.csv).
VALUE_KINDS = {"source_type": "source_type", "age_band": "age_band", "response": "response", "impact": "impact",
               "kind": "kind", "label": "topic_label"}
# Columns that hold several source types written "a; b".
SOURCE_LIST_COLUMNS = ["source_types_recent", "source_types"]
# How the sources were collected (facts of the project, not a reading of the data).
SOURCE_BIAS = (
    "Every item is an adult source (researchers, journalists, institutions) writing about children; children "
    "produce almost no data here, so the counts show what adults publish, not what children experience. "
    "Peer-reviewed and preprint items have an abstract; news and policy items have a headline only. "
    "Community sources (Reddit) are not collected: every request was refused (HTTP 403) from the machine "
    "that ran the scan."
)


def read_input(key):
    """Read one input table, or stop saying which script writes it."""
    path, script = INPUTS[key]
    if not path.exists():
        raise SystemExit(f"{path} not found: run {script} first.")
    return pd.read_csv(path, keep_default_na=False)


def cell(value):
    """Format one value for a table: numbers short, empty for missing, '|' and line breaks made safe."""
    if isinstance(value, float):
        return "" if pd.isna(value) else f"{value:.2f}".rstrip("0").rstrip(".")
    return str(value).replace("|", "/").replace("\n", " ")


def md_table(table):
    """Return a DataFrame as a Markdown table (empty text when there are no rows)."""
    if table.empty:
        return "(none)\n"
    lines = ["| " + " | ".join(table.columns) + " |", "|" + " --- |" * len(table.columns)]
    lines += ["| " + " | ".join(cell(value) for value in row) + " |" for row in table.itertuples(index=False)]
    return "\n".join(lines) + "\n"


def html_table(table, raw=()):
    """Return a DataFrame as an HTML table; every value is escaped except the columns named in `raw` (already safe HTML)."""
    if table.empty:
        return "<p>(none)</p>"
    numeric = [pd.api.types.is_numeric_dtype(table[name]) for name in table.columns]
    head = "".join(f"<th{' class=num' if num else ''}>{html.escape(str(name))}</th>" for name, num in zip(table.columns, numeric))
    rows = "".join("<tr>" + "".join(f"<td{' class=num' if num else ''}>{cell(value) if name in raw else html.escape(cell(value))}</td>"
                                    for name, num, value in zip(table.columns, numeric, row)) + "</tr>"
                   for row in table.itertuples(index=False))
    return f"<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>"


def is_date(text):
    """Say whether a text is a real date written exactly YYYY-MM-DD (so folder names sort as dates)."""
    return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", text)) and not pd.isna(pd.to_datetime(text, errors="coerce"))


def previous_snapshot(snapshots, date):
    """Return the folder of the latest snapshot dated before `date`, or None."""
    if not Path(snapshots).exists():
        return None
    earlier = sorted(folder for folder in Path(snapshots).iterdir()
                     if folder.is_dir() and is_date(folder.name) and folder.name < date)
    return earlier[-1] if earlier else None


def new_since(items, weak, topics, previous, new_topic_share):
    """Compare with the previous snapshot; return (new items, new topics, new weak signals)."""
    needed = ["items.csv", "weak_signals.csv"]
    missing = [name for name in needed if not (previous / name).exists()]
    if missing:
        raise SystemExit(f"Snapshot {previous} lacks {missing}: delete the folder or rebuild it with --save-snapshot.")
    old_ids = set(pd.read_csv(previous / "items.csv", dtype=str, keep_default_na=False)["id"])
    old_weak = pd.read_csv(previous / "weak_signals.csv", dtype=str, keep_default_na=False)
    old_keys = set(zip(old_weak["kind"], old_weak["unit"]))
    is_new = ~items["id"].isin(old_ids)
    counts = items.assign(is_new=is_new).groupby(["topic", "topic_name"]).agg(items=("id", "size"), new_items=("is_new", "sum")).reset_index()
    labels = topics.set_index("topic_name")["label"]
    counts["label"] = counts["topic_name"].map(labels)
    counts = counts[(counts["topic"] != OUTLIER_TOPIC) & ~counts["label"].fillna("").str.startswith("out of scope")]
    new_topics = counts[counts["new_items"] / counts["items"] > new_topic_share][["topic_name", "label", "items", "new_items"]]
    new_weak = weak[[key not in old_keys for key in zip(weak["kind"], weak["unit"])]]
    n_gone = len(old_ids - set(items["id"]))
    return items[is_new].sort_values(["date", "id"], ascending=[False, True]), new_topics, new_weak, n_gone


def save_snapshot(folder, items, topics, weak, risks):
    """Write the four snapshot files used by the next report's comparison."""
    folder.mkdir(parents=True, exist_ok=True)
    items.assign(date=items["date"].dt.strftime("%Y-%m-%d"))[["id", "date", "source_type", "title", "url", "topic_name"]].to_csv(folder / "items.csv", index=False)
    topics[["topic_name", "label", "size"]].to_csv(folder / "topics.csv", index=False)
    weak.to_csv(folder / "weak_signals.csv", index=False)
    risks.to_csv(folder / "risk_evidence.csv", index=False)


def monthly_table(monthly, months):
    """Return items per month and source type for the last `months` months (partial month marked *)."""
    source = monthly[monthly["dimension"] == "source_type"].pivot_table(index="month", columns="value", values="items", fill_value=0)
    source = source.reindex(columns=[name for name in SOURCE_COLORS if name in source.columns])
    total = monthly[monthly["dimension"] == "all"].set_index("month")["items"]
    partial = set(monthly.loc[monthly["partial_month"].astype(str) == "True", "month"])
    table = source.assign(total=total).tail(months).reset_index()
    table["month"] = table["month"].apply(lambda month: month + "*" if month in partial else month)
    return table


def collection_log(log_path):
    """Return the last line of each collector in the run log and the number of lines whose status is not 'done'."""
    if not Path(log_path).exists():
        return pd.DataFrame(), 0
    log = pd.read_csv(log_path, dtype=str, keep_default_na=False)
    columns = ["time", "collector", "status", "message"]
    if set(columns) - set(log.columns):
        raise SystemExit(f"{log_path}: missing columns {sorted(set(columns) - set(log.columns))}")
    log = log[log["collector"] != RUN_SCAN_NAME].sort_values("time", kind="stable")
    return log.groupby("collector").tail(1)[columns], int((log["status"] != "done").sum())


class Labels:
    """The plain-language names and explanations of config/report_labels.csv; remembers what it could not find."""

    def __init__(self, path):
        table = pd.read_csv(path, dtype=str, keep_default_na=False)
        self.table = {kind: {row.key: (row.label, row.explanation) for row in group.itertuples()}
                      for kind, group in table.groupby("kind")}
        self.missing = set()

    def say(self, kind, key, **values):
        """Return the plain name of `key` (the key itself, noted as missing, when the file has none)."""
        entry = self.table.get(kind, {}).get(key)
        if entry is None:
            self.missing.add(f"{kind}:{key}")
            return key
        return entry[0].format_map(Blank(values))

    def explain(self, kind, key, **values):
        """Return the explanation of `key`, with {placeholders} filled from `values` (empty when there is none)."""
        entry = self.table.get(kind, {}).get(key)
        return entry[1].format_map(Blank(values)) if entry else ""


class Blank(dict):
    """A dictionary for str.format_map that leaves an unknown {placeholder} as written."""

    def __missing__(self, key):
        return "{" + key + "}"


def words_of(name, pattern):
    """Return the typical words of a topic or group name ('6_chatbot_learning' -> 'chatbot, learning')."""
    return ", ".join(re.sub(pattern, "", name).split("_"))


def plain_name(name, labels):
    """Turn a topic name or a group name into its typical words; the leftovers topic gets its own wording."""
    name = str(name)
    if name.startswith("-1_"):
        return labels.say("text", "outlier_topic", words=words_of(name, r"^-?\d+_"))
    if name.startswith("g-1_"):
        return labels.say("topic_label", "outliers")
    if re.match(r"^g\d+_", name):
        return words_of(name, r"^g\d+_")
    if re.match(r"^\d+_", name):
        return words_of(name, r"^\d+_")
    return name


def plain_table(table, labels):
    """Return a copy of a table with plain names for the topics, the coded values and the column headings."""
    table = table.copy()
    if "kind" in table.columns and "unit" in table.columns:
        table["unit"] = [plain_name(unit, labels) if kind == "topic" else unit for kind, unit in zip(table["kind"], table["unit"])]
    for column in ["topic_name", "group_name"]:
        if column in table.columns:
            table[column] = table[column].apply(lambda name: plain_name(name, labels))
    for column, kind in VALUE_KINDS.items():
        if column in table.columns:
            table[column] = table[column].apply(lambda value: labels.say(kind, str(value)) if str(value) != "" else "")
    for column in SOURCE_LIST_COLUMNS:
        if column in table.columns:
            table[column] = table[column].apply(lambda text: "; ".join(
                labels.say("source_type", part).split(" (")[0] for part in str(text).split("; ") if part))
    names = {}
    for column in table.columns:
        known = labels.table.get("column", {}).get(column) or labels.table.get("source_type", {}).get(column)
        if known is None:
            labels.missing.add(f"column:{column}")
        names[column] = known[0] if known else column
    return table.rename(columns=names)


def shorten(text, width):
    """Cut a title to `width` characters, adding an ellipsis when it was longer."""
    text = str(text)
    return text if len(text) <= width else text[:width - 1].rstrip() + "…"


def link(title, url, fmt, width):
    """Write a title as a link, in Markdown (fmt 'md') or HTML (fmt 'html')."""
    title = shorten(title, width)
    if fmt == "html":
        return f'<a href="{html.escape(url)}">{html.escape(title)}</a>'
    return "[" + title.replace("[", "(").replace("]", ")") + "](" + url.replace(")", "%29").replace(" ", "%20") + ")"


def newest(items, n):
    """Return the `n` newest items (date, then id) of each topic."""
    return items.sort_values(["date", "id"], ascending=[False, True], kind="stable").groupby("topic_name").head(n)


def topic_table(ctx, fmt):
    """One row per topic (not the leftovers, not out of scope): size, growth, sources, newest items; as Markdown or HTML links."""
    items, rising, topics = ctx["items"], ctx["rising"], ctx["topics"]
    found = rising[rising["kind"] == "topic"][["unit", "items_baseline", "items_recent", "share_recent", "ratio", "source_types_recent"]]
    table = found.rename(columns={"unit": "topic_name"}).merge(topics[["topic", "topic_name", "label"]], on="topic_name")
    table = table[(table["topic"] != int(OUTLIER_TOPIC)) & ~table["label"].str.startswith("out of scope")]
    table["items"] = table["topic_name"].map(items.groupby("topic_name").size()).fillna(0).astype(int)
    table = table.sort_values(["items_recent", "items", "topic_name"], ascending=[False, False, True], kind="stable")
    keep = table.head(ctx["topics_shown"]).index.union(table[table["label"] == "candidate new theme"].index)
    table = table.loc[table.index.isin(keep)]
    examples = newest(items, ctx["examples"])
    lines = {name: "<br>".join(
        f"{date:%Y-%m-%d}: " + link(title, url, fmt, ctx["example_width"])
        for date, title, url in zip(group["date"], group["title"], group["url"]))
        for name, group in examples.groupby("topic_name")}
    table["examples"] = table["topic_name"].map(lines).fillna("")
    return table[["topic_name", "label", "items", "items_baseline", "items_recent", "ratio", "source_types_recent", "examples"]], len(found)


def risk_examples(ctx, fmt):
    """For each risk, its newest items (from risk_items.csv): a Markdown list or HTML blocks of links."""
    L, risks, trace = ctx["labels"], ctx["risks"], ctx["risk_items"]
    out = []
    for _, risk in risks.iterrows():
        mine = trace[trace["risk_id"] == risk["risk_id"]].sort_values(["date", "id"], ascending=[False, True], kind="stable").head(ctx["risk_examples"])
        entries = [f"{row.date}, {L.say('source_type', row.source_type).split(' (')[0]}: " + link(row.title, row.url, fmt, ctx["example_width"])
                   for row in mine.itertuples()]
        head = f"{risk['risk_id']}: {risk['risk']} ({risk['items']} items found; newest {len(entries)})"
        if fmt == "html":
            out.append(f"<details><summary>{html.escape(head)}</summary><ul>" + "".join(f"<li>{entry}</li>" for entry in entries) + "</ul></details>")
        else:
            out.append(f"**{head}**\n\n" + "\n".join(f"- {entry}" for entry in entries) + "\n")
    return out


def chance_sentence(null, n_found):
    """Say how many weak signals chance alone gives (from trends.py --null-runs), or that the check was not run or does not match."""
    if null is None or null.empty:
        return "The chance check was not run (trends.py --null-runs N), so it is not known how many of them chance alone would give."
    if "weak_found" in null.columns and int(null["weak_found"].iloc[0]) != n_found:
        return (f"The chance check on file was made for {int(null['weak_found'].iloc[0])} weak signals, not {n_found}: "
                "rerun trends.py with --null-runs.")
    found = null["weak_signals"]
    return (f"Chance check: with the dates shuffled among the items ({len(found)} copies), the same rules found {found.mean():.1f} weak signals "
            f"on average (from {found.min()} to {found.max()}), against {n_found} in the real data.")


def unnumbered(title):
    """Drop the number at the start of a section title ('3. How much...' -> 'How much...'); the dashboard has fewer sections."""
    return re.sub(r"^\d+\.\s+", "", title)


def heading(labels, key, values):
    """Return a section heading with its plain-language introduction."""
    intro = labels.explain("section", key, **values)
    return f"## {labels.say('section', key)}\n\n" + (intro + "\n\n" if intro else "")


def block(labels, key, values):
    """Return the bold title and the one-line explanation of one table."""
    note = labels.explain("table", key, **values)
    return f"**{labels.say('table', key)}**\n\n" + (note + "\n\n" if note else "")


def split_list(text):
    """Split a 'a; b' cell into its parts (empty cell -> empty list)."""
    return [part for part in str(text).split("; ") if part]


def effect_table(items, areas, months, latest):
    """Per area of a child's life: items framed as benefit / harm / both / none, and the shares of the items that state a direction."""
    if "effect_direction" not in items.columns:
        raise SystemExit("items_tagged.csv has no effect_direction column: rerun categorize.py first.")
    if months:
        items = items[items["date"] > latest - pd.DateOffset(months=months)]
    names = areas[areas["group"] == "child_life_area"].set_index("category")["display_name"]
    rows = items[["id", "categories", "effect_direction"]].assign(category=items["categories"].apply(split_list)).explode("category").reset_index(drop=True)
    rows = rows[rows["category"].isin(names.index)]
    table = pd.crosstab(rows["category"].map(names), rows["effect_direction"]).reindex(columns=DIRECTIONS, fill_value=0)
    table["with_direction"] = table[["benefit", "harm", "both"]].sum(axis=1)
    for name in ["benefit", "harm", "both"]:
        table[f"{name}_%"] = (100 * table[name] / table["with_direction"].where(table["with_direction"] > 0)).round(1)
    table = table.rename_axis("area").reset_index()
    return table.sort_values(["benefit_%", "area"], ascending=[False, True], kind="stable").reset_index(drop=True)


def direction_shares(items):
    """Shares of all items in scope per direction, and of the items that state one (for the key-numbers sentence)."""
    counts = items["effect_direction"].value_counts().reindex(DIRECTIONS, fill_value=0)
    directional = counts[["benefit", "harm", "both"]].sum()
    pct = lambda name: 100 * counts[name] / directional if directional else 0
    none = items[items["effect_direction"] == "none"]
    headline = 100 * none["source_type"].isin(HEADLINE_SOURCES).mean() if len(none) else 0
    return dict(benefit=pct("benefit"), harm=pct("harm"), both=pct("both"), none=100 * counts["none"] / max(len(items), 1),
                directional=int(directional), none_headline=headline)


def framing_table(items, latest, min_items):
    """Per quarter: of the items that state a direction, % framed as harm and as benefit (both counts in both); return (table, quarters left out)."""
    rows = items[items["effect_direction"].isin(["benefit", "harm", "both"])]
    quarter = rows["date"].dt.to_period("Q")
    table = pd.crosstab(quarter, rows["effect_direction"]).reindex(columns=["benefit", "harm", "both"], fill_value=0)
    table["with_direction"] = table.sum(axis=1)
    table["harm_%"] = 100 * (table["harm"] + table["both"]) / table["with_direction"]
    table["benefit_%"] = 100 * (table["benefit"] + table["both"]) / table["with_direction"]
    table["partial"] = [period.end_time.normalize() > latest for period in table.index]
    dropped = int((table["with_direction"] < min_items).sum())
    table = table[table["with_direction"] >= min_items].rename_axis("quarter").reset_index()
    table["quarter"] = table["quarter"].astype(str).str.replace("Q", " Q")
    return table, dropped


def attention_table(rising, areas):
    """Per category: weighted share in the baseline and recent windows (from trends.py); areas first, then the context categories in italics."""
    cats = rising[(rising["kind"] == "category") & (rising["unit"] != "none")]
    table = cats.merge(areas, left_on="unit", right_on="category", how="left")
    table["group"] = table["group"].fillna("context")
    table["label"] = [name.split(" (")[0] if group == "child_life_area" else f"<i>{name.split(' (')[0]}</i>"
                      for name, group in zip(table["display_name"].fillna(table["unit"]), table["group"])]
    table["order"] = (table["group"] != "child_life_area").astype(int)
    table = table.sort_values(["order", "share_recent"], ascending=[True, False], kind="stable")
    return table[["unit", "label", "group", "share_baseline", "share_recent", "change", "items_baseline", "items_recent"]].reset_index(drop=True)


def carry_names(items, names, snapshots, date, min_share):
    """Give each unnamed topic the name of the earlier named topic sharing most of its items; return (names, trace)."""
    columns = ["topic_name", "display_name", "snapshot", "earlier_topic", "shared_items", "share"]
    folders = sorted((folder for folder in Path(snapshots).iterdir() if folder.is_dir() and is_date(folder.name) and folder.name < date),
                     reverse=True) if Path(snapshots).exists() else []
    current = items.loc[items["topic"] != int(OUTLIER_TOPIC), ["id", "topic_name"]]
    sizes = current["topic_name"].value_counts()
    # names whose topic_name still exists are used directly and are not carried to another topic
    named, used, trace = dict(names), set(names.index) & set(sizes.index), []
    for folder in folders:
        earlier = pd.read_csv(folder / "items.csv", dtype=str, keep_default_na=False)[["id", "topic_name"]]
        earlier = earlier[earlier["topic_name"].isin(names.index) & ~earlier["topic_name"].isin(used)]
        pairs = current[~current["topic_name"].isin(named)].merge(earlier, on="id", suffixes=("", "_earlier"))
        counts = pairs.groupby(["topic_name", "topic_name_earlier"]).size().reset_index(name="shared_items")
        counts["share"] = counts["shared_items"] / counts["topic_name"].map(sizes)
        # best earlier topic for each topic, then each earlier topic kept for the topic sharing the most items with it
        counts = counts.sort_values(["shared_items", "topic_name", "topic_name_earlier"], ascending=[False, True, True], kind="stable")
        best = counts.drop_duplicates("topic_name").drop_duplicates("topic_name_earlier")
        for row in best[best["share"] >= min_share].itertuples():
            named[row.topic_name] = names[row.topic_name_earlier]
            used.add(row.topic_name_earlier)
            trace.append([row.topic_name, names[row.topic_name_earlier], folder.name, row.topic_name_earlier, row.shared_items, round(row.share, 3)])
    return pd.Series(named, dtype=str), pd.DataFrame(trace, columns=columns)


def rising_topics(rising, topics, names, min_recent, n):
    """The `n` topics (not leftovers, not out of scope, >= min_recent recent items) with the largest growth in share; return (table, topics shown without a name)."""
    found = rising[rising["kind"] == "topic"].merge(topics[["topic_name", "topic", "label"]], left_on="unit", right_on="topic_name")
    found = found[(found["topic"] != int(OUTLIER_TOPIC)) & ~found["label"].str.startswith("out of scope")]
    for column in ["items_baseline", "items_recent", "share_baseline", "share_recent", "change", "ratio"]:
        found[column] = pd.to_numeric(found[column], errors="coerce")
    found = found[found["items_recent"] >= min_recent]
    found = found.assign(rank=found["ratio"].fillna(float("inf"))).sort_values(["rank", "items_recent", "unit"], ascending=[False, False, True], kind="stable").head(n)
    named = found["unit"].map(names)
    found["label"] = named.fillna(found["unit"].apply(lambda name: words_of(name, r"^\d+_")))
    return found[["unit", "label", "share_baseline", "share_recent", "change", "ratio", "items_baseline", "items_recent"]].reset_index(drop=True), list(found.loc[named.isna(), "unit"])


def risk_table(risks, register):
    """The risk evidence with the short name of each risk from the register (the full name when it has none)."""
    short = register.set_index("risk_id")["short_name"] if "short_name" in register.columns else pd.Series(dtype=str)
    table = risks.copy()
    table["short_name"] = [short.get(rid, "") or name for rid, name in zip(table["risk_id"], table["risk"])]
    for column in ["impact_value", "probability", "items", "items_recent", "score"]:
        table[column] = pd.to_numeric(table[column])
    table["change"] = pd.to_numeric(table["share_recent"]) - pd.to_numeric(table["share_baseline"])
    return table.sort_values(["score", "risk_id"], ascending=[False, True], kind="stable").reset_index(drop=True)


def evidence_note(items, labels):
    """One sentence of who wrote the items and which ages they name (shares of the items in scope)."""
    sources = items["source_type"].value_counts(normalize=True).reindex(list(SOURCE_COLORS), fill_value=0)
    by_source = ", ".join(f"{100 * share:.0f}% {labels.say('short', name).lower()}" for name, share in sources.items())
    return (f"No item is written by children: {by_source}. {100 * items['age_band'].isin(AGE_GIVEN).mean():.0f}% of the items name an age "
            f"between 0 and 8, and {100 * (items['age_band'] == '0-2').mean():.0f}% name 0 to 2.")


def volume_table(monthly, months):
    """Items per month and source type for the last `months` months, the total, and whether the month is not over."""
    source = monthly[monthly["dimension"] == "source_type"].pivot_table(index="month", columns="value", values="items", fill_value=0)
    source = source.reindex(columns=[name for name in SOURCE_COLORS if name in source.columns])
    total = monthly[monthly["dimension"] == "all"].set_index("month")["items"]
    partial = set(monthly.loc[monthly["partial_month"].astype(str) == "True", "month"])
    table = source.assign(total=total).tail(months).rename_axis("month").reset_index()
    table["partial"] = table["month"].isin(partial)
    return table


def per_month(items, recent_months, baseline_months):
    """Average items per month in the recent and the baseline window."""
    counts = items["window"].value_counts()
    return counts.get("recent", 0) / recent_months, counts.get("baseline", 0) / baseline_months


def signals_table(weak, n, labels, items):
    """The first `n` weak signals in the order of weak_signals.csv, topics named by their typical words, with the url of the example title."""
    table = weak.head(n).copy()
    table["unit"] = [plain_name(unit, labels) if kind == "topic" else unit for kind, unit in zip(table["kind"], table["unit"])]
    for column in ["items_baseline", "items_recent"]:
        table[column] = pd.to_numeric(table[column])
    urls = items.sort_values(["date", "id"], ascending=[False, True], kind="stable").drop_duplicates("title").set_index("title")["url"]
    table["example_url"] = table["example_title"].map(urls).fillna("")
    return table


def signals_view(ctx, fmt, width=None):
    """The weak-signal table as readers see it: phrase, items before -> recent, growth, sources, linked newest example (titles cut at `width`)."""
    rows, width = ctx["signals"], width or ctx["example_width"]
    examples = [link(t, u, fmt, width) if u else (html.escape(shorten(t, width)) if fmt == "html" else shorten(t, width))
                for t, u in zip(rows["example_title"], rows["example_url"])]
    table = pd.DataFrame({"signal": rows["unit"], "items_change": [f"{a} → {b}" for a, b in zip(rows["items_baseline"], rows["items_recent"])],
                          "growth": [f"x{float(r):.1f}" if str(r) not in ("", "nan") else ctx["labels"].say("text", "new_signal") for r in rows["ratio"]],
                          "source_types_recent": rows["source_types_recent"],
                          "example_title": examples})
    return plain_table(table, ctx["labels"]), {ctx["labels"].say("column", "example_title")}


def build_figures(ctx):
    """Build the five plotly figures, in reading order, as (key, figure) pairs; titles from report_labels.csv."""
    L, V, flat = ctx["labels"], ctx["values"], ctx["flat_change"]
    say = lambda key, **extra: L.say("chart_text", key, **{**V, **extra})
    risks = ctx["risk_view"]
    impact_names = {int(value): L.say("impact", letter) for value, letter in zip(risks["impact_value"], risks["impact"])}
    figures = [("effects", charts.effects_chart(ctx["effects"], L.say("chart", "effects"), say)),
               ("framing", charts.framing_chart(ctx["framing"], L.say("chart", "framing"), say)),
               ("attention", charts.attention_chart(ctx["attention"], L.say("chart", "attention"), flat, say)),
               ("topics", charts.attention_chart(ctx["rising_topics"], L.say("chart", "topics"), flat, say)),
               ("risks", charts.risk_chart(risks, L.say("chart", "risks"), flat, say, impact_names)),
               ("volume", charts.volume_chart(ctx["volume"], L.say("chart", "volume"), say, {name: L.say("short", name) for name in SOURCE_COLORS}))]
    order = {key: n for n, key in enumerate(SECTIONS)}
    return sorted(figures, key=lambda pair: order[pair[0]])


def save_pngs(figures, folder, scale):
    """Save each figure as <n>_<key>.png (kaleido), after removing this date's old pictures; return {key: path} and the error text when the export fails."""
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.png"):  # charts are renumbered when sections change: no picture of an earlier layout stays behind
        old.unlink()
    saved = {}
    for number, (key, fig) in enumerate(figures, start=1):
        path, (width, height) = folder / f"{number}_{key}.png", PNG_SIZE[key]
        try:
            fig.write_image(path, width=width, height=height, scale=scale)
        except Exception as error:  # kaleido needs a Chrome it can start; the report is still written without pictures
            return saved, f"{type(error).__name__}: {str(error).splitlines()[0] if str(error) else ''}"
        saved[key] = path
    return saved, ""


def picture(ctx, key):
    """The Markdown image of one chart, or a line saying why it is missing."""
    path = ctx["pngs"].get(key)
    if path:
        return f"![{ctx['labels'].say('chart', key)}]({os.path.relpath(path, ctx['out_dir']).replace(os.sep, '/')})\n"
    return f"(Chart picture not made{': ' + ctx['png_error'] if ctx['png_error'] else ''}. The same chart is in dashboard.html.)\n"


def key_numbers(ctx):
    """One sentence of counts: newest item, items analysed and left out."""
    return (f"Newest item: {ctx['latest']:%Y-%m-%d}. Items analysed: {len(ctx['items']):,} "
            f"({ctx['n_out']:,} left out as out of scope).")


def findings(ctx):
    """One measured sentence per section, as (section key, sentence): counts and shares read from the chart tables, no causes."""
    V, d, out = ctx["values"], ctx["direction"], []
    out.append(("effects", f"Of the {d['directional']:,} items whose text states a direction, {d['benefit']:.0f}% frame it as a benefit, "
                           f"{d['harm']:.0f}% as a harm and {d['both']:.0f}% as both. {d['none']:.0f}% of all items state no direction "
                           f"({d['none_headline']:.0f}% of those are news or policy headlines)."))
    effects = ctx["effects"].dropna(subset=["harm_%"])
    if len(effects):
        harm = effects.sort_values(["harm_%", "area"], ascending=[False, True], kind="stable").iloc[0]
        good = effects.sort_values(["benefit_%", "area"], ascending=[False, True], kind="stable").iloc[0]
        out[-1] = ("effects", out[-1][1] + f" Highest harm share: {harm['area']} ({harm['harm_%']:.0f}%). "
                                           f"Highest benefit share: {good['area']} ({good['benefit_%']:.0f}%).")
    framing = ctx["framing"][~ctx["framing"]["partial"]]
    if len(framing) >= 2:
        first, last = framing.iloc[0], framing.iloc[-1]
        out.append(("framing", f"Framed as harm: {first['harm_%']:.0f}% of items in {first['quarter']}, {last['harm_%']:.0f}% in {last['quarter']}. "
                               f"Framed as benefit: {first['benefit_%']:.0f}% then {last['benefit_%']:.0f}% (both include the items framed as both)."))
    areas = ctx["attention"][ctx["attention"]["group"] == "child_life_area"]
    if len(areas):
        up = areas.sort_values(["change", "label"], ascending=[False, True], kind="stable").iloc[0]
        down = areas.sort_values(["change", "label"], ascending=[True, True], kind="stable").iloc[0]
        out.append(("attention", f"Last {V['recent_months']} months against the {V['baseline_months']} before: the largest rise in share is "
                                 f"{up['label']} ({up['change']:+.1f} points), the largest fall {down['label']} ({down['change']:+.1f} points)."))
    rising = ctx["rising_topics"]
    if len(rising):
        top = rising.iloc[0]
        growth = f"x{top['ratio']:.1f}" if pd.notna(top["ratio"]) else "new"
        out.append(("topics", f"Fastest-growing topic with at least {V['min_topic_recent']} recent items: {top['label']} "
                              f"(share {top['share_baseline']:.1f}% to {top['share_recent']:.1f}%, {growth})."))
    risks = ctx["risk_view"]
    if len(risks):
        top = risks[risks["score"] == risks["score"].max()]
        most = risks.sort_values(["items_recent", "risk_id"], ascending=[False, True], kind="stable").iloc[0]
        names = ", ".join(f"{r.risk_id} {r.short_name}" for r in top.itertuples())
        out.append(("risks", f"Highest score in the analyst's rating: {names} ({int(top['score'].iloc[0])} of 25). "
                             f"Most items in the recent period: {most['risk_id']} {most['short_name']} ({most['items_recent']} items)."))
    recent, baseline = ctx["per_month"]
    out.insert(2, ("volume", f"Items found per month: {recent:.0f} on average in the last {V['recent_months']} months, "
                             f"{baseline:.0f} in the {V['baseline_months']} before."))
    null, n = ctx["null"], len(ctx["weak"])
    chance = (f"with the dates shuffled, the same rules find {null['weak_signals'].mean():.1f} on average, so they are leads to read, not findings"
              if null is not None and len(null) and ("weak_found" not in null.columns or int(null["weak_found"].iloc[0]) == n)
              else "the chance check was not run on this list")
    out.append(("signals", f"{n} weak signals (rare phrases rising in at least {V['min_source_types']} kinds of source); {chance}."))
    return out


def risk_lines(ctx):
    """One line per risk: id, short and full name, score, items in the recent window and all dates, response."""
    L = ctx["labels"]
    return [f"- **{r.risk_id} {r.short_name}**: {r.risk}. Score {r.score} ({L.say('impact', r.impact)} impact x likelihood {r.probability}); "
            f"{r.items_recent} items in the recent period, {r.items} all dates; response: {L.say('response', r.response)}."
            for r in ctx["risk_view"].itertuples()]


def new_sentence(ctx):
    """The 'new since the last scan' sentence, or why nothing can be called new."""
    if ctx["previous"] is None:
        return "There is no earlier scan saved yet, so nothing can be called new. Run report.py with --save-snapshot to start the comparison."
    L = ctx["labels"]
    new_items, new_topics, new_weak, n_gone = ctx["new"]
    by_type = "; ".join(f"{L.say('source_type', name).split(' (')[0]}: {count}" for name, count in new_items["source_type"].value_counts().sort_index().items())
    by_type = f" ({by_type})" if by_type else ""
    return (f"Compared with the scan of {ctx['previous'].name}: {len(new_items)} new items{by_type}, {len(new_topics)} new topics, "
            f"{len(new_weak)} new weak signals. {n_gone} items of that earlier scan are no longer included.")


def appendix_tables(ctx, fmt):
    """The detail tables moved out of the main view, as (key, title, explanation, table, raw columns) in a fixed order."""
    L, items = ctx["labels"], ctx["items"]
    by_source = pd.crosstab(items["source_type"], items["window"].replace("", "older")).reindex(columns=["older", "baseline", "recent"], fill_value=0)
    by_source.insert(0, "weight", items.groupby("source_type")["weight"].first())
    by_source["total"] = by_source[["older", "baseline", "recent"]].sum(axis=1)
    ages = items["age_band"].value_counts().rename_axis("age_band").reset_index(name="items")
    ages["share_%"] = 100 * ages["items"] / len(items)
    cats = ctx["rising"][ctx["rising"]["kind"] == "category"].sort_values("share_recent", ascending=False)
    cats = cats.assign(unit=cats["unit"].replace("none", L.say("text", "no_category"))).rename(columns={"unit": "category"})
    overview, _ = topic_table(ctx, fmt)
    effects = ctx["effects"][["area", "benefit", "harm", "both", "none", "with_direction", "benefit_%", "harm_%", "both_%"]]
    framing = ctx["framing"][["quarter", "benefit", "harm", "both", "with_direction", "benefit_%", "harm_%"]]
    weak = ctx["weak"][["kind", "unit", "items_baseline", "items_recent", "ratio", "p_value", "months_recent", "source_types_recent", "first_seen", "example_title"]]
    risks = ctx["risks"][["risk_id", "risk", "categories", "items", "items_baseline", "items_recent", "share_baseline", "share_recent",
                          "n_source_types", "impact", "probability", "score", "response"]]
    log, _ = ctx["log"]
    raw = {L.say("column", "examples")}
    return [("effects", "effects", plain_table(effects, L), ()),
            ("framing", "framing", plain_table(framing, L), ()),
            ("attention", "categories", plain_table(cats[["category", "items_baseline", "items_recent", "share_baseline", "share_recent", "change", "ratio", "n_source_types_recent"]], L), ()),
            ("risks", "risks", plain_table(risks, L), ()),
            ("topics", "rising_topics", plain_table(ctx["rising_topics"].drop(columns=["unit"]).rename(columns={"label": "topic"}), L), ()),
            ("volume", "sources_by_type", plain_table(by_source.reset_index(), L), ()),
            ("volume", "monthly", plain_table(ctx["monthly_table"], L), ()),
            ("more", "age_bands", plain_table(ages, L), ()),
            ("signals", "weak", plain_table(weak, L), ()),
            ("more", "topic_overview", plain_table(overview, L), raw),
            ("more", "groups", plain_table(ctx["groups"][["group_name", "n_topics", "size", "first_date", "last_date"]], L), ()),
            ("more", "log", plain_table(log, L), ())]


def build_markdown(ctx):
    """Assemble the Markdown report: key numbers, what the scan measured, the six sections, what is new, then the appendix of tables."""
    L, V = ctx["labels"], ctx["values"]
    out = [f"# GenAI and children: weekly scan, {ctx['date']}", ""]
    if ctx["trend_items"] != len(ctx["items"]):
        out += [f"**Warning:** trends_monthly.csv counts {ctx['trend_items']} items but this report uses {len(ctx['items'])}: "
                "rerun trends.py and risks.py on the current data (same --exclude-url), or the charts below do not match.", ""]
    out += [L.explain("section", "about", **V), "", key_numbers(ctx), "", SOURCE_BIAS + " " + evidence_note(ctx["items"], L), ""]
    out += [f"**{L.say('text', 'findings_title')}**", ""] + [f"- **{L.say('finding', key)}.** {text}" for key, text in findings(ctx)] + [""]
    extra = {"risks": "\n".join(risk_lines(ctx)) + "\n",
             "signals": chance_sentence(ctx["null"], len(ctx["weak"])) + "\n\n" + md_table(signals_view(ctx, "md")[0])}
    for number, key in enumerate(SECTIONS, start=1):
        out += [f"## {number}. {L.say('chart', key)}", "", L.explain("chart", key, **V), ""]
        if key in PNG_SIZE:
            out += [picture(ctx, key)]
        if key in extra:
            out += [extra[key]]
    out += [f"## {len(SECTIONS) + 1}. {unnumbered(L.say('section', 'new'))}", "", new_sentence(ctx), ""]
    if ctx["previous"] is not None:
        new_items = ctx["new"][0]
        shown_new = new_items.assign(date=new_items["date"].dt.strftime("%Y-%m-%d"))[["date", "source_type", "title"]].head(ctx["show"])
        out += [md_table(plain_table(shown_new, L))]

    out += [f"## {L.say('section', 'appendix')}", "", L.explain("section", "appendix", **V), ""]
    for _, key, table, _ in appendix_tables(ctx, "md"):
        out += [f"### {unnumbered(L.say('table', key))}", "", L.explain("table", key, **V), "", md_table(table)]
    out += ["### " + L.say("table", "risk_examples"), "", L.explain("table", "risk_examples", **V), ""] + risk_examples(ctx, "md")
    glossary = pd.DataFrame({"Term": list(L.table["glossary"]), "Meaning": [L.explain("glossary", key, **V) for key in L.table["glossary"]]})
    out += ["### " + L.say("section", "glossary"), "", md_table(glossary)]
    out += ["### " + unnumbered(L.say("section", "files")), "", "".join(f"- {path} (written by {script})\n" for path, script in INPUTS.values()) + f"- {RUN_LOG_FILE}\n"]
    return "\n".join(out)


def numbers_block(tables):
    """The tables of one section as HTML, each with its title and one-line note."""
    return "".join(f"<h4>{html.escape(title)}</h4><p class='note'>{html.escape(note)}</p><div class='scroll'>{body}</div>" for title, note, body in tables)


def build_dashboard(ctx, plotly_js):
    """Assemble the dashboard: title, objective and big numbers, then the six cards two per row; every explanation and table in closed toggles."""
    L, V = ctx["labels"], ctx["values"]
    config = {"responsive": True, "displaylogo": False, "displayModeBar": False}
    tables = appendix_tables(ctx, "html")
    figures = dict(ctx["figures"])
    more_label = html.escape(L.say("text", "show_numbers"))
    cards, first = [], True
    for key in SECTIONS:
        span, height = DASHBOARD_GRID[key]
        if key in figures:
            fig = go.Figure(figures[key]).update_layout(title=None, height=height, autosize=True, margin=dict(t=36, b=30, l=8))
            if key == "risks":  # a card is narrower than the report picture: smaller label text so neighbouring labels do not touch
                fig.update_traces(textfont_size=9.5, selector=dict(mode="markers+text"))
            main = fig.to_html(full_html=False, include_plotlyjs=plotly_js if first else False, div_id=f"chart-{key}",
                               default_width="100%", default_height=f"{height}px", config=config)
            first = False
        else:
            view, raw = signals_view(ctx, "html", DASHBOARD_EXAMPLE_WIDTH)
            view = view.drop(columns=[L.say("column", "source_types_recent")])
            main = f"<div class='scroll signals' style='max-height:{height}px'>{html_table(view, raw)}</div>"
        mine = [(unnumbered(L.say("table", tkey)), L.explain("table", tkey, **V), html_table(table, raw)) for group, tkey, table, raw in tables if group == key]
        if key == "risks":
            mine.append((L.say("table", "risk_examples"), L.explain("table", "risk_examples", **V), "".join(risk_examples(ctx, "html"))))
        if key == "signals":
            mine.insert(0, (L.say("text", "chance_title"), chance_sentence(ctx["null"], len(ctx["weak"])), ""))
        cards.append(f"""<section class="card" style="grid-column: span {span}" id="{key}">
  <h2>{html.escape(L.say('chart', key))}</h2><p class="sub">{html.escape(L.say('chart_short', key, **V))}</p>
  {main}
  <details><summary>{more_label}</summary><p class="read">{html.escape(L.explain('chart', key, **V))}</p>{numbers_block(mine)}</details>
</section>""")
    more = [(unnumbered(L.say("table", tkey)), L.explain("table", tkey, **V), html_table(table, raw)) for group, tkey, table, raw in tables if group == "more"]
    glossary = "".join(f"<dt>{html.escape(key)}</dt><dd>{html.escape(L.explain('glossary', key, **V))}</dd>" for key in L.table["glossary"])
    d, (recent, baseline) = ctx["direction"], ctx["per_month"]
    metrics = [(f"{len(ctx['items']):,}", L.say("text", "chip_items")),
               (f"{recent:.0f}", L.say("text", "chip_per_month", before=f"{baseline:.0f}", **V)),
               (f"{d['benefit']:.0f}%", L.say("text", "chip_benefit")), (f"{d['harm']:.0f}%", L.say("text", "chip_harm")),
               (f"{d['both']:.0f}%", L.say("text", "chip_both")), (f"{len(ctx['weak'])}", L.say("text", "chip_signals"))]
    tones = ["", "", "positive", "risk", "", "trending"]  # colour of each big number: benefit green, harm terracotta, weak signals ochre
    metric_html = "".join(f"<div class='metric {tone}'><span class='value'>{html.escape(v)}</span><span class='label'>{html.escape(t)}</span></div>"
                          for (v, t), tone in zip(metrics, tones))
    title = L.say("text", "dashboard_title")
    about = L.say("text", "disclaimer_title")
    dark_map = json.dumps({k.lower(): v for k, v in charts.DARK.items()})  # light colour -> dark colour, for the script at the end of the page
    nav = "".join(f"<a href='#{key}'>{html.escape(L.say('chart', key))}</a>" for key in SECTIONS) + f"<a href='#about'>{html.escape(about)}</a>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}, {ctx['date']}</title>
<script>document.documentElement.dataset.theme = localStorage.getItem("theme") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");</script>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Crimson+Pro:wght@500;600&family=PT+Mono&family=PT+Sans:wght@400;700&display=swap">
<style>
/* "Civic Sage": warm paper surfaces, forest-sage anchors, white cards with a 1px outline, 12px corners, Crimson Pro titles, PT Sans text, PT Mono numbers. */
:root {{ --surface: #F6FBF3; --low: #F1F5ED; --container: #EBEFE8; --high: #E5E9E2; --card: #FFFFFF; --variant: #DBE5E0;
  --ink: #181D18; --muted: #404945; --outline: #707975; --line: #BFC9C4; --primary: #0E5244; --primary-soft: #2D6A5B;
  --positive: #006C49; --risk: #A7382B; --trending: #8D4F00; --trending-soft: #FFDCC0;
  --head: "Crimson Pro", Georgia, serif; --body: "PT Sans", system-ui, -apple-system, "Segoe UI", sans-serif; --mono: "PT Mono", ui-monospace, Menlo, monospace;
  --fast: 120ms ease-out; --enter: 260ms cubic-bezier(.2, 0, 0, 1); --shadow: rgba(24, 29, 24, .08); color-scheme: light; }}
/* Dark mode: the design system's dark tokens; cards on surface-container, the page one step darker. */
:root[data-theme="dark"] {{ --surface: #101510; --low: #181D18; --container: #262B26; --high: #313631; --card: #1C211C; --variant: #404945;
  --ink: #DFE4DC; --muted: #BFC9C4; --outline: #89938F; --line: #404945; --primary: #95D3C0; --primary-soft: #2D6A5B;
  --positive: #6FDBA8; --risk: #FFB4A8; --trending: #FFB877; --trending-soft: #6C3B00; --shadow: rgba(0, 0, 0, .4); color-scheme: dark; }}
* {{ box-sizing: border-box; }}
html {{ scroll-behavior: smooth; }}
body {{ margin: 0; background: var(--surface); color: var(--ink); font: 14px/1.5 var(--body); }}
a {{ color: var(--primary); text-decoration-color: var(--line); text-underline-offset: 3px; transition: text-decoration-color var(--fast); }}
a:hover {{ text-decoration-color: var(--primary); }}
.shell {{ display: grid; grid-template-columns: 240px minmax(0, 1fr); max-width: 1600px; margin: 0 auto; }}
nav {{ position: sticky; top: 0; height: 100vh; overflow-y: auto; padding: 28px 16px; border-right: 1px solid var(--line); background: var(--low); }}
.brand {{ display: block; margin: 0 8px 20px; font: 600 20px/1.2 var(--head); color: var(--primary); text-decoration: none; }}
nav a:not(.brand) {{ display: block; padding: 8px 10px; margin-bottom: 2px; border-radius: 8px; color: var(--muted); text-decoration: none; font-size: 13.5px; line-height: 1.3;
  border-left: 3px solid transparent; transition: background var(--fast), color var(--fast); }}
nav a:not(.brand):hover {{ background: var(--container); color: var(--ink); }}
nav a.active {{ background: var(--variant); color: var(--primary); font-weight: 700; border-left-color: var(--primary); }}
.content {{ min-width: 0; max-width: 1360px; padding: 0 24px 48px; }}
header {{ padding: 40px 0 24px; display: flex; gap: 24px; align-items: flex-start; }} .titles {{ flex: 1; min-width: 0; }}
.theme {{ flex: none; display: inline-flex; align-items: center; gap: 8px; padding: 8px 14px; border-radius: 8px; border: 1px solid var(--line);
  background: var(--card); color: var(--primary); font: 700 13px/20px var(--body); cursor: pointer; transition: background var(--fast); }}
.theme:hover {{ background: var(--container); }} .theme .icon {{ font-size: 16px; line-height: 1; }}
.tag {{ display: inline-block; padding: 4px 12px; border-radius: 9999px; background: var(--variant); color: var(--primary); font: 700 12px/16px var(--body); letter-spacing: .2px; }}
h1 {{ margin: 14px 0 10px; font: 600 44px/48px var(--head); letter-spacing: -.5px; color: var(--ink); max-width: 1100px; text-wrap: balance; }}
.objective {{ margin: 0; font-size: 16px; line-height: 24px; color: var(--muted); max-width: 780px; }}
.metrics {{ display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 16px; margin-bottom: 32px; }}
.metric {{ background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 16px 18px; border-top: 4px solid var(--primary-soft); }}
.metric.positive {{ border-top-color: var(--positive); }} .metric.risk {{ border-top-color: var(--risk); }} .metric.trending {{ border-top-color: var(--trending); }}
.metric .value {{ display: block; font: 600 36px/44px var(--head); font-variant-numeric: tabular-nums; color: var(--primary); }}
.metric.positive .value {{ color: var(--positive); }} .metric.risk .value {{ color: var(--risk); }} .metric.trending .value {{ color: var(--trending); }}
.metric .label {{ display: block; margin-top: 2px; font-size: 12.5px; line-height: 1.35; color: var(--muted); }}
main {{ display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 24px; }}
.card {{ background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 20px 20px 16px; min-width: 0; scroll-margin-top: 16px;
  transition: box-shadow var(--enter); }}
.card:hover {{ box-shadow: 0 8px 24px var(--shadow); }}
.card h2 {{ margin: 0; font: 600 26px/32px var(--head); color: var(--ink); }}
.sub {{ margin: 4px 0 0; font-size: 13.5px; color: var(--muted); }}
.read, .note {{ margin: 0 0 10px; font-size: 13px; color: var(--muted); max-width: 820px; }}
details {{ margin-top: 12px; background: var(--low); padding: 10px 14px; border-radius: 8px; border: 1px solid var(--container); }}
summary {{ cursor: pointer; font: 700 13px/20px var(--body); color: var(--primary); transition: color var(--fast); }}
summary:hover {{ color: var(--primary-soft); }}
details[open] summary {{ margin-bottom: 8px; }}
details details {{ background: var(--card); margin-top: 8px; }} details details summary {{ font-weight: 400; color: var(--ink); }}
h4 {{ margin: 18px 0 4px; font: 700 15px/20px var(--body); color: var(--ink); }}
.scroll {{ overflow-x: auto; }} .signals {{ overflow-y: auto; margin-top: 14px; border: 1px solid var(--container); border-radius: 8px; }}
table {{ border-collapse: collapse; font-size: 13px; width: 100%; }}
th {{ text-align: left; font: 700 12px/16px var(--body); letter-spacing: .2px; color: var(--muted); padding: 8px 10px; vertical-align: bottom;
  position: sticky; top: 0; background: var(--card); border-bottom: 1px solid var(--line); }}
details th {{ background: var(--low); }}
td {{ padding: 7px 10px; vertical-align: top; border-bottom: 1px solid var(--container); }}
tbody tr:nth-child(even) td {{ background: var(--low); }} tbody tr:hover td {{ background: var(--variant); }}
th.num, td.num {{ text-align: right; white-space: nowrap; }} td.num {{ font: 13px/18px var(--mono); }}
.signals td:first-child {{ font-weight: 700; white-space: nowrap; color: var(--trending); }}
.signals td:nth-child(2), .signals td:nth-child(3) {{ white-space: nowrap; font: 13px/18px var(--mono); }}
.about {{ margin-top: 48px; background: var(--card); border: 1px solid var(--line); border-left: 4px solid var(--primary); border-radius: 12px; padding: 28px 32px 24px; scroll-margin-top: 16px; }}
.about h2 {{ margin: 0 0 12px; font: 600 28px/34px var(--head); }} .about p {{ max-width: 900px; color: var(--muted); margin: 0 0 12px; font-size: 15px; line-height: 23px; }}
dl {{ display: grid; grid-template-columns: max-content 1fr; gap: 6px 24px; font-size: 13px; }} dt {{ font-weight: 700; }} dd {{ margin: 0; color: var(--muted); }}
footer {{ margin-top: 24px; font-size: 12px; color: var(--outline); }}
@media (max-width: 1199px) {{ .shell {{ grid-template-columns: 1fr; }} nav {{ display: none; }} .card {{ grid-column: 1 / -1 !important; }}
  .metrics {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }} }}
@media (max-width: 767px) {{ .content {{ padding: 0 16px 32px; }} main {{ gap: 16px; }} h1 {{ font-size: 32px; line-height: 36px; letter-spacing: -.25px; }}
  .metrics {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }} .card h2 {{ font-size: 22px; line-height: 28px; }} }}
@media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; }} html {{ scroll-behavior: auto; }} }}
</style></head><body>
<div class="shell">
<nav aria-label="Sections"><a class="brand" href="#top">{html.escape(L.say('text', 'dashboard_eyebrow').split(' · ')[0])}</a>{nav}</nav>
<div class="content" id="top">
  <header><div class="titles">
    <span class="tag">{html.escape(L.say('text', 'dashboard_eyebrow'))} {ctx['latest']:%d %B %Y}</span>
    <h1>{html.escape(title)}</h1>
    <p class="objective">{html.escape(L.say('text', 'dashboard_objective'))}</p></div>
    <button class="theme" type="button" aria-pressed="false"><span class="icon" aria-hidden="true">☾</span><span class="name">Dark mode</span></button>
  </header>
  <div class="metrics">{metric_html}</div>
  <main>{''.join(cards)}</main>
  <section class="about" id="about">
    <h2>{html.escape(about)}</h2>
    <p>{html.escape(SOURCE_BIAS)} {html.escape(evidence_note(ctx['items'], L))}</p>
    <p>{html.escape(L.explain('section', 'about', **V))} {html.escape(key_numbers(ctx))} {html.escape(new_sentence(ctx))}</p>
    <details><summary>{html.escape(L.say('section', 'glossary'))}</summary><dl>{glossary}</dl></details>
    {''.join(f"<details><summary>{html.escape(t)}</summary><p class='note'>{html.escape(n)}</p><div class='scroll'>{b}</div></details>" for t, n, b in more)}
  </section>
</div>
</div>
<script>
// plotly measures each chart when it is drawn; resize once the fonts and the grid are final
window.addEventListener("load", () => {{ document.querySelectorAll(".plotly-graph-div").forEach(d => Plotly.Plots.resize(d)); paint(); }});
// dark mode: swap each chart colour for its dark step (report_charts.DARK), keeping the light version to swap back
const DARK = {dark_map};
const swap = text => text.replace(/#[0-9a-f]{{6}}\\b|"white"/gi, c => {{ const d = DARK[c.replace(/"/g, "").toLowerCase()]; return d ? (c[0] === '"' ? `"${{d}}"` : d) : c; }});
function paint() {{
  const dark = document.documentElement.dataset.theme === "dark", button = document.querySelector(".theme");
  button.setAttribute("aria-pressed", dark); button.querySelector(".icon").textContent = dark ? "☀" : "☾";
  button.querySelector(".name").textContent = dark ? "Light mode" : "Dark mode";
  document.querySelectorAll(".plotly-graph-div").forEach(d => {{
    d.light ??= [JSON.stringify(d.data), JSON.stringify(d.layout)];
    Plotly.react(d, ...d.light.map(t => JSON.parse(dark ? swap(t) : t)));
  }});
}}
document.querySelector(".theme").addEventListener("click", () => {{
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next; localStorage.setItem("theme", next); paint();
}});
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", e => {{
  if (!localStorage.getItem("theme")) {{ document.documentElement.dataset.theme = e.matches ? "dark" : "light"; paint(); }}
}});
// highlight in the left rail the section being read
const links = new Map([...document.querySelectorAll("nav a[href^='#']")].map(a => [a.getAttribute("href").slice(1), a]));
const spy = new IntersectionObserver(entries => entries.forEach(e => {{ if (e.isIntersecting) {{ links.forEach(a => a.classList.remove("active")); links.get(e.target.id)?.classList.add("active"); }} }}),
  {{ rootMargin: "-20% 0px -70% 0px" }});
document.querySelectorAll("main .card, #about").forEach(el => spy.observe(el));
</script>
</body></html>
"""

def main():
    """Read the options and inputs, build the report and the dashboard, optionally save the snapshot, print a summary."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out-dir", default=str(OUT_DIR), help=f"folder of the report and the dashboard (default: {OUT_DIR})")
    parser.add_argument("--snapshots", default=str(SNAPSHOT_DIR), help=f"folder of the snapshots (default: {SNAPSHOT_DIR})")
    parser.add_argument("--effect-areas", default=str(EFFECT_AREAS_FILE), help=f"area of a child's life of each category (default: {EFFECT_AREAS_FILE})")
    parser.add_argument("--risk-register", default=str(RISK_REGISTER_FILE), help=f"risk register, for the short names (default: {RISK_REGISTER_FILE})")
    parser.add_argument("--effect-months", type=int, default=0, help="effects chart: only the last N months back from the newest item (default: 0 = all dates)")
    parser.add_argument("--min-quarter-items", type=int, default=20, help="framing chart: leave out quarters with fewer items that state a direction - a judgement call (default: 20)")
    parser.add_argument("--flat-change", type=float, default=0.5, help="attention and risk charts: a share change within +/- this many points is drawn as 'about the same' - a judgement call (default: 0.5)")
    parser.add_argument("--signals-shown", type=int, default=10, help="weak signals listed in the weak-signal table (default: 10; all are in the appendix)")
    parser.add_argument("--png-scale", type=float, default=2, help="pixel density of the chart pictures (default: 2)")
    parser.add_argument("--no-png", action="store_true", help="do not make the chart pictures (the report then says where to see the charts)")
    parser.add_argument("--labels", default=str(LABELS_FILE), help=f"plain-language names of headings, columns and values (default: {LABELS_FILE})")
    parser.add_argument("--run-log", default=str(RUN_LOG_FILE), help=f"collection log (default: {RUN_LOG_FILE})")
    parser.add_argument("--date", default="", help="date of the report, YYYY-MM-DD (default: date of the newest item)")
    parser.add_argument("--save-snapshot", action="store_true", help="also write data/snapshots/<date>/ for the next comparison")
    parser.add_argument("--recent-months", type=int, default=3, help="recent window, as in trends.py - a judgement call (default: 3)")
    parser.add_argument("--baseline-months", type=int, default=12, help="baseline window, as in trends.py - a judgement call (default: 12)")
    parser.add_argument("--new-topic-share", type=float, default=0.5, help="a topic is new when more than this share of its items is new - a judgement call (default: 0.5)")
    parser.add_argument("--topic-names", default=str(TOPIC_NAMES_FILE), help=f"plain names of the topics (default: {TOPIC_NAMES_FILE})")
    parser.add_argument("--name-overlap", type=float, default=0.5, help="a topic takes an earlier topic's name when at least this share of its items were in it - a judgement call (default: 0.5)")
    parser.add_argument("--name-matches", default=str(NAME_MATCHES_FILE), help=f"trace of the names carried over (default: {NAME_MATCHES_FILE})")
    parser.add_argument("--topics-rising", type=int, default=8, help="topics drawn in the rising-topics chart (default: 8)")
    parser.add_argument("--min-topic-recent", type=int, default=10, help="rising-topics chart: fewest items in the recent window - a judgement call (default: 10)")
    parser.add_argument("--volume-months", type=int, default=24, help="months drawn in the items-per-month chart (default: 24)")
    parser.add_argument("--months", type=int, default=12, help="months shown in the monthly table of the appendix (default: 12)")
    parser.add_argument("--show", type=int, default=15, help="rows of the table of new items (default: 15)")
    parser.add_argument("--topics-shown", type=int, default=15, help="topics listed in the topic table, by recent items; possible new themes are always added (default: 15)")
    parser.add_argument("--examples", type=int, default=3, help="newest items shown under each topic (default: 3)")
    parser.add_argument("--risk-examples", type=int, default=5, help="newest items shown under each risk (default: 5)")
    parser.add_argument("--example-width", type=int, default=110, help="longest title shown, in characters (default: 110)")
    parser.add_argument("--plotly-js", choices=["cdn", "inline"], default="cdn", help="load plotly from the internet or copy it into the file (default: cdn)")
    args = parser.parse_args()

    tables = {key: read_input(key) for key in ["topics", "groups", "monthly", "rising", "weak", "risks", "risk_items"]}
    for key in ["items", "topics_items"]:
        read_input(key)
    items, n_out = load_items(INPUTS["items"][0], INPUTS["topics_items"][0], False)
    latest, recent_start, baseline_start = assign_windows(items, args.recent_months, args.baseline_months)
    date = args.date or latest.strftime("%Y-%m-%d")
    if not is_date(date):
        raise SystemExit(f"--date '{date}' is not a date written YYYY-MM-DD")

    if not Path(args.labels).exists():
        raise SystemExit(f"{args.labels} not found: it holds the plain-language names used in the report.")
    labels = Labels(args.labels)
    previous = previous_snapshot(args.snapshots, date)
    ctx = dict(tables, items=items, n_out=n_out, latest=latest, recent_start=recent_start, baseline_start=baseline_start,
               date=date, show=args.show, labels=labels, topics_shown=args.topics_shown, examples=args.examples,
               risk_examples=args.risk_examples, example_width=args.example_width,
               values=dict(latest=f"{latest:%Y-%m-%d}", recent_start=f"{recent_start:%Y-%m-%d}", baseline_start=f"{baseline_start:%Y-%m-%d}",
                           recent_months=args.recent_months, baseline_months=args.baseline_months,
                           new_topic_share_pct=round(100 * args.new_topic_share)), months=args.months, previous=previous, log=collection_log(args.run_log))
    ctx["new"] = new_since(items, tables["weak"], tables["topics"], previous, args.new_topic_share) if previous else None
    ctx["null"] = pd.read_csv(NULL_FILE) if NULL_FILE.exists() else None
    ctx["trend_items"] = int(tables["monthly"].loc[tables["monthly"]["dimension"] == "all", "items"].sum())
    if ctx["trend_items"] != len(items):
        print(f"WARNING: trends_monthly.csv counts {ctx['trend_items']} items, this report {len(items)}: rerun trends.py and risks.py")
    ctx["monthly_table"] = monthly_table(tables["monthly"], args.months)
    for path in [args.effect_areas, args.risk_register]:
        if not Path(path).exists():
            raise SystemExit(f"{path} not found")
    areas = pd.read_csv(args.effect_areas, dtype=str, keep_default_na=False)
    register = pd.read_csv(args.risk_register, dtype=str, keep_default_na=False)
    ctx.update(effects=effect_table(items, areas, args.effect_months, latest), direction=direction_shares(items),
               attention=attention_table(tables["rising"], areas),
               risk_view=risk_table(tables["risks"], register), volume=volume_table(tables["monthly"], args.volume_months),
               per_month=per_month(items, args.recent_months, args.baseline_months),
               signals=signals_table(tables["weak"], args.signals_shown, labels, items), flat_change=args.flat_change)
    ctx["framing"], n_dropped = framing_table(items, latest, args.min_quarter_items)
    names = pd.read_csv(args.topic_names, dtype=str, keep_default_na=False).set_index("topic_name")["display_name"] if Path(args.topic_names).exists() else pd.Series(dtype=str)
    names, matches = carry_names(items, names, args.snapshots, date, args.name_overlap)
    Path(args.name_matches).parent.mkdir(parents=True, exist_ok=True)
    matches.to_csv(args.name_matches, index=False)
    ctx["rising_topics"], unnamed = rising_topics(tables["rising"], tables["topics"], names, args.min_topic_recent, args.topics_rising)
    missing = sorted(set(tables["rising"].loc[(tables["rising"]["kind"] == "category") & (tables["rising"]["unit"] != "none"), "unit"]) - set(areas["category"]))
    if missing:
        print(f"WARNING: categories not in {args.effect_areas}: {', '.join(missing)}; left out of the effects chart, shown as context in the attention chart")
    null = ctx["null"]
    min_types = str(null["min_source_types"].iloc[0]) if null is not None and len(null) and "min_source_types" in null.columns else "the number set in trends.py (--min-source-types)"
    ctx["values"].update(min_source_types=min_types)
    ctx["values"].update(min_topic_recent=args.min_topic_recent, topics_rising=args.topics_rising, volume_months=args.volume_months, effect_period=f"last {args.effect_months} months" if args.effect_months else "all dates",
                         min_quarter_items=args.min_quarter_items, flat_change=args.flat_change, signals_shown=args.signals_shown)
    ctx["figures"] = build_figures(ctx)
    out_dir = Path(args.out_dir)
    ctx["out_dir"] = out_dir
    ctx["pngs"], ctx["png_error"] = ({}, "switched off with --no-png") if args.no_png else save_pngs(ctx["figures"], out_dir / CHART_SUBDIR / date, args.png_scale)
    if ctx["png_error"] and not args.no_png:
        print(f"WARNING: chart pictures not made ({ctx['png_error']}); the report says so and the dashboard still has the charts")

    out_dir.mkdir(parents=True, exist_ok=True)
    report_path, dashboard_path = out_dir / f"{date}.md", out_dir / "dashboard.html"
    report_path.write_text(build_markdown(ctx), encoding="utf-8")
    dashboard_path.write_text(build_dashboard(ctx, True if args.plotly_js == "inline" else "cdn"), encoding="utf-8")
    if args.save_snapshot:
        if (Path(args.snapshots) / date).exists():
            print(f"Snapshot {date} already exists: replaced")
        save_snapshot(Path(args.snapshots) / date, items, tables["topics"], tables["weak"], tables["risks"])

    print(f"Items in scope: {len(items)} ({n_out} out of scope left out); newest item {latest:%Y-%m-%d}; report date {date}")
    d = ctx["direction"]
    print(f"Framing chart: {len(ctx['framing'])} quarters drawn, {n_dropped} left out (fewer than {args.min_quarter_items} items stating a direction)")
    print(f"Effect direction: {d['directional']} items state one ({d['benefit']:.1f}% benefit, {d['harm']:.1f}% harm, {d['both']:.1f}% both); "
          f"{d['none']:.1f}% of all items state none")
    if previous is None:
        print("Previous snapshot: none (nothing listed as new)")
    else:
        new_items, new_topics, new_weak, n_gone = ctx["new"]
        print(f"Previous snapshot: {previous.name}; {len(new_items)} new items, {len(new_topics)} new topics, "
              f"{len(new_weak)} new weak signals; {n_gone} of its items no longer in scope or kept")
    print(f"Rising topics: {len(ctx['rising_topics'])} drawn (at least {args.min_topic_recent} recent items)")
    print(f"Topic names carried over from an earlier snapshot: {len(matches)} (trace in {args.name_matches})")
    if unnamed:
        print(f"Topics shown by their words, not named in {args.topic_names}: {', '.join(unnamed)}")
    if labels.missing:
        print(f"Not in {args.labels} (shown as written): {', '.join(sorted(labels.missing))}")
    print("Wrote:")
    print(f"  {report_path}\n  {dashboard_path}")
    if ctx["pngs"]:
        print(f"  {len(ctx['pngs'])} chart pictures in {out_dir / CHART_SUBDIR / date}/")
    if args.save_snapshot:
        print(f"  {Path(args.snapshots) / date}/ (snapshot)")


if __name__ == "__main__":
    main()
