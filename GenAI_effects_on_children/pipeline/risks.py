"""Measure the evidence behind each risk of the risk register and draw the Impact x Probability matrix.

Inputs: data/clean/items_tagged.csv (categorize.py), data/item_topics.csv
(cluster.py) and config/risk_register.csv (written by hand). The items are
loaded the same way as in trends.py: items out of scope by decision are left
out and counted (--keep-out-of-scope keeps them), --exclude-url leaves out
items whose url contains a text (default: none).

The register (one row per risk) holds:
- categories: categories of config/categories.csv, separated by ";".
  An item counts as evidence for the risk when it is tagged with ALL of them
  (--match all, the default) or with at least ONE of them (--match any).
  Which of the two is a judgement call: "all" gives smaller counts.
- extra_terms (optional): separated by ";". When filled, the item must also
  have at least one of them in its title or text (whole words, any case, a
  final * means any ending, as in the other word lists).
- impact: H, M or L (or a number 1-5), set by me. --impact-scale turns the
  letters into numbers (default H=5,M=3,L=1; a judgement call).
- probability: a whole number 1-5, set by me.
- response: accept, avoid, mitigate or transfer, set by me.
The script never sets impact, probability or response. The score is only
impact x probability. A risk missing its impact or probability is listed as
unscored and left out of the matrix. A category name that is not in
config/categories.csv, or a value out of range, stops the run.

Outputs:
1. risk_evidence.csv, one row per risk: items and weighted items (sum of the
   source weights) over ALL dates, so items is larger than items_baseline +
   items_recent when older items exist; items and weighted share (% of the window's weighted
   total, as in trends.py) in the baseline and recent windows, change and
   ratio; the number of source types overall and in the recent window;
   share_age_given (% of its items with an age band 0-2, 3-5 or 6-8; the
   others only say "children", "school (age not given)", "Gen Alpha" or
   "several"); first_seen; example_title (the newest item); then impact,
   impact_value, probability, score and response copied from the register.
   Windows are measured back from the newest item, as in trends.py.
2. risk_items.csv: every item counted for every risk (the trace of the
   counts; an item can serve several risks).
3. risk_matrix.png: a 5x5 grid, probability across, impact value up; each
   cell is shaded by its score and holds the ids of the risks placed there.

Bias to keep in mind (measured, not corrected): the counts show how much
adults write about each topic, not how likely or serious the risk is. News
and policy items are headlines only, so they match fewer terms than
abstracts do.

Every threshold (--match, --impact-scale, --recent-months, --baseline-months)
is a judgement call.

Examples:
    python pipeline/risks.py
    python pipeline/risks.py --match any
    python pipeline/risks.py --impact-scale H=5,M=4,L=2
    python pipeline/risks.py --exclude-url zenodo --recent-months 6 --baseline-months 12
    python pipeline/risks.py --out /tmp/risk_evidence.csv --items-out /tmp/risk_items.csv --chart /tmp/risk_matrix.png
"""

import argparse
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw to a file, no window
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from common import find_terms, terms_pattern
from trends import assign_windows, exclude_urls, load_items

# Input files: the register is mine; the items come from categorize.py and cluster.py.
REGISTER_FILE = Path("config/risk_register.csv")
CATEGORIES_FILE = Path("config/categories.csv")
ITEMS_FILE = Path("data/clean/items_tagged.csv")
TOPICS_FILE = Path("data/item_topics.csv")
# Output files.
EVIDENCE_FILE = Path("data/risk_evidence.csv")
ITEMS_OUT_FILE = Path("data/risk_items.csv")
CHART_FILE = Path("reports/risk_matrix.png")
# Letters of the impact column and the number each one stands for (a judgement call, an option).
IMPACT_SCALE = "H=5,M=3,L=1"
# The responses a risk can have (Class 1 & 2); an empty response is allowed.
RESPONSES = {"accept", "avoid", "mitigate", "transfer"}
# The scales of the matrix.
SCALE_MIN, SCALE_MAX = 1, 5
# Age bands that give an age inside 0-8 (see categorize.py).
AGE_GIVEN = ["0-2", "3-5", "6-8"]
# Lists in the register are separated like the categories of items_tagged.csv.
SEPARATOR = ";"
# Chart colours: one hue (blue), light to dark, for the score; neutral inks for text and grid.
CELL_COLORS = ["#eef3fb", "#9db9e3", "#1d4f9c"]
INK, INK_SOFT, GRID = "#1f2937", "#6b7280", "#ffffff"


