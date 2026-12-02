"""The five charts of the report and the dashboard, built once with plotly.

A helper of report.py, not a step: it has no command line. Each function takes
a table already prepared by report.py and returns a plotly figure; report.py
shows the figure in the dashboard and saves it as a PNG for the Markdown report.
The functions only draw: every number comes from the table they are given, and
every word a reader sees (titles, legend names, axis titles) comes from
config/report_labels.csv through the `say` function report.py passes in
(say(key) = the label of kind "chart_text" and that key, placeholders filled).

Charts:
  effects_chart     share of items framed as harm / both / benefit, per area of a child's life
  framing_chart     share framed as harm and as benefit, per quarter
  attention_chart   share of items per category, baseline window against recent window
  risk_chart        impact x likelihood (the analyst's rating), bubble = items in the recent window
  volume_chart      items found per month, stacked by source type; the unfinished month paler
The weak signals are a table, not a chart (report.py writes it).

Look: the "Civic Sage" design system (civic_sage_design_system.md in this
folder): PT Sans for text, Crimson Pro for titles, dark green-grey ink, faint
grid. Harm uses the system's "risk" terracotta and benefit its "positive"
green, "both" the neutral outline grey. Attention up uses the "trending"
ochre and down the "tertiary" blue, never green or terracotta, so a change of
attention is never read as harm or benefit. Source types use four separate
hues. Every set was checked with the dataviz skill's validate_palette.js on a
white card: all checks pass; harm / benefit has a colour-blind separation of
7.4 (the 6-8 band, allowed because bars carry % labels, gaps and a legend).
DARK maps each colour to its dark-mode step; the dashboard swaps them in the
browser when dark mode is on.
"""

import plotly.graph_objects as go

# Diverging pair: harm (risk terracotta), benefit (positive green), and the neutral "both" (outline-variant grey) between them.
HARM, BENEFIT, BOTH = "#A7382B", "#006C49", "#BFC9C4"
# Change of attention: up (trending ochre), down (tertiary blue), about the same (grey); not harm / benefit colours on purpose.
UP, DOWN, FLAT = "#8D4F00", "#405E9E", "#BFC9C4"
# Source types in the volume chart: four separate hues (teal, blue, sand, plum) that pass the palette checks.
# Fixed order, the colour follows the source; a legend names each one.
SOURCE_TONES = {"peer_reviewed": "#00806A", "preprint": "#405E9E", "policy": "#B8822E", "news": "#9C5B8F"}
# Opacity of the newest month when it is not over, so its lower count is not read as a fall.
PARTIAL_OPACITY = 0.4
# Text, secondary text and grid lines (on-surface, on-surface-variant, surface-container-high).
INK, MUTED, GRID = "#181D18", "#404945", "#E5E9E2"
FONT = dict(family="PT Sans, system-ui, -apple-system, Segoe UI, sans-serif", size=12, color=INK)
# Chart titles (only drawn in the report pictures; the dashboard shows titles in HTML).
TITLE_FONT = "Crimson Pro, Georgia, serif"
# Dark mode of the dashboard: each colour above and its dark-mode replacement (the report pictures stay light).
# The marks are lighter steps of the same hues, checked with validate_palette.js on the dark card (#1C211C):
# all checks pass; harm / benefit sits in the allowed 6-8 colour-blind band (6.4), like light mode, and the
# dark text written inside those bars has a contrast of at least 5.4:1. "white" is the gap between bars and
# the text inside harm / benefit bars; "#ffffff" is the card behind the chart. DOWN is also the preprint colour,
# so it has one dark step for both.
DARK_TEXT, DARK_CARD = "#101510", "#1C211C"
DARK = {HARM: "#DA6D5D", BENEFIT: "#019F68", BOTH: "#5A635F", UP: "#D28425", DOWN: "#7496E3",
        "#00806A": "#26B094", "#B8822E": "#BF8F34", "#9C5B8F": "#C27CBB",
        INK: "#DFE4DC", MUTED: "#BFC9C4", GRID: "#313631", "white": DARK_TEXT, "#ffffff": DARK_CARD}
# A % is written inside a bar segment only when the segment is at least this wide (in %), so a number never overflows a thin segment.
INSIDE_LABEL_MIN = 7
# Bubble diameter in pixels = BUBBLE_BASE + BUBBLE_SCALE x square root of the items (area grows with the count, a small risk stays visible).
BUBBLE_BASE, BUBBLE_SCALE = 10, 3
# Room left right of the longest bar, as a multiple of it, for the % written after the bar.
BAR_HEADROOM = 1.45
# Risks that share a cell are spread sideways by this much (in likelihood units), so their bubbles do not cover each other.
CELL_SPREAD = 0.6


