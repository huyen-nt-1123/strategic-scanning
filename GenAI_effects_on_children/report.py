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
  reports/<date>.md      the weekly report
  reports/dashboard.html monthly volume by source type, category share by
                         month, weak signals, risk table, the risk matrix
  with --save-snapshot: data/snapshots/<date>/ (items.csv, topics.csv,
      weak_signals.csv, risk_evidence.csv), the base of the next comparison.

<date> is --date, by default the date of the newest item (not today's date,
so a rerun on the same data gives the same file name).

Topics section: one row per topic (not the leftovers, not out of scope) with its
items, items in the two windows, growth, the source types of the recent window,
and its --examples newest items as links; the --topics-shown topics with the
most recent items, plus every topic labelled a possible new theme. Risks
section: under the table, the --risk-examples newest items counted for each
risk (from risk_items.csv), as links. The headlines are examples of what is
published, not proof of an effect.

The weak-signal section also quotes the chance check of trends.py (data/trends_null.csv,
written when trends.py runs with --null-runs); without that file it says the check was not run.

Report sections: source bias and age bands; what is new since the last
snapshot; volume per month; categories (recent versus baseline window);
topics (candidate new themes, groups); weak signals; risk register and
matrix; collection log; files used.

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

Most wording for readers (section titles, one-line explanations of each table, column
headings, the plain names of coded values such as source types, age groups and
responses, and the glossary) is read from config/report_labels.csv; the
sentences that carry counts are written in the code
(--labels), so it can be edited without touching the code. Topic and group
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
"""

import argparse
import html
import os
import re
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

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
CHART_FILE = Path("reports/risk_matrix.png")
OUT_DIR = Path("reports")
SNAPSHOT_DIR = Path("data/snapshots")
# The source types in a fixed order, each with its own colour (slots 1-4 of the validated
# default palette, adjacent pairs pass the colour-blind check). Colour follows the source, never its rank.
SOURCE_COLORS = {"peer_reviewed": "#257de0", "preprint": "#f47230", "policy": "#00b894", "news": "#f2a600"}
# One-hue ramp, light to dark, for the category heatmap.
HEAT_SCALE = ["#eef3fb", "#9db9e3", "#1d4f9c"]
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


def build_markdown(ctx):
    """Assemble the Markdown report from the prepared tables in `ctx`, in plain language."""
    L, V, items, show = ctx["labels"], ctx["values"], ctx["items"], ctx["show"]
    out = [f"# GenAI and children: weekly scan, {ctx['date']}", ""]
    if ctx["trend_items"] != len(items):
        out += [f"**Warning:** trends_monthly.csv counts {ctx['trend_items']} items but this report uses {len(items)}: "
                "rerun trends.py and risks.py on the current data (same --exclude-url), or the tables below do not match.", ""]
    out += [heading(L, "about", V),
            f"Newest item: {ctx['latest']:%Y-%m-%d}. Items analysed: {len(items)}. "
            f"Items left out because the analyst decided they are out of scope: {ctx['n_out']}.", ""]
    glossary = pd.DataFrame({"Term": list(L.table["glossary"]), "Meaning": [L.explain("glossary", key, **V) for key in L.table["glossary"]]})
    out += [heading(L, "glossary", V), md_table(glossary)]

    out += [heading(L, "sources", V), SOURCE_BIAS, ""]
    by_source = pd.crosstab(items["source_type"], items["window"].replace("", "older")).reindex(columns=["older", "baseline", "recent"], fill_value=0)
    by_source.insert(0, "weight", items.groupby("source_type")["weight"].first())
    by_source["total"] = by_source[["older", "baseline", "recent"]].sum(axis=1)
    out += [block(L, "sources_by_type", V), md_table(plain_table(by_source.reset_index(), L))]
    ages = items["age_band"].value_counts().rename_axis("age_band").reset_index(name="items")
    ages["share_%"] = 100 * ages["items"] / len(items)
    out += [block(L, "age_bands", V), f"{100 * items['age_band'].isin(AGE_GIVEN).mean():.1f}% of the items name an age inside 0-8.", "",
            md_table(plain_table(ages, L))]

    out += [heading(L, "new", V)]
    if ctx["previous"] is None:
        out += ["There is no earlier scan saved yet, so nothing can be called new. Run report.py with --save-snapshot to start the comparison.", ""]
    else:
        new_items, new_topics, new_weak, n_gone = ctx["new"]
        by_type = "; ".join(f"{L.say('source_type', name).split(' (')[0]}: {count}" for name, count in new_items["source_type"].value_counts().sort_index().items())
        by_type = f" ({by_type})" if by_type else ""
        out += [f"Compared with the scan of {ctx['previous'].name}: {len(new_items)} new items{by_type}, {len(new_topics)} new topics, "
                f"{len(new_weak)} new weak signals. {n_gone} items of that earlier scan are no longer included.", ""]
        shown_new = new_items.assign(date=new_items["date"].dt.strftime("%Y-%m-%d"))[["date", "source_type", "title", "url"]].head(show)
        out += [block(L, "new_items", V), md_table(plain_table(shown_new, L)),
                block(L, "new_topics", V), md_table(plain_table(new_topics, L)),
                block(L, "new_weak", V), md_table(plain_table(new_weak[["kind", "unit", "items_recent", "source_types_recent", "example_title"]].head(show), L))]

    out += [heading(L, "volume", V), block(L, "monthly", V), md_table(plain_table(ctx["monthly_table"], L))]
    cats = ctx["rising"][ctx["rising"]["kind"] == "category"].sort_values("share_recent", ascending=False)
    out += [heading(L, "categories", V),
            md_table(plain_table(cats.assign(unit=cats["unit"].replace("none", L.say("text", "no_category"))).rename(columns={"unit": "category"})[["category", "items_baseline", "items_recent", "share_baseline", "share_recent", "change", "ratio", "n_source_types_recent"]], L))]

    topics, groups = ctx["topics"], ctx["groups"]
    overview, n_topics = topic_table(ctx, "md")
    n_candidates = int((overview["label"] == "candidate new theme").sum())
    out += [heading(L, "topics", V), f"{len(topics)} topics were found (including the leftovers), joined into {len(groups)} broad groups. "
            f"{ctx['n_out']} items were left out as out of scope. The table shows the {len(overview)} of {n_topics} topics with the most recent items, "
            f"plus every possible new theme ({n_candidates}). The leftovers ({int((items['topic'] == OUTLIER_TOPIC).sum())} items) fit no topic.", "",
            block(L, "topic_overview", V), md_table(plain_table(overview, L)),
            block(L, "groups", V), md_table(plain_table(groups[["group_name", "n_topics", "size", "first_date", "last_date"]], L))]

    weak = ctx["weak"]
    out += [heading(L, "weak_signals", V),
            f"{len(weak)} weak signals were found (limits: those of the last trends.py run, see its options). The first {min(show, len(weak))} are shown, "
            "in the order of weak_signals.csv: topics before words, then the smallest p-value first. " + chance_sentence(ctx["null"], len(weak)), "",
            md_table(plain_table(weak[["kind", "unit", "items_baseline", "items_recent", "ratio", "p_value", "months_recent", "source_types_recent", "first_seen", "example_title"]].head(show), L))]

    risks = ctx["risks"]
    out += [heading(L, "risks", V),
            md_table(plain_table(risks[["risk_id", "risk", "categories", "items", "items_baseline", "items_recent", "share_baseline", "share_recent",
                                        "n_source_types", "impact", "probability", "score", "response"]], L))]
    if ctx["chart_link"]:
        out += [f"![Risk matrix: likelihood across, impact up]({ctx['chart_link']})", ""]
    out += [block(L, "risk_examples", V)] + risk_examples(ctx, "md")

    log, n_not_done = ctx["log"]
    out += [heading(L, "log", V), block(L, "log", V), f"{n_not_done} lines in the whole log (all runs) have a result other than 'done'.", "",
            md_table(plain_table(log, L))]
    out += [heading(L, "files", V), "".join(f"- {path} (written by {script})\n" for path, script in INPUTS.values()), f"- {RUN_LOG_FILE}\n"]
    return "\n".join(out)


def build_dashboard(ctx, plotly_js):
    """Assemble the dashboard page, in plain language: two plotly charts, the tables and the risk matrix."""
    L, V, monthly, months = ctx["labels"], ctx["values"], ctx["monthly"], ctx["months"]
    partial = set(monthly.loc[monthly["partial_month"].astype(str) == "True", "month"])
    shown = sorted(monthly["month"].unique())[-months:]
    label = lambda month: month + "*" if month in partial else month

    bars = go.Figure()
    source = monthly[(monthly["dimension"] == "source_type") & monthly["month"].isin(shown)]
    for name, color in SOURCE_COLORS.items():
        part = source[source["value"] == name]
        plain = L.say("source_type", name).split(" (")[0]
        bars.add_bar(x=[label(m) for m in part["month"]], y=part["items"], name=plain, marker_color=color,
                     marker_line=dict(color="white", width=2), hovertemplate="%{x}<br>" + plain + ": %{y} items<extra></extra>")
    bars.update_layout(barmode="stack", title=L.explain("table", "chart_volume"), yaxis_title=L.say("table", "chart_volume_y"),
                       template="simple_white", height=380, margin=dict(t=50, b=40), xaxis_type="category")

    cats = monthly[(monthly["dimension"] == "category") & (monthly["value"] != "none") & monthly["month"].isin(shown)]
    grid = cats.pivot_table(index="value", columns="month", values="weighted_share")
    counts = cats.pivot_table(index="value", columns="month", values="items")
    heat = go.Figure(go.Heatmap(z=grid.values, x=[label(m) for m in grid.columns], y=list(grid.index), customdata=counts.values,
                                colorscale=HEAT_SCALE, colorbar=dict(title=L.say("table", "chart_heat_bar")),
                                hovertemplate="%{y}<br>%{x}: %{z:.1f}% of the month (%{customdata} items)<extra></extra>"))
    heat.update_layout(title=L.explain("table", "chart_heat"), template="simple_white",
                       height=430, margin=dict(t=50, b=40, l=240), yaxis_autorange="reversed", xaxis_type="category")

    first = bars.to_html(full_html=False, include_plotlyjs=plotly_js, div_id="chart-volume")
    second = heat.to_html(full_html=False, include_plotlyjs=False, div_id="chart-categories")
    weak = plain_table(ctx["weak"][["kind", "unit", "items_baseline", "items_recent", "ratio", "p_value", "months_recent", "source_types_recent", "first_seen", "example_title"]].head(ctx["show"]), L)
    risks = plain_table(ctx["risks"][["risk_id", "risk", "items", "items_recent", "share_recent", "n_source_types", "impact", "probability", "score", "response"]], L)
    picture = (f'<img src="{html.escape(ctx["chart_link"])}" alt="Risk matrix: likelihood across, impact up" style="max-width:100%">'
               if ctx["chart_link"] else "")
    overview, _ = topic_table(ctx, "html")
    topics_html = html_table(plain_table(overview, L), raw={L.say("column", "examples")})
    risk_html = "".join(risk_examples(ctx, "html"))
    glossary = "".join(f"<dt>{html.escape(key)}</dt><dd>{html.escape(L.explain('glossary', key, **V))}</dd>" for key in L.table["glossary"])
    note = lambda key: f"<p class='note'>{html.escape(L.explain('section', key, **V))}</p>"
    title = f"GenAI and children: scan dashboard, {ctx['date']}"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
body {{ font: 14px/1.5 system-ui, sans-serif; color: #191919; max-width: 1100px; margin: 24px auto; padding: 0 16px; }}
h1 {{ font-size: 22px; }} h2 {{ font-size: 17px; margin-top: 32px; }}
table {{ border-collapse: collapse; font-size: 12px; }} th, td {{ border-bottom: 1px solid #ddd; padding: 4px 8px; text-align: left; vertical-align: top; }}
th {{ color: #666; font-weight: 600; }} .note {{ color: #555; }} dt {{ font-weight: 600; margin-top: 8px; }} dd {{ margin: 0 0 0 16px; }}
</style></head><body>
<h1>{html.escape(title)}</h1>
{note("about")}
<p class="note">Newest item {ctx['latest']:%Y-%m-%d}; {len(ctx['items'])} items analysed; {ctx['n_out']} left out as out of scope. {html.escape(SOURCE_BIAS)}</p>
<details><summary>{html.escape(L.say('section', 'glossary'))}</summary><dl>{glossary}</dl></details>
<h2>{html.escape(unnumbered(L.say('section', 'volume')))}</h2>{first}
<details><summary>{html.escape(L.say('table', 'chart_table_view'))}</summary>{html_table(plain_table(ctx['monthly_table'], L))}</details>
<h2>{html.escape(unnumbered(L.say('section', 'categories')))}</h2>{note("categories")}{second}
<h2>{html.escape(unnumbered(L.say('section', 'topics')))}</h2>{note("topics")}<p class="note">{html.escape(L.explain('table', 'topic_overview', **V))}</p>{topics_html}
<h2>{html.escape(unnumbered(L.say('section', 'weak_signals')))} ({len(ctx['weak'])} found, first {len(weak)} shown)</h2>
<p class="note">{html.escape(L.explain('table', 'weak'))} {html.escape(chance_sentence(ctx['null'], len(ctx['weak'])))}</p>{html_table(weak)}
<h2>{html.escape(unnumbered(L.say('section', 'risks')))}</h2>{note("risks")}{html_table(risks)}{picture}
<p class="note"><b>{html.escape(L.say('table', 'risk_examples'))}</b>. {html.escape(L.explain('table', 'risk_examples', **V))}</p>{risk_html}
</body></html>
"""