def split_list(value):
    """Split a register cell such as 'a; b' into a list of trimmed, non-empty texts."""
    return [part.strip() for part in str(value).split(SEPARATOR) if part.strip()]


def parse_scale(text):
    """Turn 'H=5,M=3,L=1' into {'H': 5, 'M': 3, 'L': 1}."""
    scale = {}
    for part in text.split(","):
        letter, _, number = part.partition("=")
        if not letter.strip() or not number.strip().isdigit():
            raise SystemExit(f"--impact-scale: cannot read '{part}' (expected LETTER=NUMBER, e.g. H=5,M=3,L=1)")
        scale[letter.strip().upper()] = int(number)
    return scale


def read_register(path, known_categories, scale):
    """Read the register, check it, and add impact_value and score (empty when not scored)."""
    register = pd.read_csv(path, dtype=str, keep_default_na=False)
    needed = {"risk_id", "risk", "pestle", "categories", "extra_terms", "impact", "probability", "response"}
    if needed - set(register.columns):
        raise SystemExit(f"{path}: missing columns {sorted(needed - set(register.columns))}")
    if register["risk_id"].duplicated().any():
        raise SystemExit(f"{path}: risk_id must be unique")
    impact_values, probabilities = [], []
    for _, row in register.iterrows():
        wanted = split_list(row["categories"])
        unknown = [name for name in wanted if name not in known_categories]
        if not wanted or unknown:
            raise SystemExit(f"{path}: {row['risk_id']} has no category or an unknown one: {unknown or '(empty)'}")
        impact = row["impact"].strip().upper()
        value = scale.get(impact, int(impact) if impact.isdigit() else None) if impact else None
        if impact and (value is None or not SCALE_MIN <= value <= SCALE_MAX):
            raise SystemExit(f"{path}: {row['risk_id']} impact '{row['impact']}' is not a letter of --impact-scale or a number {SCALE_MIN}-{SCALE_MAX}")
        probability = row["probability"].strip()
        if probability and not (probability.isdigit() and SCALE_MIN <= int(probability) <= SCALE_MAX):
            raise SystemExit(f"{path}: {row['risk_id']} probability '{probability}' is not a whole number {SCALE_MIN}-{SCALE_MAX}")
        if row["response"].strip() and row["response"].strip() not in RESPONSES:
            raise SystemExit(f"{path}: {row['risk_id']} response '{row['response']}' is not one of {sorted(RESPONSES)}")
        impact_values.append(value)
        probabilities.append(int(probability) if probability else None)
    register["impact_value"] = pd.array(impact_values, dtype="Int64")
    register["probability_value"] = pd.array(probabilities, dtype="Int64")
    register["score"] = register["impact_value"] * register["probability_value"]
    return register


def matching_items(items, risk, match):
    """Return the items counted as evidence for one risk (categories, then extra terms if any)."""
    wanted = set(split_list(risk["categories"]))
    have = items["categories"].apply(lambda value: set(split_list(value)))
    hit = have.apply(lambda found: wanted <= found if match == "all" else bool(wanted & found))
    terms = split_list(risk["extra_terms"])
    if terms:
        pattern = terms_pattern(terms)
        text = items["title"] + " . " + items["text"]
        hit &= text.apply(lambda value: bool(find_terms(pattern, value)))
    return items[hit]


def evidence_row(risk, found, window_totals):
    """Measure the evidence for one risk: counts, shares in both windows, source types, age bands."""
    row = {"risk_id": risk["risk_id"], "risk": risk["risk"], "pestle": risk["pestle"],
           "categories": risk["categories"], "extra_terms": risk["extra_terms"]}
    row["items"] = len(found)
    row["weighted"] = round(found["weight"].sum(), 2)
    for window in ["baseline", "recent"]:
        inside = found[found["window"] == window]
        row[f"items_{window}"] = len(inside)
        row[f"share_{window}"] = 100 * inside["weight"].sum() / window_totals[window]
    row["change"] = row["share_recent"] - row["share_baseline"]
    row["ratio"] = row["share_recent"] / row["share_baseline"] if row["share_baseline"] > 0 else None
    row["n_source_types"] = found["source_type"].nunique()
    row["source_types"] = "; ".join(sorted(found["source_type"].unique()))
    row["n_source_types_recent"] = found.loc[found["window"] == "recent", "source_type"].nunique()
    row["share_age_given"] = 100 * found["age_band"].isin(AGE_GIVEN).mean() if len(found) else None
    row["first_seen"] = found["date"].min().strftime("%Y-%m-%d") if len(found) else ""
    newest = found.sort_values(["date", "id"], kind="stable")
    row["example_title"] = newest["title"].iloc[-1] if len(found) else ""
    for column in ["impact", "impact_value", "probability", "score", "response"]:
        source = "probability_value" if column == "probability" else column
        row[column] = risk[source]
    return row


