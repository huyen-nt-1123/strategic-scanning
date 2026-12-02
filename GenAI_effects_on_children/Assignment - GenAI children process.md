Final project for [[Class 3]] and [[Class 4]]: how generative AI affects children born from 2018 (0 to 8 years old in 2026), scanned from academic, policy and news sources, with a weekly pipeline that reports trends, weak signals and risks.

**Question:** what does GenAI do to the lives of the generation born from 2018?
**Angle:** everything adults publish about it (research, institutions, press). The children themselves produce almost no data, so every count is adults writing about children.

**Scripts** (rules in each docstring; order and outputs in `CLAUDE.md`)
- `collect_news.py`, `collect_academic.py`, `collect_policy.py` collect the items -> `data/raw/`
- `clean.py` keeps the relevant items -> `data/clean/items.csv`, rejected ones with the reason -> `data/clean/rejected.csv`
- `categorize.py` tags age band and categories -> `data/clean/items_tagged.csv`
- `cluster.py` groups the items by meaning (BERTopic) -> `data/topics.csv`, `data/item_topics.csv`
- `trends.py` counts per month, rising terms, weak signals and the chance check -> `data/trends_*.csv`, `data/weak_signals.csv`
- `risks.py` measures the evidence for each risk of `config/risk_register.csv` -> `data/risk_evidence.csv`, `reports/risk_matrix.png`
- `report.py` writes the weekly report and the dashboard -> `reports/`
- `to_notebooks.py` puts every script in `genai_children_all_steps.ipynb`
- Checking tools, run by hand: `check_queries.py`, `check_terms.py`, `inspect_topics.py`, `check_signals.py`, `compare_trends.py`, `what_if_terms.py`

### 1. Collection, cleaning, categories, clustering (22 to 24 Nov)
The decisions of these days, with their numbers, are recorded under "Rules of this project" in `CLAUDE.md`: relevance rule (AI term AND child term), clinical-use title rule, language rule (89 rejected), excluded site Zenodo (169 rejected), excluded phrases for "literacy" (350 of 533 items were "AI literacy" and the like), "AI-model research" marked out of scope (120 items). Reddit was dropped: every request got HTTP 403.

After these steps: **3,977 items kept**, of which 3,859 in scope.

### 2. Risk register (1 Dec)
**First try.** Eight candidate risks drafted from the category names (R1 emotional dependence on AI companions and toys ... R8 parents and teachers without guidance). An item counts as evidence for a risk when it carries **all** the risk's categories (`risks.py --match all`). Impact (H/M/L) and probability (1-5) are my ratings; the script only draws the matrix.

**Result** (3,859 items in scope)

| Risk | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Items found | 126 | 342 | 41 | 803 | 87 | 460 | 918 | 360 |
| Score (impact x probability) | 20 | 5 | 25 | 6 | 9 | 25 | 1 | 9 |

- The share of every risk barely moved between the baseline and the recent window (ratio 0.79 to 1.11).
- **What went wrong:** the newest items behind R2 (privacy) and R3 (harmful content) were mostly not about those risks: a paediatric oncology blueprint, a bedtime-storytelling app, an adolescent mental-health review. The counts meant "items using these words", not "items about this risk".

### 3. Checking the terms behind R2 and R3 (1 Dec)
`check_terms.py` on the six largest terms of their categories (25 items sampled each, fixed seed), then `what_if_terms.py` to count what removing each one would do before editing anything.

| Term | Category items losing it | My reading of the sample |
| --- | --- | --- |
| data collection | 65 of 342 privacy items | research method ("data collection tools"), not children's data |
| privacy | 171 | mostly about privacy |
| safety | 147 of 443 safety items | child safety in news, medical safety in papers |
| protect | 38 | mostly "protect children" |
| sleep | 27 of 196 screen-time items | sleep medicine, not screens |
| smartphone* | 22 | the phone used as a tool |

