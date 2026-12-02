"""Write the scan report (Markdown) and the dashboard (HTML) from the measured tables.

Inputs, all written by earlier steps (this script measures nothing new except
the comparison with the previous snapshot and a few counts):
  data/clean/items_tagged.csv  (categorize.py) + data/item_topics.csv (cluster.py),
      joined and filtered as in trends.py: items out of scope by decision are
      left out and counted
  data/topics.csv and data/topic_groups.csv  (cluster.py)
  data/trends_monthly.csv, data/trends_rising.csv, data/weak_signals.csv  (trends.py)
  data/risk_evidence.csv  (risks.py)
  data/run_log.csv  (the collectors)
A missing input stops the run and names the script to run first.

Outputs (no date or time of the run is written, so the same inputs give the
same files):
  reports/<date>.md      the weekly report: key numbers, six charts with one line
                         each, what is new, then an appendix of every detail table
  reports/charts/<date>/<n>_<chart>.png  the six chart pictures linked by the report
  reports/dashboard.html the same six charts on one screen (3 x 2 tiles), each
                         tile's tables in a "Details" pop-up
  with --save-snapshot: data/snapshots/<date>/ (items.csv, topics.csv,
      weak_signals.csv, risk_evidence.csv), the base of the next comparison.

<date> is --date, by default the date of the newest item (not today's date,
so a rerun on the same data gives the same file name).

The six charts (drawn by report_charts.py, wording in report_labels.csv, kind "chart"):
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
  6. Weak signals: the first --signals-shown rows of weak_signals.csv, items in
     the baseline and the recent window. Which terms are weak signals is decided
     by trends.py and its options, not here.
  Attention up / down (charts 3 and 4): a share change within --flat-change
  points is drawn as "about the same" (a judgement call).

The chart pictures are made with kaleido, which needs a Chrome it can start. If
it fails, the report says so in place of each picture and the run goes on
(the dashboard does not need them); --no-png skips them.

Appendix (also in the dashboard's pop-ups): the tables behind each chart; the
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
copied into the file (about 4 MB), so the page works offline.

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
    python report.py
    python report.py --save-snapshot
    python report.py --date 2026-11-29 --show 20 --months 18
    python report.py --topics-shown 25 --examples 5 --risk-examples 8
    python report.py --plotly-js inline
    python report.py --out-dir /tmp/reports --snapshots /tmp/snapshots
    python report.py --effect-months 15 --signals-shown 8 --flat-change 1
    python report.py --no-png
"""