def draw_matrix(scored, path, title_note):
    """Draw the 5x5 matrix: cells shaded by score, risk ids inside, a list of the risks beside it."""
    colors = LinearSegmentedColormap.from_list("score", CELL_COLORS)
    top = SCALE_MAX * SCALE_MAX
    fig, (ax, side) = plt.subplots(1, 2, figsize=(12, 6), gridspec_kw={"width_ratios": [1, 1.1]})
    for probability in range(SCALE_MIN, SCALE_MAX + 1):
        for impact in range(SCALE_MIN, SCALE_MAX + 1):
            score = probability * impact
            ax.add_patch(plt.Rectangle((probability - 0.5, impact - 0.5), 1, 1, facecolor=colors(score / top),
                                       edgecolor=GRID, linewidth=2))
            ax.text(probability + 0.42, impact - 0.42, str(score), ha="right", va="bottom", fontsize=7,
                    color=INK_SOFT if score / top < 0.5 else "#dbe6f7")
    for (probability, impact), group in scored.groupby(["probability", "impact_value"]):
        ids = "\n".join(group["risk_id"])
        dark = probability * impact / top >= 0.5
        ax.text(probability, impact, ids, ha="center", va="center", fontsize=11, fontweight="bold",
                color="white" if dark else INK)
    ax.set_xlim(SCALE_MIN - 0.5, SCALE_MAX + 0.5)
    ax.set_ylim(SCALE_MIN - 0.5, SCALE_MAX + 0.5)
    ax.set_xticks(range(SCALE_MIN, SCALE_MAX + 1))
    ax.set_yticks(range(SCALE_MIN, SCALE_MAX + 1))
    ax.set_xlabel("How likely (1 = low, 5 = high; rated by the analyst)", color=INK)
    ax.set_ylabel("How serious (impact; High = 5, Medium = 3, Low = 1 by default)", color=INK)
    ax.set_title("Risk matrix: how likely x how serious", loc="left", fontsize=11, color=INK)
    ax.tick_params(colors=INK_SOFT, length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    side.axis("off")
    lines = []
    for _, risk in scored.sort_values(["score", "risk_id"], ascending=[False, True]).iterrows():
        lines.append(f"{risk['risk_id']}  score {risk['score']} of {top}  |  response: {risk['response']}  |  {risk['items']} items found")
        lines.extend("      " + part for part in textwrap.wrap(risk["risk"], 62))
    side.text(0, 1, "Risks, highest score first (score = likelihood x impact)\n\n" + "\n".join(lines), va="top", ha="left", fontsize=9, color=INK, family="monospace",
              linespacing=1.5)
    fig.text(0.01, 0.01, "\n".join(textwrap.wrap(title_note, 170)), fontsize=8, color=INK_SOFT)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)


