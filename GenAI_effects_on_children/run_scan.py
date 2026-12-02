"""Run the whole weekly scan, step by step, and write a short summary of the run.

What it runs, in this order (each step is its own script in pipeline/, run
with the Python that runs this one, from this folder):

  1. collect_news.py, collect_academic.py, collect_policy.py   (web: new items only)
  2. clean.py, categorize.py, cluster.py                       (rebuild the items and topics)
  3. trends.py --null-runs N                                   (trends, weak signals, chance check)
  4. risks.py
  5. report.py --save-snapshot                                 (report, dashboard, snapshot)
  6. analyst_note.py, only when the script exists and ANTHROPIC_API_KEY is set
     (in the environment or in .env); otherwise skipped, with the reason

Rules:
- A collector that fails does not stop the run: the items it collected in
  earlier runs are still in data/raw/, so the later steps run on them. The
  failure is written to the run log and to the summary.
- Any other step that fails stops the run (the next steps read its output).
  Fix the problem, then restart from that step with --from <step>: the steps
  before it are not run again (their files are already on disk).
- Each step's result (done / failed / skipped, exit code, seconds) is appended
  to the run log (data/run_log.csv, or the SCAN_RUN_LOG variable, or --log),
  with "run_scan" in the collector column. The steps get the same log
  (through SCAN_RUN_LOG, and report.py through --run-log). The collectors log
  each failed request but still finish with exit code 0, so the number of
  "failed" lines a collector added to the log is counted and shown in the
  summary beside its step.
- The summary (--summary, default reports/latest_scan.md) has a title line
  "Scan <date>: N new items, N new weak signals" (for the GitHub issue), the
  table of steps and their status, and the link to the report. <date> is the
  newest snapshot's date (the date of the newest item, as in report.py).
  The counts are given only when report.py ran and finished in this run;
  otherwise the title says the report was not made. "New" uses report.py's
  rule: an item id, or a weak signal (kind, unit), that is not in the
  snapshot before it. Snapshots are the folders of --snapshots named
  YYYY-MM-DD (other files and folders are ignored). With only one snapshot
  the title says "first snapshot".
- Same data, same summary: the summary holds no time of day (the seconds per
  step go to the run log only). clean.py keeps items dated up to --until
  (default: today), so a rerun on a later day may keep items it rejected as
  future-dated before; give --until to repeat a run exactly.
- Test runs: the steps write to data/ and reports/ of the folder they run in,
  so a test run is made in a copy of this folder (scripts, config/, data/),
  never here.
- The script runs the steps and counts; it does not interpret the results.

Examples:
    python run_scan.py
    python run_scan.py --skip-collect
    python run_scan.py --from trends
    python run_scan.py --skip-collect --use-saved-topics --null-runs 5
    python run_scan.py --dry-run
    python run_scan.py --skip-collect --until 2026-11-22
"""

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd

# The step scripts live in pipeline/ (run from this folder, as every script is).
PIPELINE_DIR = Path("pipeline")
sys.path.insert(0, str(PIPELINE_DIR))  # so that `import common` finds pipeline/common.py
import common  # noqa: E402  (must come after the line above)

# The steps of the weekly run, in order: (short name, script in PIPELINE_DIR, options always given).
STEPS = [
    ("news", "collect_news.py", []),
    ("academic", "collect_academic.py", []),
    ("policy", "collect_policy.py", []),
    ("clean", "clean.py", []),
    ("categorize", "categorize.py", []),
    ("cluster", "cluster.py", []),
    ("trends", "trends.py", []),
    ("risks", "risks.py", []),
    ("report", "report.py", ["--save-snapshot"]),
    ("analyst_note", "analyst_note.py", []),
]
# Steps that go to the web to collect: a failure here does not stop the run.
COLLECT_STEPS = {"news", "academic", "policy"}
# Optional step: run only when its script exists and this key is set.
OPTIONAL_STEP, OPTIONAL_KEY = "analyst_note", "ANTHROPIC_API_KEY"
# Chance-check shuffles in trends.py: 20 is the weekly setting used so far.
NULL_RUNS = 20
# Where report.py saves its snapshots, and where the summary of the run goes.
SNAPSHOT_DIR = Path("data/snapshots")
SUMMARY_FILE = Path("reports/latest_scan.md")
# Name written in the collector column of the run log.
LOG_NAME = "run_scan"
# Lines of a failed step's output repeated in the summary, to see why it failed.
TAIL_LINES = 15