import argparse
import html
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
PNG_SIZE = {"effects": (900, 420), "framing": (900, 380), "attention": (900, 460), "risks": (900, 520), "evidence": (900, 380), "signals": (900, 340)}
# Which areas of a child's life each category is, and its short name (decided 2 Dec, see categorize.py).
EFFECT_AREAS_FILE = Path("config/effect_areas.csv")
# The analyst's risk register: its optional short_name column labels the risk chart.
RISK_REGISTER_FILE = Path("config/risk_register.csv")
# Source types collected as a headline only (no abstract), as the collectors write them.
HEADLINE_SOURCES = ["news", "policy"]
# The values of effect_direction written by categorize.py, in a fixed order.
DIRECTIONS = ["benefit", "harm", "both", "none"]
SNAPSHOT_DIR = Path("data/snapshots")
# The source types in a fixed order, each with its own colour (slots 1-4 of the validated
# default palette, adjacent pairs pass the colour-blind check). Colour follows the source, never its rank.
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
    head = "".join(f"<th>{html.escape(str(name))}</th>" for name in table.columns)
    rows = "".join("<tr>" + "".join(f"<td>{cell(value) if name in raw else html.escape(cell(value))}</td>"
                                    for name, value in zip(table.columns, row)) + "</tr>"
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
    log = log.sort_values("time", kind="stable")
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


def risk_table(risks, register):
    """The risk evidence with the short name of each risk from the register (the full name when it has none)."""
    short = register.set_index("risk_id")["short_name"] if "short_name" in register.columns else pd.Series(dtype=str)
    table = risks.copy()
    table["short_name"] = [short.get(rid, "") or name for rid, name in zip(table["risk_id"], table["risk"])]
    for column in ["impact_value", "probability", "items", "items_recent", "score"]:
        table[column] = pd.to_numeric(table[column])
    table["change"] = pd.to_numeric(table["share_recent"]) - pd.to_numeric(table["share_baseline"])
    return table.sort_values(["score", "risk_id"], ascending=[False, True], kind="stable").reset_index(drop=True)


def evidence_tables(items, labels):
    """Share of items per source type (plus a 'children' row with none collected) and per age group, with short plain names."""
    sources = items["source_type"].value_counts().reindex(list(SOURCE_COLORS)[::-1], fill_value=0).sort_values(ascending=False)
    sources = sources.rename(lambda name: labels.say("short", name)).rename_axis("label").reset_index(name="items")
    sources.loc[len(sources)] = [labels.say("short", "children_source"), 0]
    ages = items["age_band"].value_counts().rename(lambda name: labels.say("short", name)).rename_axis("label").reset_index(name="items")
    for table in (sources, ages):
        table["share_%"] = 100 * table["items"] / len(items)
    return sources, ages


def signals_table(weak, n, labels):
    """The first `n` weak signals in the order of weak_signals.csv, topics named by their typical words."""
    table = weak.head(n).copy()
    table["unit"] = [plain_name(unit, labels) if kind == "topic" else unit for kind, unit in zip(table["kind"], table["unit"])]
    for column in ["items_baseline", "items_recent"]:
        table[column] = pd.to_numeric(table[column])
    return table


def build_figures(ctx):
    """Build the six plotly figures, in reading order, as (key, figure) pairs; titles from report_labels.csv."""
    L, V, flat = ctx["labels"], ctx["values"], ctx["flat_change"]
    say = lambda key, **extra: L.say("chart_text", key, **{**V, **extra})
    sources, ages = ctx["evidence"]
    risks = ctx["risk_view"]
    impact_names = {int(value): L.say("impact", letter) for value, letter in zip(risks["impact_value"], risks["impact"])}
    figures = [("effects", charts.effects_chart(ctx["effects"], L.say("chart", "effects"), say)),
               ("framing", charts.framing_chart(ctx["framing"], L.say("chart", "framing"), say)),
               ("attention", charts.attention_chart(ctx["attention"], L.say("chart", "attention"), flat, say)),
               ("risks", charts.risk_chart(risks, L.say("chart", "risks"), flat, say, impact_names)),
               ("evidence", charts.evidence_chart(sources, ages, L.say("chart", "evidence"), say)),
               ("signals", charts.signals_chart(ctx["signals"], L.say("chart", "signals"), say))]
    return figures


def save_pngs(figures, folder, scale):
    """Save each figure as <n>_<key>.png (kaleido); return {key: path} and the error text when the export fails."""
    folder.mkdir(parents=True, exist_ok=True)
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
    """One sentence of counts: newest item, items analysed and left out, and the direction shares."""
    d, items = ctx["direction"], ctx["items"]
    return (f"Newest item: {ctx['latest']:%Y-%m-%d}. Items analysed: {len(items)} ({ctx['n_out']} left out as out of scope). "
            f"Of the {d['directional']} items whose text states a direction, {d['benefit']:.0f}% are framed as benefit, "
            f"{d['harm']:.0f}% as harm and {d['both']:.0f}% as both; {d['none']:.0f}% of all items state none "
            f"({d['none_headline']:.0f}% of those are news or policy items, which have a headline only).")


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
            ("evidence", "sources_by_type", plain_table(by_source.reset_index(), L), ()),
            ("evidence", "age_bands", plain_table(ages, L), ()),
            ("signals", "weak", plain_table(weak, L), ()),
            ("more", "topic_overview", plain_table(overview, L), raw),
            ("more", "groups", plain_table(ctx["groups"][["group_name", "n_topics", "size", "first_date", "last_date"]], L), ()),
            ("more", "monthly", plain_table(ctx["monthly_table"], L), ()),
            ("more", "log", plain_table(log, L), ())]