def base_layout(fig, title, height=None, legend=True):
    """Apply the shared look: white template, small margins, title top left, legend in one row above the plot."""
    fig.update_layout(template="simple_white", font=FONT, title=dict(text=title, x=0, xanchor="left", font=dict(size=18, family=TITLE_FONT)),
                      paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
                      margin=dict(t=56, b=36, l=10, r=16), showlegend=legend, height=height, bargap=0.35,
                      legend=dict(orientation="h", x=0, y=1.0, yanchor="bottom", font=dict(size=11)),
                      hoverlabel=dict(bgcolor="white", bordercolor=GRID, font=dict(color=INK, family=FONT["family"])))
    fig.update_xaxes(linecolor=GRID, tickcolor=GRID, tickfont=dict(color=MUTED))
    fig.update_yaxes(linecolor=GRID, tickcolor=GRID)
    return fig


def effects_chart(table, title, say):
    """100% bars per area: share of the items that state a direction framed as harm, both, benefit; n at the right."""
    rows = table.iloc[::-1]
    fig = go.Figure()
    for column, name, color in [("harm_%", say("harm"), HARM), ("both_%", say("both"), BOTH), ("benefit_%", say("benefit"), BENEFIT)]:
        count = column.replace("_%", "")
        fig.add_bar(y=rows["area"], x=rows[column], orientation="h", name=name, marker_color=color,
                    marker_line=dict(color="white", width=2), customdata=rows[[count, "with_direction"]],
                    text=[f"{v:.0f}%" if v >= INSIDE_LABEL_MIN else "" for v in rows[column]], textposition="inside", insidetextanchor="middle",
                    textfont=dict(color=INK if color == BOTH else "white", size=11),
                    hovertemplate="%{y}<br>" + name + ": %{x:.1f}% (%{customdata[0]} / %{customdata[1]})<extra></extra>")
    for area, n, none in zip(rows["area"], rows["with_direction"], rows["none"]):
        fig.add_annotation(x=1.01, xref="paper", y=area, text=f"n={n} <span style='color:{MUTED}'>(+{none} {say('none')})</span>",
                           showarrow=False, xanchor="left", font=dict(size=11, color=INK))
    base_layout(fig, title)
    fig.update_layout(barmode="stack", margin=dict(r=130, l=10, t=56, b=36), legend_traceorder="normal")
    fig.update_xaxes(range=[0, 100], ticksuffix="%", showgrid=False, title=None)
    fig.update_yaxes(title=None, ticks="", showline=False)
    return fig


def framing_chart(table, title, say):
    """Two lines per quarter: % of directional items framed as harm and as benefit; the unfinished quarter dotted."""
    fig = go.Figure()
    unfinished = len(table) > 0 and bool(table["partial"].iloc[-1])
    done, last = table[~table["partial"]], table.iloc[-2:] if unfinished else table.iloc[0:0]
    for column, name, color in [("harm_%", say("harm_line"), HARM), ("benefit_%", say("benefit_line"), BENEFIT)]:
        fig.add_scatter(x=done["quarter"], y=done[column], name=name, mode="lines+markers", line=dict(color=color, width=2),
                        marker=dict(size=8, line=dict(color="white", width=2)), customdata=done[["with_direction"]],
                        hovertemplate="%{x}<br>" + name + ": %{y:.0f}% (n=%{customdata[0]})<extra></extra>")
        if len(last):
            fig.add_scatter(x=last["quarter"], y=last[column], mode="lines+markers", showlegend=False, line=dict(color=color, width=2, dash="dot"),
                            marker=dict(size=8, line=dict(color="white", width=2)), customdata=last[["with_direction"]],
                            hovertemplate="%{x} (" + say("not_over") + ")<br>" + name + ": %{y:.0f}% (n=%{customdata[0]})<extra></extra>")
    base_layout(fig, title)
    fig.update_yaxes(range=[0, 100], ticksuffix="%", gridcolor=GRID, showgrid=True, title=None)
    years = [q for q in table["quarter"] if q.endswith("Q1")]
    fig.update_xaxes(type="category", title=None, tickangle=0, tickvals=years, ticktext=[q[:4] for q in years])
    fig.update_layout(hovermode="x unified")
    return fig


def change_color(change, flat):
    """Ochre when the share rose by more than `flat` points, blue when it fell by more, grey otherwise."""
    return UP if change > flat else DOWN if change < -flat else FLAT


def two_windows(fig, rows, y, columns, say, colors):
    """Draw a line and two markers per row: hollow = baseline window, filled = recent window (legend names from the labels)."""
    for (_, row), color in zip(rows.iterrows(), colors):
        fig.add_scatter(x=[row[columns[0]], row[columns[1]]], y=[row[y]] * 2, mode="lines", line=dict(color=color, width=2),
                        showlegend=False, hoverinfo="skip")
    for column, name, symbol in [(columns[0], say("baseline_legend"), "circle-open"), (columns[1], say("recent_legend"), "circle")]:
        yield column, name, dict(symbol=symbol, size=10, color=colors, line=dict(width=2, color=colors))


