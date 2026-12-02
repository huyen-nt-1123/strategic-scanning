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

### Still to do
- `run_scan.py` and the weekly schedule (GitHub Actions, after I agree to create the repo and push).
- Save the first snapshot (`report.py --save-snapshot`) so "new since the last scan" has a baseline.
- "Who uses the AI" rule to bring back parent-facing health items; narrow "safety".
- Word report and slides, with the source bias, the chance check and the limits of R3.