def build_markdown(ctx):
    """Assemble the Markdown report: key numbers, the six charts with one line each, what is new, then the appendix of tables."""
    L, V = ctx["labels"], ctx["values"]
    out = [f"# GenAI and children: weekly scan, {ctx['date']}", ""]
    if ctx["trend_items"] != len(ctx["items"]):
        out += [f"**Warning:** trends_monthly.csv counts {ctx['trend_items']} items but this report uses {len(ctx['items'])}: "
                "rerun trends.py and risks.py on the current data (same --exclude-url), or the charts below do not match.", ""]
    out += [L.explain("section", "about", **V), "", key_numbers(ctx), "", SOURCE_BIAS, ""]
    extra = {"risks": "\n".join(risk_lines(ctx)) + "\n",
             "evidence": f"{100 * ctx['items']['age_band'].isin(AGE_GIVEN).mean():.1f}% of the items name an age inside 0-8.\n",
             "signals": chance_sentence(ctx["null"], len(ctx["weak"])) + "\n\n" + "\n".join(
                 f"- **{row.unit}** ({row.items_baseline} → {row.items_recent} items): {shorten(row.example_title, ctx['example_width'])}"
                 for row in ctx["signals"].itertuples()) + "\n"}
    for number, (key, _) in enumerate(ctx["figures"], start=1):
        out += [f"## {number}. {L.say('chart', key)}", "", L.explain("chart", key, **V), "", picture(ctx, key)]
        if key in extra:
            out += [extra[key]]
    out += [f"## {len(ctx['figures']) + 1}. {unnumbered(L.say('section', 'new'))}", "", new_sentence(ctx), ""]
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


def build_dashboard(ctx, plotly_js):
    """Assemble a one-screen dashboard: a header of key numbers, six chart tiles in a 3 x 2 grid, each table in a pop-up."""
    L, V = ctx["labels"], ctx["values"]
    config = {"responsive": True, "displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"]}
    tables = appendix_tables(ctx, "html")
    tiles, dialogs = [], []
    for number, (key, fig) in enumerate(ctx["figures"]):
        fig = go.Figure(fig).update_layout(title=None, height=None, autosize=True, margin=dict(t=30))
        side = ""
        if key == "risks":  # a tile is too small for two-line labels: numbers on the bubbles, names and counts in a list beside them
            fig.update_traces(text=list(ctx["risk_view"]["risk_id"]), textposition="top center", selector=dict(mode="markers+text"))
            side = "<ol class='risk-list'>" + "".join(
                f"<li><b>{html.escape(r.risk_id)} {html.escape(r.short_name)}</b> <span title='{html.escape(r.risk)}'>score {r.score}</span>"
                f"<br><span class='n'>{html.escape(L.say('chart_text', 'risk_counts', recent=r.items_recent, all=r.items))}</span></li>" for r in ctx["risk_view"].itertuples()) + "</ol>"
        body = fig.to_html(full_html=False, include_plotlyjs=plotly_js if number == 0 else False, div_id=f"chart-{key}",
                           default_height="100%", default_width="100%", config=config)
        mine = "".join(f"<h4>{html.escape(unnumbered(L.say('table', tkey)))}</h4><p class='note'>{html.escape(L.explain('table', tkey, **V))}</p>{html_table(table, raw)}"
                       for group, tkey, table, raw in tables if group == key)
        if key == "risks":
            mine += f"<h4>{html.escape(L.say('table', 'risk_examples'))}</h4>" + "".join(risk_examples(ctx, "html"))
        caption = L.explain("chart", key, **V)
        dialogs.append(f"<dialog id='d-{key}'><button class='close' aria-label='Close'>×</button><h3>{html.escape(L.say('chart', key))}</h3>"
                       f"<p class='note'>{html.escape(caption)}</p>{mine}</dialog>")
        tiles.append(f"<section class='tile t-{key}'><div class='head'><h2>{html.escape(L.say('chart', key))}</h2>"
                     f"<button data-open='d-{key}'>Details</button></div><p class='cap' title='{html.escape(caption)}'>{html.escape(caption)}</p>"
                     f"<div class='body'><div class='plot'>{body}</div>{side}</div></section>")
    more = "".join(f"<h4>{html.escape(unnumbered(L.say('table', tkey)))}</h4><p class='note'>{html.escape(L.explain('table', tkey, **V))}</p>{html_table(table, raw)}"
                   for group, tkey, table, raw in tables if group == "more")
    glossary = "".join(f"<dt>{html.escape(key)}</dt><dd>{html.escape(L.explain('glossary', key, **V))}</dd>" for key in L.table["glossary"])
    dialogs.append(f"<dialog id='d-about'><button class='close' aria-label='Close'>×</button><h3>{html.escape(L.say('section', 'about'))}</h3>"
                   f"<p>{html.escape(L.explain('section', 'about', **V))}</p><p>{html.escape(SOURCE_BIAS)}</p>"
                   f"<p>{html.escape(new_sentence(ctx))}</p><h4>{html.escape(L.say('section', 'glossary'))}</h4><dl>{glossary}</dl>{more}</dialog>")
    d = ctx["direction"]
    chips = [(f"{len(ctx['items'])}", L.say("text", "chip_items")), (f"{ctx['n_out']}", L.say("text", "chip_out")),
             (f"{d['benefit']:.0f}% / {d['harm']:.0f}% / {d['both']:.0f}%", L.say("text", "chip_direction")),
             (f"{d['none']:.0f}%", L.say("text", "chip_none")), (f"{ctx['latest']:%Y-%m-%d}", L.say("text", "chip_newest"))]
    chip_html = "".join(f"<span class='chip'><b>{html.escape(v)}</b> {html.escape(t)}</span>" for v, t in chips)
    title = f"GenAI and children: scan dashboard, {ctx['date']}"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
