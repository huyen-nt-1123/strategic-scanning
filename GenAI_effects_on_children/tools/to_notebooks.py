"""Make one Jupyter notebook with every script of the GenAI and children scan, with an offline mode.

Adapted from the notebook builder of the earlier Google ad news assignment.
The scripts (pipeline/ and tools/) are the originals and are left as they are:
the notebook is a copy of them, cut into cells, one section per script, in the
order of PIPELINE below. Run it from the project folder: the notebook is
written there, next to config/ and data/.

Rules (1-6 as in the Google assignment builder):

1. Each script gets a section. Its docstring becomes the first text cell; its
   "Examples:" block becomes option examples (rule 5).
2. Imports go in one cell, constants that follow each other in one cell,
   every function and class in its own cell, with the comments above it.
3. `__doc__.splitlines()[0]` is replaced by the first line of the docstring.
4. `parser.parse_args()` becomes `parser.parse_args(shlex.split(OPTIONS))`
   and the `if __name__ == "__main__":` block becomes a cell that calls main().
5. OPTIONS is typed in a cell, with the same words as on the command line.
   Its value is NOTEBOOK_OPTIONS[script] (below), or "" (every default).
6. Every script has a main(), so run a section from its top, not only its
   last cell. Scripts that import another script (e.g. `from trends import
   load_items`) import the .py file, not the notebook cells.

Added for this project:

7. Offline mode. The first code cell sets OFFLINE = True. Then:
   - the steps of WEB_STEPS (they go to the web) are not run: their main()
     cell prints that the committed data in data/raw/ is used instead;
   - clean.py runs with --until set to the newest date of the saved topics
     (data/item_topics.csv; its default is today, which would keep items dated
     after the saved run and break the next point);
   - cluster.py runs with --use-saved (reads the saved topics: no sentence
     model, no web access, no re-embedding);
   - nothing needs an API key.
   The checking tools (TOOLS) write to data/notebook_checks/, so running the
   notebook never replaces results they wrote earlier in data/.
   Set OFFLINE = False to collect new data and recompute the topics.
8. Helper files. The scripts imported by other scripts (found in the import
   lines, e.g. pipeline/common.py, pipeline/trends.py) are stored in a setup
   cell and written to their folder next to the notebook only when they are
   missing, so the notebook also runs when it is copied without the .py
   files. The setup cell puts SCRIPT_DIRS on Python's search path, so those
   imports find them. config/ and data/ must be next to the notebook.
9. A tool whose input files are not committed (NEEDS_FILES, e.g. the second
   trends run that compare_trends.py reads) is run only when they exist;
   otherwise its cell prints which files are missing.
10. Shared helpers that are not steps (no command line, e.g. common.py) get a
   section of their own, code only, so a reader sees them.

A script that has a command line but not exactly one `.parse_args()` and one
`if __name__ == "__main__":` block at the end is left out, and the reason is
printed.

A notebook that already exists is not replaced (it may have been edited by
hand): --force replaces it. It is saved with no output, and the same scripts
always give the same notebook.

Examples:
    python tools/to_notebooks.py
    python tools/to_notebooks.py --force
    python tools/to_notebooks.py --in pipeline/clean.py pipeline/categorize.py --out two_steps.ipynb
"""

import argparse
import ast
import json
from pathlib import Path