def main():
    """Read the options, measure each risk's evidence, write the two tables and the chart, print a summary."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--in", dest="items", default=str(ITEMS_FILE), help=f"tagged items (default: {ITEMS_FILE})")
    parser.add_argument("--topics", default=str(TOPICS_FILE), help=f"topic of each item (default: {TOPICS_FILE})")
    parser.add_argument("--register", default=str(REGISTER_FILE), help=f"risk register (default: {REGISTER_FILE})")
    parser.add_argument("--categories", default=str(CATEGORIES_FILE), help=f"category list the register is checked against (default: {CATEGORIES_FILE})")
    parser.add_argument("--out", default=str(EVIDENCE_FILE), help=f"evidence per risk (default: {EVIDENCE_FILE})")
    parser.add_argument("--items-out", default=str(ITEMS_OUT_FILE), help=f"items counted per risk (default: {ITEMS_OUT_FILE})")
    parser.add_argument("--chart", default=str(CHART_FILE), help=f"matrix picture (default: {CHART_FILE})")
    parser.add_argument("--match", choices=["all", "any"], default="all", help="an item counts for a risk when tagged with all / any of its categories - a judgement call (default: all)")
    parser.add_argument("--impact-scale", default=IMPACT_SCALE, help=f"number of each impact letter - a judgement call (default: {IMPACT_SCALE})")
    parser.add_argument("--exclude-url", default="", help="leave out items whose url contains one of these texts, comma-separated (default: none)")
    parser.add_argument("--keep-out-of-scope", action="store_true", help="keep the items that have a value in the `scope` column of the topics file")
    parser.add_argument("--recent-months", type=int, default=3, help="length of the recent window - a judgement call (default: 3)")
    parser.add_argument("--baseline-months", type=int, default=12, help="length of the baseline window - a judgement call (default: 12)")
    args = parser.parse_args()

    for needed in [args.register, args.categories, args.items, args.topics]:
        if not Path(needed).exists():
            raise SystemExit(f"File not found: {needed}")
    if args.out == args.items_out:
        raise SystemExit("--out and --items-out must be different files")
    known = set(pd.read_csv(args.categories)["category"].dropna())
    register = read_register(args.register, known, parse_scale(args.impact_scale))
    items, n_out = load_items(args.items, args.topics, args.keep_out_of_scope)
    items, excluded = exclude_urls(items, [part.strip() for part in args.exclude_url.split(",") if part.strip()])
    print(f"Loaded {len(items) + len(excluded) + n_out} items; {n_out} out of scope and {len(excluded)} by --exclude-url left out; {len(items)} used")
    latest, recent_start, baseline_start = assign_windows(items, args.recent_months, args.baseline_months)
    window_totals = items.groupby("window")["weight"].sum()
    print(f"Newest item: {latest:%Y-%m-%d}; baseline after {baseline_start:%Y-%m-%d}, recent after {recent_start:%Y-%m-%d}")
    if not {"baseline", "recent"} <= set(window_totals.index):
        raise SystemExit("One window has no item: change --recent-months or --baseline-months.")

    rows, traces = [], []
    for _, risk in register.iterrows():
        found = matching_items(items, risk, args.match)
        rows.append(evidence_row(risk, found, window_totals))
        traces.append(found.assign(risk_id=risk["risk_id"], date=found["date"].dt.strftime("%Y-%m-%d"))
                      [["risk_id", "id", "date", "source_type", "age_band", "window", "title", "url"]])
    evidence = pd.DataFrame(rows)
    trace = pd.concat(traces, ignore_index=True)
    for column in ["share_baseline", "share_recent", "change", "ratio", "share_age_given"]:
        evidence[column] = evidence[column].astype(float).round(2)

    for path, table in {args.out: evidence, args.items_out: trace}.items():
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        table.to_csv(path, index=False)

    scored = evidence[evidence["score"].notna()].copy()
    scored["impact_value"] = scored["impact_value"].astype(int)
    scored["probability"] = scored["probability"].astype(int)
    scored["score"] = scored["score"].astype(int)
    if len(scored):
        draw_matrix(scored, args.chart, f"Small number in a cell = likelihood x impact. Positions are the analyst's ratings. 'Items found' counts collected items "
                    f"tagged with {'all' if args.match == 'all' else 'any'} of the risk's categories (newest item {latest:%Y-%m-%d}); "
                    f"it shows how much adults write, not how likely a risk is.")

    pd.set_option("display.width", 220)
    shown = ["risk_id", "items", "items_baseline", "items_recent", "share_baseline", "share_recent", "ratio",
             "n_source_types", "share_age_given", "impact", "probability", "score", "response"]
    print(f"\nEvidence per risk (--match {args.match}; shares = weighted % of each window):")
    print(evidence[shown].to_string(index=False))
    unscored = evidence.loc[evidence["score"].isna(), "risk_id"].tolist()
    print(f"\nUnscored (impact or probability empty), left out of the matrix: {', '.join(unscored) or 'none'}")
    print("\nWrote:")
    print(f"  {len(evidence)} rows -> {args.out}")
    print(f"  {len(trace)} rows -> {args.items_out}")
    if len(scored):
        print(f"  matrix of {len(scored)} risks -> {args.chart}")


if __name__ == "__main__":
    main()