* {{ box-sizing: border-box; }}
html, body {{ height: 100%; margin: 0; }}
body {{ font: 13px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; color: #191919; background: #f4f5f7; display: grid; grid-template-rows: auto 1fr; }}
header {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; padding: 10px 16px; background: #fff; border-bottom: 1px solid #e2e4e8; }}
header h1 {{ font-size: 16px; margin: 0; margin-right: auto; }}
.chip {{ font-size: 12px; color: #555; }} .chip b {{ color: #191919; font-variant-numeric: tabular-nums; }}
main {{ display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); grid-template-rows: repeat(2, minmax(0, 1fr)); gap: 10px; padding: 10px; min-height: 0; }}
.tile {{ background: #fff; border: 1px solid #e2e4e8; border-radius: 6px; padding: 8px 10px 4px; display: flex; flex-direction: column; min-height: 0; min-width: 0; }}
.t-effects {{ grid-column: span 5; }} .t-framing {{ grid-column: span 3; }} .t-attention {{ grid-column: span 4; }}
.t-risks {{ grid-column: span 5; }} .t-evidence {{ grid-column: span 4; }} .t-signals {{ grid-column: span 3; }}
.head {{ display: flex; align-items: baseline; gap: 8px; }} .head h2 {{ font-size: 13.5px; margin: 0; flex: 1; }}
.cap {{ margin: 2px 0 0; color: #666; font-size: 11.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.body {{ flex: 1; min-height: 0; display: flex; gap: 8px; }} .plot {{ flex: 1; min-width: 0; min-height: 0; }} .plot > div {{ height: 100%; }}
.risk-list {{ list-style: none; margin: 28px 0 0; padding: 0; width: 38%; font-size: 11.5px; overflow-y: auto; display: grid; gap: 4px; align-content: start; }}
.risk-list .n {{ color: #666; font-variant-numeric: tabular-nums; }}
button {{ font: inherit; font-size: 12px; border: 1px solid #d0d4da; background: #fff; border-radius: 4px; padding: 2px 8px; cursor: pointer; color: #191919; }}
button:hover {{ background: #f0f2f5; }} button:focus-visible {{ outline: 2px solid #257de0; outline-offset: 1px; }}
dialog {{ width: min(1100px, 94vw); max-height: 88vh; border: 1px solid #d0d4da; border-radius: 8px; padding: 18px 22px; }}
dialog::backdrop {{ background: rgba(25, 25, 25, .35); }} dialog h3 {{ margin-top: 0; }} dialog h4 {{ margin: 18px 0 4px; }}
.close {{ float: right; font-size: 18px; line-height: 1; }}
table {{ border-collapse: collapse; font-size: 12px; display: block; overflow-x: auto; }} th, td {{ border-bottom: 1px solid #e6e6e6; padding: 3px 8px; text-align: left; vertical-align: top; }}
th {{ color: #666; font-weight: 600; }} .note {{ color: #555; }} dt {{ font-weight: 600; margin-top: 6px; }} dd {{ margin: 0 0 0 14px; }}
@media (max-width: 1100px), (max-height: 640px) {{
  body {{ display: block; height: auto; }} main {{ grid-template-columns: 1fr; grid-template-rows: none; }}
  .tile {{ grid-column: auto !important; height: 440px; }}
}}
</style></head><body>
<header><h1>{html.escape(title)}</h1>{chip_html}<button data-open="d-about">About, glossary, topics, log</button></header>
<main>{''.join(tiles)}</main>
{''.join(dialogs)}
<script>
document.querySelectorAll("[data-open]").forEach(b => b.addEventListener("click", () => document.getElementById(b.dataset.open).showModal()));
document.querySelectorAll("dialog .close").forEach(b => b.addEventListener("click", () => b.closest("dialog").close()));
document.querySelectorAll("dialog").forEach(d => d.addEventListener("click", e => {{ if (e.target === d) d.close(); }}));
// plotly measures each chart when it is drawn; resize once the grid has its final size
window.addEventListener("load", () => document.querySelectorAll(".plotly-graph-div").forEach(d => Plotly.Plots.resize(d)));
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
    parser.add_argument("--signals-shown", type=int, default=5, help="weak signals drawn in the chart (default: 5; all are in the appendix)")
    parser.add_argument("--png-scale", type=float, default=2, help="pixel density of the chart pictures (default: 2)")
    parser.add_argument("--no-png", action="store_true", help="do not make the chart pictures (the report then says where to see the charts)")
    parser.add_argument("--labels", default=str(LABELS_FILE), help=f"plain-language names of headings, columns and values (default: {LABELS_FILE})")
    parser.add_argument("--run-log", default=str(RUN_LOG_FILE), help=f"collection log (default: {RUN_LOG_FILE})")
    parser.add_argument("--date", default="", help="date of the report, YYYY-MM-DD (default: date of the newest item)")
    parser.add_argument("--save-snapshot", action="store_true", help="also write data/snapshots/<date>/ for the next comparison")
    parser.add_argument("--recent-months", type=int, default=3, help="recent window, as in trends.py - a judgement call (default: 3)")
    parser.add_argument("--baseline-months", type=int, default=12, help="baseline window, as in trends.py - a judgement call (default: 12)")
    parser.add_argument("--new-topic-share", type=float, default=0.5, help="a topic is new when more than this share of its items is new - a judgement call (default: 0.5)")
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
               risk_view=risk_table(tables["risks"], register), evidence=evidence_tables(items, labels),
               signals=signals_table(tables["weak"], args.signals_shown, labels), flat_change=args.flat_change)
    ctx["framing"], n_dropped = framing_table(items, latest, args.min_quarter_items)
    missing = sorted(set(tables["rising"].loc[(tables["rising"]["kind"] == "category") & (tables["rising"]["unit"] != "none"), "unit"]) - set(areas["category"]))
    if missing:
        print(f"WARNING: categories not in {args.effect_areas}: {', '.join(missing)}; left out of the effects chart, shown as context in the attention chart")
    null = ctx["null"]
    min_types = str(null["min_source_types"].iloc[0]) if null is not None and len(null) and "min_source_types" in null.columns else "the number set in trends.py (--min-source-types)"
    ctx["values"].update(min_source_types=min_types)
    ctx["values"].update(effect_period=f"last {args.effect_months} months" if args.effect_months else "all dates",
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