def attention_chart(table, title, flat, say):
    """Dot and line per category: baseline share (hollow) to recent share (filled); context categories listed below the areas."""
    rows = table.iloc[::-1]
    colors = [change_color(c, flat) for c in rows["change"]]
    fig = go.Figure()
    for column, name, marker in list(two_windows(fig, rows, "label", ["share_baseline", "share_recent"], say, colors)):
        fig.add_scatter(x=rows[column], y=rows["label"], mode="markers", name=name, marker=marker, customdata=rows[["change"]],
                        hovertemplate="%{y}<br>" + name + ": %{x:.1f}% (%{customdata[0]:+.1f})<extra></extra>")
    fig.add_scatter(x=rows[["share_baseline", "share_recent"]].max(axis=1), y=rows["label"], mode="text", showlegend=False, hoverinfo="skip",
                    text=[f"  {c:+.1f}" for c in rows["change"]], textposition="middle right", textfont=dict(size=11, color=MUTED))
    base_layout(fig, title)
    fig.update_xaxes(ticksuffix="%", rangemode="tozero", gridcolor=GRID, showgrid=True, title=None,
                     range=[0, max(rows["share_baseline"].max(), rows["share_recent"].max()) * 1.12])
    fig.update_yaxes(title=None, ticks="", showline=False, tickmode="array", tickvals=list(rows["label"]))
    return fig


def risk_chart(table, title, flat, say, impact_names):
    """Impact (y) x likelihood (x) bubbles, each labelled with its short name and item counts; risks sharing a cell are spread sideways, labels below then above."""
    fig = go.Figure()
    xs, positions = [], []
    for _, row in table.iterrows():
        same = table[(table["probability"] == row["probability"]) & (table["impact_value"] == row["impact_value"])]
        rank, size = list(same["risk_id"]).index(row["risk_id"]), len(same)
        xs.append(row["probability"] + (rank - (size - 1) / 2) * CELL_SPREAD)
        positions.append("top center" if size == 1 or rank % 2 == 1 else "bottom center")
    fig.add_scatter(x=xs, y=table["impact_value"], mode="markers+text", showlegend=False,
                    text=[f"<b>{r}</b> {s}<br>{say('risk_counts', recent=n, all=t)}" for r, s, n, t in zip(table["risk_id"], table["short_name"], table["items_recent"], table["items"])],
                    textposition=positions, textfont=dict(size=10.5, color=INK),
                    marker=dict(size=[BUBBLE_BASE + n ** 0.5 * BUBBLE_SCALE for n in table["items_recent"]], color=[change_color(c, flat) for c in table["change"]],
                                opacity=0.8, line=dict(color="white", width=2)),
                    customdata=table[["risk", "score", "items_recent", "items", "change"]],
                    hovertemplate="%{customdata[0]}<br>score %{customdata[1]}; %{customdata[2]} / %{customdata[3]}; %{customdata[4]:+.1f}<extra></extra>")
    for color, key in [(UP, "up"), (DOWN, "down"), (FLAT, "flat")]:
        fig.add_scatter(x=[None], y=[None], mode="markers", name=say(key), marker=dict(size=10, color=color))
    base_layout(fig, title)
    values = sorted(impact_names)
    fig.update_xaxes(range=[0.3, 6.1], tickvals=[1, 2, 3, 4, 5], title=say("likelihood_axis"), gridcolor=GRID, showgrid=True)
    fig.update_yaxes(range=[0, max(values) + 1.2], tickvals=values, ticktext=[impact_names[v] for v in values], title=say("impact_axis"), gridcolor=GRID, showgrid=True)
    return fig


def volume_chart(table, title, say, names):
    """Stacked bars per month: items of each source type (names = plain source names); the unfinished month drawn paler."""
    opacity = [PARTIAL_OPACITY if partial else 1 for partial in table["partial"]]
    fig = go.Figure()
    for source, color in SOURCE_TONES.items():
        if source not in table.columns:
            continue
        fig.add_bar(x=table["month"], y=table[source], name=names.get(source, source), marker=dict(color=color, opacity=opacity, line=dict(color="white", width=1)),
                    customdata=table[["total"]], hovertemplate="%{x}<br>" + names.get(source, source) + ": %{y} (all sources: %{customdata[0]})<extra></extra>")
    base_layout(fig, title)
    fig.update_layout(barmode="stack", bargap=0.2, legend_traceorder="normal")
    fig.update_yaxes(title=None, gridcolor=GRID, showgrid=True, rangemode="tozero")
    january = [m for m in table["month"] if m.endswith("-01")]
    fig.update_xaxes(type="category", title=None, tickangle=0, tickvals=january, ticktext=[m[:4] for m in january])
    return fig