**Changed:** "data collection", "sleep" and "smartphone*" removed from `config/categories.csv`; "safety" kept for now. **Result:** R2 342 -> 277, R3 41 -> 29, R5 87 -> 56; the other risks unchanged.

### 4. Weak signals (1 Dec)
**First try:** a term is a weak signal when it is in 3 to 10 recent items, its share at least doubled, and it appears in 2 source types. **Result: 76**, almost all single common words ("protecting", "nearly", "comes", "york", "claims").

**What was tried:**
- A test of chance: one-sided Fisher exact test of the recent count against the baseline count (p-value), corrected for the 7,337 terms compared (q-value). All 76 had q >= 0.75; only 2 of 7,337 terms had q < 0.05, and neither was rare.
- A **chance check**: the dates are shuffled among the items 20 times and the same rules applied to each copy.

| Rules | Real data | Shuffled data (average) |
| --- | --- | --- |
| first rule | 76 | 121.7 |
| p <= 0.05 and >= 2 months (new default) | 26 | 38.0 |
| same, two-word phrases only | 5 | 9.8 |
| p <= 0.01 | 3 | 4.8 |

**Result:** under every setting the real data gives no more weak signals than shuffled data. With 565 items in the recent window, a word in 5 to 10 items moves a lot by chance alone. **Changed:** p-value, months and the chance check are now in `trends.py` and in the report, which presents the list as leads to read, not findings.

### 5. The largest topic is clinical (2 Dec)
The largest in-scope topic, "health, care, clinical, patients", held **423 items** (394 peer-reviewed). None has a clinical term in its title (the `clean.py` rule), but 170 have one in the text. Its most distinctive words (`check_signals.py --distinctive`) are medical ("neonatal", "infection", "hospital") and almost absent elsewhere. It made up 16 to 26% of the items of R2, R3, R5, R6, R7 and R8.
- Reading a sample: it mixes clinical use (pain assessment, dentistry, oncology informatics) with parent-facing chatbots (breastfeeding, newborn screening, oral health), which are in scope. Both use the same medical words, so no word list separates them.

**Changed:** the topic was marked out of scope as "Clinical AI" (the fast option, chosen knowing the parent-facing items go with it). **Result:** 541 items out of scope, 3,436 analysed.

| Risk | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Items before | 126 | 277 | 29 | 803 | 56 | 460 | 918 | 360 |
| Items after | 117 | 226 | 24 | 773 | 43 | 357 | 768 | 266 |
| Recent window after | 19 | 35 | 2 | 117 | 8 | 65 | 110 | 37 |

Weak signals after: 29, against 33.2 on average with shuffled dates. R3 (score 25) now rests on 2 recent items.

### 6. Report and dashboard (1 and 2 Dec)
- **First version:** tables written straight from the data files; column names and codes as in the CSVs. Not readable by anyone outside the project.
- **Changed:** every heading, column, coded value and glossary entry is in plain language from `config/report_labels.csv`. Topics are shown with their growth and three newest items each; each risk with its five newest items. The newest items exposed the problems of steps 3 and 5.
- **Check against the question:** the report measures how much adults write about each subject, not what happens to children. The monthly volume chart mostly shows collection coverage. Still to do: separate items that report a finding from opinion pieces.

### 7. Notebook (2 Dec)
`to_notebooks.py` (from the Google assignment) puts the 16 scripts in one notebook, 368 cells. **Offline mode** (`OFFLINE = True`): the web steps are skipped, `cluster.py` reads the saved topics. The scripts imported by other scripts are stored in the setup cell and written if missing.

**What went wrong:** the first execution stopped at `cluster.py`. `clean.py` rejects items dated after `--until`, which defaults to today; run on 2 Dec it kept one item dated 1 Dec that the saved run had rejected, so the items no longer matched the saved topics. **Changed:** offline, `--until` is the newest date of the committed `data/clean/items.csv`. The checking tools write to `data/notebook_checks/`.