def step_command(name, script, options, args):
    """Return the command line of one step, with the options set by run_scan's own options."""
    command = [sys.executable, str(PIPELINE_DIR / script), *options]
    if name == "trends":
        command += ["--null-runs", str(args.null_runs)]
    if name == "cluster" and args.use_saved_topics:
        command += ["--use-saved"]
    if name == "clean" and args.until:
        command += ["--until", args.until]
    if name == "report":
        command += ["--snapshots", args.snapshots, "--run-log", str(args.log)]
    return command


def skip_reason(name, script, args, started):
    """Return why a step is not run (empty string when it runs)."""
    if not started:
        return f"before --from {args.start}"
    if name in COLLECT_STEPS and args.skip_collect:
        return "--skip-collect"
    if name == OPTIONAL_STEP and not (PIPELINE_DIR / script).exists():
        return f"{script} not written yet"
    if name == OPTIONAL_STEP and not os.environ.get(OPTIONAL_KEY):
        return f"{OPTIONAL_KEY} not set"
    return ""


def run_step(command, log_path):
    """Run one step, showing its output as it comes; return (exit code, seconds, last output lines)."""
    env = dict(os.environ, SCAN_RUN_LOG=str(log_path), PYTHONUNBUFFERED="1")
    start = time.monotonic()
    lines = []
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env) as process:
        for line in process.stdout:
            print("    " + line, end="")
            lines.append(line.rstrip())
    return process.returncode, round(time.monotonic() - start), lines[-TAIL_LINES:]


def failed_lines(log_path):
    """Return the number of 'failed' lines in the run log (0 when it does not exist yet)."""
    if not Path(log_path).exists():
        return 0
    return int((pd.read_csv(log_path, dtype=str, keep_default_na=False)["status"] == "failed").sum())


def snapshot_folders(snapshots):
    """Return the snapshot folders (named YYYY-MM-DD), oldest first."""
    if not Path(snapshots).exists():
        return []
    return sorted(folder for folder in Path(snapshots).iterdir()
                  if folder.is_dir() and re.fullmatch(r"\d{4}-\d{2}-\d{2}", folder.name))


def new_counts(snapshots):
    """Return (newest snapshot date, previous snapshot date or None, new items, new weak signals)."""
    folders = snapshot_folders(snapshots)
    if not folders:
        return None, None, None, None
    newest = folders[-1]
    if len(folders) == 1:
        return newest.name, None, None, None
    previous = folders[-2]
    ids = set(pd.read_csv(newest / "items.csv", dtype=str, keep_default_na=False)["id"])
    old_ids = set(pd.read_csv(previous / "items.csv", dtype=str, keep_default_na=False)["id"])
    weak = pd.read_csv(newest / "weak_signals.csv", dtype=str, keep_default_na=False)
    old_weak = pd.read_csv(previous / "weak_signals.csv", dtype=str, keep_default_na=False)
    old_keys = set(zip(old_weak["kind"], old_weak["unit"]))
    n_weak = sum(key not in old_keys for key in zip(weak["kind"], weak["unit"]))
    return newest.name, previous.name, len(ids - old_ids), n_weak