# The scripts, in the order they run: pipeline steps, each followed by the checking tools that read its output.
PIPELINE = [
    "pipeline/common.py",
    "pipeline/collect_news.py",
    "pipeline/collect_academic.py",
    "pipeline/collect_policy.py",
    "tools/check_queries.py",
    "pipeline/clean.py",
    "pipeline/categorize.py",
    "tools/check_terms.py",
    "pipeline/cluster.py",
    "tools/inspect_topics.py",
    "pipeline/trends.py",
    "tools/check_signals.py",
    "tools/compare_trends.py",
    "tools/what_if_terms.py",
    "tools/check_collection.py",
    "pipeline/risks.py",
    "pipeline/report_charts.py",
    "pipeline/report.py",
]
# The folders that hold the scripts; a script may import any script of these folders.
SCRIPT_DIRS = ["pipeline", "tools"]
# Checking tools: run by hand, not part of the weekly run (said in their section title).
TOOLS = {"check_queries.py", "check_terms.py", "inspect_topics.py", "check_signals.py", "compare_trends.py", "what_if_terms.py", "check_collection.py"}
# Steps that go to the web: skipped in offline mode.
WEB_STEPS = {
    "collect_news.py": "data/raw/news.csv",
    "collect_academic.py": "data/raw/academic.csv",
    "collect_policy.py": "data/raw/policy.csv",
    "check_queries.py": "data/query_check/",
}
# Options typed in the notebook (rule 5). An expression, so it can depend on OFFLINE.
# Tools that need a unit to check get one that exists in any run; trends.py runs its chance check as the weekly run does.
NOTEBOOK_OPTIONS = {
    # clean.py rejects items dated after --until (default: today), so a rerun on a later day would keep newer items and
    # no longer match the saved topics: offline, --until is the newest date of the saved topics (data/item_topics.csv is
    # committed, data/clean/ is not, so this also works from a fresh copy of the repository).
    "clean.py": '"--until " + max(pd.read_csv("data/item_topics.csv", usecols=["date"])["date"].astype(str)) if OFFLINE else ""',
    "cluster.py": '"--use-saved" if OFFLINE else ""',
    # Checking tools write to data/notebook_checks/, so running the notebook never replaces their earlier results in data/.
    "check_queries.py": '"--out-dir data/notebook_checks/query_check"',
    "check_terms.py": '"--out-dir data/notebook_checks/term_check"',
    "inspect_topics.py": '"--group 0 --out data/notebook_checks/inspect_group_0.csv"',
    "check_signals.py": '"--term unsafe --out-dir data/notebook_checks/signal_check"',
    "compare_trends.py": '"--out-dir data/notebook_checks/compare_trends"',
    "what_if_terms.py": '"--drop \'privacy and data=privacy\' --out-dir data/notebook_checks/what_if"',
    "check_collection.py": '"--out-dir data/notebook_checks/collection_check"',
    "trends.py": '"--null-runs 20"',
}
# Tools whose input is not committed (it is made by hand with other options): run only when the files are there.
NEEDS_FILES = {
    "compare_trends.py": ["data/trends_no_zenodo_rising.csv", "data/weak_signals_no_zenodo.csv"],
}
# The title written above the first cell of each kind
HEADINGS = {
    "imports": "Imports",
    "constants": "Constants",
    "function": "Functions",
    "main": "main(): the steps, in the order they run",
}
# Kinds of code where pieces that follow each other share one cell
MERGED_KINDS = {"imports", "constants"}
# What the notebook cannot run as it is (rules 3 and 4), and what replaces it
FIRST_LINE_OF_DOC = "__doc__.splitlines()[0]"
PARSE_ARGS = ".parse_args()"
PARSE_OPTIONS = ".parse_args(shlex.split(OPTIONS))"
# The kernel the notebook asks for: the Python of the environment Jupyter was started from
KERNEL = {"display_name": "Python 3", "language": "python", "name": "python3"}
# The name of the notebook written by default
DEFAULT_OUT = "genai_children_all_steps.ipynb"


def kind_of(node):
    """Say what a top-level piece of a script is: imports, constants, function, main or run."""
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return "imports"
    if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
        return "main" if node.name == "main" else "function"
    if isinstance(node, ast.If) and "__name__" in ast.unparse(node.test):
        return "run"
    return "constants"


def cut_in_pieces(source):
    """Return the docstring of a script and its code as a list of (kind, text)."""
    tree = ast.parse(source)
    lines = source.splitlines()
    nodes = tree.body
    docstring = ast.get_docstring(tree) or ""
    previous_end = 0
    if docstring:
        previous_end = nodes[0].end_lineno
        nodes = nodes[1:]
    spans = []
    for node in nodes:
        kind = kind_of(node)
        if spans and spans[-1][0] == kind and kind in MERGED_KINDS:
            spans[-1][2] = node.end_lineno
        else:
            spans.append([kind, previous_end, node.end_lineno])
        previous_end = node.end_lineno
    pieces = [(kind, "\n".join(lines[start:end]).strip("\n")) for kind, start, end in spans]
    return docstring, pieces