**Result:** executed with `jupyter nbconvert --execute` in a folder holding only the notebook, `config/` and `data/`: no error, about 1 minute, and the clean items, topics, trends, weak signals, risks, report and dashboard are byte-identical to the committed files.

**Second test, with only the files git keeps** (`data/raw/`, `run_log.csv` and the saved topics; `data/clean/` is not committed): two more problems. `--until` was read from `data/clean/items.csv`, now from the committed `data/item_topics.csv` (same newest date). `compare_trends.py` reads a second trends run made by hand, not committed: its cell now says which files are missing instead of stopping. After both changes: no error, same files again.

### 8. Effect direction (2 Dec)
**Problem:** the report charts showed how much is written about each subject, never which way GenAI acts on children, so none of them answered "what are the effects?".

**Tried:** a word rule in `categorize.py`. Each item gets `effect_direction` (benefit, harm, both, none) from the benefit and harm words of `config/effect_terms.csv`, with the matched words kept in `benefit_terms` and `harm_terms`. The first list had 11 benefit and 13 harm words.

**Checked:** `check_terms.py --kind effect` (new option) for every word: neighbour words, and a fixed-seed sample read in context.

| Word | Items | In the intended sense (sample) | Decision |
| --- | --- | --- | --- |
| support* | 1,325 | 4 of 12 ("to support", "supported by", "AI-supported") | dropped |
| effective* | 867 | 4 of 12 ("the effectiveness of" is a research question) | dropped |
| gain* | 160 | 4 of 10 ("n-gain" score, "gained attention") | dropped |
| expos* | 116 | 5 of 12 (sun exposure, ticks, medical) | dropped |
| anxiety | 68 | 2 of 10 (mostly AI *reducing* anxiety, or medical) | dropped |
| declin* | 28 | 1 of 10 | dropped |
| concern* | 406 | 11 of 12 | kept |
| risk* | 434 | 9 of 12 | kept, "risk factor/assessment/stratification/prediction/score", "risk of bias" excluded |
| improv*, enhanc* | 847, 838 | 6 of 12 each (others are aims: "to improve") | kept |
| positive | 300 | 5 of 10 | kept, "positive attitude/perception" excluded (opinions about AI) |
| negative*, dependen* | 103, 117 | 6 of 10 | kept, "negative correlation", "dependent on", "dependent variable" excluded |

The exclusions are in `config/effect_exclusions.csv`, blanked before matching as for the categories.

**Result (3,977 items, before out-of-scope topics are removed):** benefit 1,225, harm 371, both 531, none 1,850. Share with no direction: news 91%, policy 89%, peer-reviewed 28%, preprints 31%. A seed-0 sample of 15 items per label, judged from title and matched words: about 9 of 15 harm, 11 of 15 benefit and 12 of 15 both looked right.

| Category | Benefit | Harm | Both | None |
| --- | --- | --- | --- | --- |
| learning and school | 979 | 211 | 414 | 849 |
| language and cognitive development | 478 | 73 | 203 | 223 |
| socio-emotional and mental health | 201 | 74 | 149 | 121 |
| inequality and access | 195 | 45 | 149 | 80 |
| safety and harmful content | 51 | 110 | 125 | 160 |
| privacy and data | 55 | 50 | 133 | 41 |
| screen time and play | 41 | 17 | 32 | 53 |

With `--min-effect-terms 2`: benefit 814, harm 160, both 95, none 2,908, so news almost never gets a direction. The default stays 1.

**Limits:**
- The rule reads wording, not findings. "To improve" is an aim, and "concerns" can be the author's or the participants'.
- Headlines are too short, so the direction rests mostly on research abstracts.
- Items about teachers using AI get a direction too.