def write_summary(path, results, snapshots, failed_output):
    """Write the summary of the run (title line, step table, failed output) and return its title."""
    report = next(row for row in results if row["step"] == "report")
    date = previous = None
    if report["status"] != "done":
        title = f"Scan: report not made ({report['status']}: {report['note']})"
    else:
        date, previous, n_items, n_weak = new_counts(snapshots)
        if date is None:
            title = "Scan: report ran but no snapshot was found"
        elif previous is None:
            title = f"Scan {date}: first snapshot"
        else:
            title = f"Scan {date}: {n_items} new items, {n_weak} new weak signals"
    lines = [f"# {title}", ""]
    if date and previous is None:
        lines += ["First snapshot: nothing can be called new yet.", ""]
    elif date:
        lines += [f"Compared with the snapshot of {previous}.", ""]
    lines += ["| Step | Script | Status | Note |", "| --- | --- | --- | --- |"]
    for row in results:
        lines.append(f"| {row['step']} | `{row['script']}` | {row['status']} | {row['note']} |")
    if date:
        lines += ["", f"Report: `{Path(path).parent.as_posix()}/{date}.md`. Dashboard: `{Path(path).parent.as_posix()}/dashboard.html`."]
    for step, output in failed_output.items():
        lines += ["", f"## Last lines of {step}", "", "```", *output, "```"]
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return title


def main():
    """Read the options, run each step in order, log each result, write the summary, print a short recap."""
    sys.stdout.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    names = [name for name, _, _ in STEPS]
    parser.add_argument("--from", dest="start", choices=names, default=names[0], help="start at this step; the steps before it are not run (default: the first)")
    parser.add_argument("--skip-collect", action="store_true", help="do not collect: run on the items already in data/raw/")
    parser.add_argument("--use-saved-topics", action="store_true", help="cluster.py --use-saved: read the saved topics instead of clustering again (for tests; new items would have no topic)")
    parser.add_argument("--until", default="", help="given to clean.py: keep items dated up to this day, YYYY-MM-DD (default: clean.py's own, today)")
    parser.add_argument("--null-runs", type=int, default=NULL_RUNS, help=f"date shuffles of trends.py's chance check (default: {NULL_RUNS})")
    parser.add_argument("--snapshots", default=str(SNAPSHOT_DIR), help=f"snapshot folder, given to report.py (default: {SNAPSHOT_DIR})")
    parser.add_argument("--summary", default=str(SUMMARY_FILE), help=f"summary of the run (default: {SUMMARY_FILE})")
    parser.add_argument("--log", default=str(common.RUN_LOG), help=f"run log, also given to every step (default: {common.RUN_LOG}, or the SCAN_RUN_LOG variable)")
    parser.add_argument("--dry-run", action="store_true", help="print the steps and their commands, run nothing")
    args = parser.parse_args()

    started, results, failed_output, stopped = False, [], {}, ""
    for name, script, options in STEPS:
        started = started or name == args.start
        command = step_command(name, script, options, args)
        reason = stopped or skip_reason(name, script, args, started)
        if reason:
            print(f"- {name}: skipped ({reason})")
            results.append(dict(step=name, script=script, status="skipped", note=reason))
            if not args.dry_run and started:
                common.log(LOG_NAME, "skipped", name, reason, path=args.log)
            continue
        print(f"- {name}: {' '.join([Path(command[0]).name, *command[1:]])}")
        if args.dry_run:
            results.append(dict(step=name, script=script, status="would run", note=""))
            continue
        failed_before = failed_lines(args.log)
        code, seconds, tail = run_step(command, args.log)
        n_failed = failed_lines(args.log) - failed_before
        status = "done" if code == 0 else "failed"
        common.log(LOG_NAME, status, name, f"exit code {code} in {seconds} s", path=args.log)
        notes = [] if code == 0 else [f"exit code {code}"]
        if n_failed:
            notes.append(f"{n_failed} failed requests (see run log)")
        note = "; ".join(notes)
        if code != 0:
            failed_output[name] = tail
            if name in COLLECT_STEPS:
                note += "; later steps use the items collected before"
            else:
                stopped = f"{name} failed; restart with --from {name}"
        results.append(dict(step=name, script=script, status=status, note=note))
        print(f"  {name}: {status} in {seconds} s")

    if args.dry_run:
        print("Dry run: nothing was run, no summary written.")
        return
    title = write_summary(args.summary, results, args.snapshots, failed_output)
    counts = pd.Series([row["status"] for row in results]).value_counts()
    print(f"\n{title}")
    print("Steps: " + ", ".join(f"{n} {status}" for status, n in counts.items()))
    print(f"Wrote:\n  {args.summary}\n  {args.log} (one line per step)")
    if stopped:
        sys.exit(1)


if __name__ == "__main__":
    main()