def local_imports(script):
    """Return the paths of the .py files of SCRIPT_DIRS that a script imports."""
    names = set()
    for node in ast.walk(ast.parse(script.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return sorted(Path(folder) / f"{name}.py" for name in names for folder in SCRIPT_DIRS
                  if (Path(folder) / f"{name}.py").exists())


def split_examples(docstring, script_path):
    """Take the "Examples:" block out of a docstring. Return the text left and the options of each example."""
    text, options, in_examples = [], [], False
    for line in docstring.splitlines():
        if line.strip() == "Examples:":
            in_examples = True
        elif in_examples and line.startswith(" "):
            options.append(line.strip().removeprefix("python").strip().removeprefix(script_path).strip())
        else:
            in_examples = False
            text.append(line)
    return "\n".join(text).strip(), options


def options_cell(examples, value):
    """Write the cell where the options are typed."""
    lines = [
        "import shlex  # cuts the OPTIONS text into words, the way the command line does",
        "",
        '# The options, written as on the command line. "" means every default.',
        '# "--help" lists all of them (and then stops the cell, which is normal).',
    ]
    if any(examples):
        lines.append("# Examples from the script:")
        lines.extend(f"#   OPTIONS = {example!r}" for example in examples if example)
    lines.append(f"OPTIONS = {value}")
    return "\n".join(lines)


def run_cell(script_name):
    """Write the cell that runs a step: main(), or a message in offline mode for a step that goes to the web."""
    if script_name in NEEDS_FILES:
        return (f"missing = [name for name in {NEEDS_FILES[script_name]!r} if not Path(name).exists()]\n"
                f"if missing:\n    print(\"{script_name} not run: its input files are not here (they are made by hand, "
                f"see the examples of trends.py):\", ', '.join(missing))\nelse:\n    main()")
    if script_name not in WEB_STEPS:
        return "main()"
    return (f"if OFFLINE:\n    print(\"Offline mode: {script_name} goes to the web, so it is not run; "
            f"the committed data in {WEB_STEPS[script_name]} is used.\")\nelse:\n    main()")


def cell(cell_type, text, number):
    """Return one notebook cell, in the format of a .ipynb file."""
    result = {"cell_type": cell_type, "id": f"cell-{number}", "metadata": {}, "source": text.splitlines(keepends=True)}
    if cell_type == "code":
        result["execution_count"] = None
        result["outputs"] = []
    return result


def step_cells(script, title):
    """Return the cells of one script, as a list of (cell type, text). Raises ValueError when the script cannot be used."""
    source = script.read_text(encoding="utf-8")
    docstring, pieces = cut_in_pieces(source)
    kinds = [kind for kind, _ in pieces]
    is_helper = source.count(PARSE_ARGS) == 0 and "run" not in kinds
    if not is_helper:
        if source.count(PARSE_ARGS) != 1:
            raise ValueError(f"{source.count(PARSE_ARGS)} `{PARSE_ARGS}` in it, 1 expected")
        if kinds.count("run") != 1 or kinds[-1] != "run":
            raise ValueError('it does not end with one `if __name__ == "__main__":` block')

    text, examples = split_examples(docstring, script.as_posix())
    first_line = docstring.splitlines()[0] if docstring else script.name
    cells = [("markdown", f"## {title}: `{script.name}`\n\n{text}")]
    previous_kind = ""
    for kind, code in pieces:
        if kind == "run":
            cells.append(("markdown", f"### Options of `{script.name}`"))
            cells.append(("code", options_cell(examples, NOTEBOOK_OPTIONS.get(script.name, '""'))))
            run_text = f"### Run `{script.name}`"
            if script.name in WEB_STEPS:
                run_text += "\n\n> Goes to the web. In offline mode (`OFFLINE = True`) it is not run and the committed data is used."
            cells.append(("markdown", run_text))
            cells.append(("code", run_cell(script.name)))
            continue
        if kind != previous_kind:
            cells.append(("markdown", f"### {HEADINGS[kind]}"))
        code = code.replace(FIRST_LINE_OF_DOC, repr(first_line)).replace(PARSE_ARGS, PARSE_OPTIONS)
        cells.append(("code", code))
        previous_kind = kind
    return cells


def setup_cell(helpers):
    """Write the setup cell: the offline switch, the script folders on the search path, and the helper files."""
    lines = [
        "import sys",
        "from pathlib import Path",
        "",
        "# True: use the committed data (no web access, no API key, no re-embedding). False: collect and recompute.",
        "OFFLINE = True",
        "",
        "# Scripts imported by other scripts, in their folder next to the notebook (written only when they are missing).",
        f"for folder in {SCRIPT_DIRS!r}:",
        "    sys.path.insert(0, folder)",
        "HELPER_FILES = {",
    ]
    lines += [f"    {path.as_posix()!r}: {path.read_text(encoding='utf-8')!r}," for path in helpers]
    lines += [
        "}",
        "for name, source in HELPER_FILES.items():",
        "    if not Path(name).exists():",
        "        Path(name).parent.mkdir(parents=True, exist_ok=True)",
        "        Path(name).write_text(source, encoding='utf-8')",
        "        print(f'written: {name}')",
        "    elif Path(name).read_text(encoding='utf-8') != source:",
        "        print(f'{name} differs from the copy in this notebook: the file is used')",
        "for folder in ['config', 'data']:",
        "    if not Path(folder).is_dir():",
        "        raise SystemExit(f'The folder {folder}/ must be next to the notebook.')",
        "print('Setup done; OFFLINE =', OFFLINE)",
    ]
    return "\n".join(lines)


def intro_cell(sections):
    """Write the first cell of the notebook: what it is, the list of sections and how to use it."""
    lines = [
        "# GenAI and children: every step of the scan",
        "",
        "One section per script, in the order they run. The `.py` scripts are the originals; "
        "this notebook is a copy made by `tools/to_notebooks.py`. The rules of each step are in its first text cell.",
        "",
        "| Section | Script | What it is |",
        "| --- | --- | --- |",
    ]
    lines += [f"| {title} | `{name}` | {kind} |" for title, name, kind in sections]
    lines += [
        "",
        "How to use it:",
        "- Start Jupyter from the project folder, so `config/` and `data/` are found.",
        "- Run the setup cell first. With `OFFLINE = True` (the default) the steps that go to the web are skipped, "
        "the topics are read from the saved files, and nothing needs an API key.",
        "- Every script has a `main()`, so run a section from its top, not only its last cell.",
        "- Checking tools are run by hand to test a rule before changing `config/`; they are not part of the weekly run.",
    ]
    return "\n".join(lines)


def build_notebook(scripts):
    """Return the notebook made from the scripts, as a dictionary, and the scripts left out with the reason."""
    cells, sections, left_out, used, step = [], [], [], [], 0
    for script in scripts:
        is_tool = script.name in TOOLS
        try:
            source = script.read_text(encoding="utf-8")
            helper = PARSE_ARGS not in source
            title = "Shared helpers" if helper else ("Checking tool" if is_tool else f"Step {step + 1}")
            cells += step_cells(script, title)
            if not helper and not is_tool:
                step += 1
            kind = "helpers imported by the other scripts" if helper else ("checking tool, run by hand" if is_tool else "pipeline step")
            sections.append((title, script.as_posix(), kind))
            used.append(script)
        except (OSError, SyntaxError, ValueError) as error:
            left_out.append((script, error))
    helpers = sorted({path for script in used for path in local_imports(script)})
    cells.insert(0, ("code", setup_cell(helpers)))
    cells.insert(0, ("markdown", "## Setup"))
    cells.insert(0, ("markdown", intro_cell(sections)))
    notebook = {
        "cells": [cell(cell_type, text, number) for number, (cell_type, text) in enumerate(cells, start=1)],
        "metadata": {"kernelspec": KERNEL, "language_info": {"name": "python"}},
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    return notebook, used, helpers, left_out


def main():
    """Read the options, build the notebook from the scripts and write it."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--in", dest="sources", nargs="*", help="scripts to put in the notebook, in this order (default: the PIPELINE list)")
    parser.add_argument("--out", default=DEFAULT_OUT, help=f"notebook to write (default: {DEFAULT_OUT})")
    parser.add_argument("--force", action="store_true", help="replace the notebook if it already exists")
    args = parser.parse_args()

    scripts = [Path(source) for source in (args.sources or PIPELINE)]
    out = Path(args.out)
    if out.exists() and not args.force:
        print(f"NOT WRITTEN: {out} already exists, use --force to replace it")
        return

    notebook, used, helpers, left_out = build_notebook(scripts)
    for script, error in left_out:
        print(f"{script}: LEFT OUT ({error})")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(notebook, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Helper files stored in the setup cell: {', '.join(path.as_posix() for path in helpers) or 'none'}")
    print(f"{len(used)} of {len(scripts)} scripts put in the notebook, {len(notebook['cells'])} cells -> {out.resolve()}")


if __name__ == "__main__":
    main()