**Also:** `config/effect_areas.csv` splits the 10 categories into 7 areas of a child's life and 3 context categories (AI companions and toys = the product; parenting and regulation = adults' response), for the report charts. Old columns of `items_tagged.csv` are unchanged: compared with the output of the previous `categorize.py`, all equal, and two runs give the same file.

### 9. Report and dashboard redesigned around the question (2 Dec)

**Problem:** the charts showed how much was written per source and per category, not what the effects are; the report had long tables (17-row topic table with long links, 13-column risk table, 15-row weak-signal table) that overloaded the reader.

**What was tried:** a clickable wireframe of six charts, reviewed chart by chart. Kept: framing over time, attention by area, evidence limits. Changed: the effects chart (add the % of good and bad framing), the risk chart (show each risk's name and its item counts), the weak signals (reduce the noise before publishing).

**Result (`report.py`, 3,436 items in scope):**
- 1,752 items state a direction: 59.0% benefit, 17.4% harm, 23.6% both; 49.0% of all items state none.
- Effects chart, harm share: from 9% (language and thinking) to 44% (safety and harmful content). Privacy is mostly "both" (56%).
- The report is now: key numbers, six charts (PNG pictures, `reports/charts/<date>/`) with one line each, what is new, and an appendix with every detail table. The dashboard shows the same six charts on one screen (3 x 2 tiles at 1440 x 900), each tile's tables in a "Details" pop-up. Charts are drawn once in `report_charts.py` (plotly) and used by both.
- Risk chart: short names added to `config/risk_register.csv` (new `short_name` column); in the dashboard the bubbles carry the number and a list beside them gives name, score and item counts.

**Weak-signal noise, measured with the chance check (20 shuffles of the dates):**

| Setting | Weak signals found | Chance gives (mean) |
| --- | --- | --- |
| words + phrases (old default) | 29 | 33.2 |
| words + phrases, month names and non-English function words ignored | 27 | 33.2 |
| phrases only | 6 | 6.5 |

An ignore list removed only 2 signals, so the noise is in single words, not in a few bad words. **Decided:** `trends.py --weak-term-type` default is now `phrases`. The six leads (children data, technology use, ai education, middle school, ai policy, research agenda) are still no more than chance gives, and the chart caption says so.

**What went wrong:** the first dashboard drew the risk chart too wide, because plotly measured it before the grid had its final size. Fixed by resizing every chart once the page has loaded.

**Rules review (rules-reviewer), fixed the same day:**
- Two claims were written in advance instead of measured. "Mostly news and policy headlines" is now a measured share: 62% of the items with no direction are news or policy. "The youngest are named least" was removed from the evidence caption.
- The framing chart crashed when no quarter reached `--min-quarter-items`. It now draws none and prints how many quarters were left out (2 of 17 with the default 20).
- Legend window lengths and the weak-signal source-type count now come from the options and trends.py settings, not fixed text.
- Every chart word (legends, axes, dashboard header) moved to `report_labels.csv` (new kind `chart_text`).
- The framing chart's title, "Is the framing shifting?", suggested an answer. It is now "Effect framing per quarter".
- A category missing from `config/effect_areas.csv` is reported with a WARNING.

**Checks:** two runs give byte-identical report and dashboard; the notebook (17 scripts, `report_charts.py` added) runs with no error in a folder holding only the notebook, `config/` and `data/`, and writes the same report. The PNGs need kaleido to start Chrome; without it the report says the picture was not made and the run goes on.

### 10. First snapshot and `run_scan.py` (2 Dec)

**Snapshot:** `report.py --save-snapshot` saved `data/snapshots/2026-11-22/` (named by the newest item): 3,436 items in scope, 38 topics, 6 weak signals, 8 risks. This is the baseline for "new since the last scan". The report and dashboard it rewrote were byte-identical to the committed ones.

**`run_scan.py`:** runs the weekly steps in order: three collectors, clean, categorize, cluster, trends (`--null-runs 20`), risks, report (`--save-snapshot`), and the analyst note when it exists and a key is set. A failed collector doesn't stop the run, because the items collected before are still in `data/raw/`. Any other failed step stops it, and `--from <step>` restarts there. Each step's result goes to the run log. `reports/latest_scan.md` gets a title line for the GitHub issue ("Scan <date>: N new items, N new weak signals") and the table of steps.

**Test run (on a copy of the folder in the scratchpad, never on the real data):**
- Full run with collection: 9 steps done, analyst note skipped (not written), about 3 minutes (cluster 36 s, academic 32 s, policy 30 s, trends 29 s). OpenAlex 139 new rows, PubMed 2, arXiv 3.
- Result against the 2026-11-22 snapshot: **141 new items, 0 new topics, 3 new weak signals**; 3,544 items in scope (564 out of scope); 33 items of the old snapshot no longer kept.

**First real run (2 Dec evening, real folder):** 9 steps done, analyst note skipped. OpenAlex 139 new rows, PubMed 2, arXiv 3, 0 failed requests. Snapshot `data/snapshots/2026-12-02/`: 3,539 items in scope (570 out of scope). Against 2026-11-22: **146 new items, 0 new topics, 3 new weak signals**; 43 items of the old snapshot no longer kept. Weak signals now: topic "design, ai, childrens, marketing", "children data", "research agenda", "data protection", "kids ai" (before: children data, technology use, ai education, middle school, ai policy, research agenda).

**What went wrong:** `cluster.py` ran again on the new items and renumbered the topics, so 7 of the 8 rising topics lost their name from `config/topic_names.csv` (keyed by `topic_name`, which starts with the topic number). The report shows their typical words instead. This will happen every week until the names are matched another way.

**Changed (same evening):** `report.py` now carries a name over by shared items. A topic not named in the file takes the name of the earlier snapshot's named topic that holds the largest share of its items, if that share is at least `--name-overlap` (0.5, a judgement call). An earlier name goes to one topic only, the one sharing the most items with it. The trace is in `data/topic_name_matches.csv`. **Result:** 29 of 33 names carried over from the 2026-11-22 snapshot, 25 of them with a share of 0.8 or more (lowest 0.579, "Teachers and GenAI in education"). All 8 rising topics are named again. 4 names found no topic (their topics split or merged).

**What went wrong:** the first version carried 0 names, because it treated every named topic as already used. Fixed: only names whose topic still exists count as used.

**Rules review (rules-reviewer), fixed the same day:**
- The issue title could report an old snapshot as this week's scan when `report.py` failed or was skipped. Now the counts are given only when `report.py` finished in this run; otherwise the title says "report not made" (tested with `--from analyst_note`).
- A stray folder or a `.DS_Store` in `data/snapshots/` was taken as a snapshot. Now only folders named YYYY-MM-DD count (tested with both).
- Collectors log failed requests but still exit 0, so a week with failed searches showed "done". Now the number of failed lines a collector adds to the log is written beside its step. This is not tested yet, because no request failed in the test run.
- `report.py` read the real log even in a test run. It now gets `--run-log`.
- `clean.py --until` defaults to today. `run_scan.py --until` passes a fixed date when a run must be repeated exactly.

**What went wrong:** two reruns on the same data gave different reports. The only difference was the report's collection-log table: it showed run_scan's own timed lines. **Changed:** `report.py` leaves out the `run_scan` lines (they describe the run, not the collection). After that, two runs with `--skip-collect --until 2026-12-02` gave byte-identical report, dashboard and summary.

### Still to do
- The weekly schedule (GitHub Actions workflow calling `run_scan.py`, after I agree to the push). GitHub Pages is already live.
- Decide whether `run_scan.py` goes in the notebook (it reruns every step, which the notebook already does one by one).
- "Who uses the AI" rule to bring back parent-facing health items; narrow "safety".
- Word report and slides, with the source bias, the chance check and the limits of R3.