def main():
    """Read the options and inputs, build the report and the dashboard, optionally save the snapshot, print a summary."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out-dir", default=str(OUT_DIR), help=f"folder of the report and the dashboard (default: {OUT_DIR})")
    parser.add_argument("--snapshots", default=str(SNAPSHOT_DIR), help=f"folder of the snapshots (default: {SNAPSHOT_DIR})")
    parser.add_argument("--chart", default=str(CHART_FILE), help=f"matrix picture from risks.py, linked if it exists (default: {CHART_FILE})")
    parser.add_argument("--labels", default=str(LABELS_FILE), help=f"plain-language names of headings, columns and values (default: {LABELS_FILE})")
    parser.add_argument("--run-log", default=str(RUN_LOG_FILE), help=f"collection log (default: {RUN_LOG_FILE})")
    parser.add_argument("--date", default="", help="date of the report, YYYY-MM-DD (default: date of the newest item)")
    parser.add_argument("--save-snapshot", action="store_true", help="also write data/snapshots/<date>/ for the next comparison")
    parser.add_argument("--recent-months", type=int, default=3, help="recent window, as in trends.py - a judgement call (default: 3)")
    parser.add_argument("--baseline-months", type=int, default=12, help="baseline window, as in trends.py - a judgement call (default: 12)")
    parser.add_argument("--new-topic-share", type=float, default=0.5, help="a topic is new when more than this share of its items is new - a judgement call (default: 0.5)")
    parser.add_argument("--months", type=int, default=12, help="months shown in the monthly table and charts (default: 12)")
    parser.add_argument("--show", type=int, default=15, help="rows of the long tables (default: 15)")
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
    out_dir = Path(args.out_dir)
    ctx["chart_link"] = os.path.relpath(args.chart, out_dir) if Path(args.chart).exists() else ""

    out_dir.mkdir(parents=True, exist_ok=True)
    report_path, dashboard_path = out_dir / f"{date}.md", out_dir / "dashboard.html"
    report_path.write_text(build_markdown(ctx), encoding="utf-8")
    dashboard_path.write_text(build_dashboard(ctx, True if args.plotly_js == "inline" else "cdn"), encoding="utf-8")
    if args.save_snapshot:
        if (Path(args.snapshots) / date).exists():
            print(f"Snapshot {date} already exists: replaced")
        save_snapshot(Path(args.snapshots) / date, items, tables["topics"], tables["weak"], tables["risks"])

    print(f"Items in scope: {len(items)} ({n_out} out of scope left out); newest item {latest:%Y-%m-%d}; report date {date}")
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
    if args.save_snapshot:
        print(f"  {Path(args.snapshots) / date}/ (snapshot)")


if __name__ == "__main__":
    main()
