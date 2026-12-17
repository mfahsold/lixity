"""Reproduce the local debt report across small synthetic Git revisions."""

import json
from collections import Counter

import pytest

from scripts import technical_debt as debt


def test_scanners_distinguish_actions_and_keep_source_out_of_output():
    js = """function save() {
  write('PRIVATE_MARKER').catch(() => {});
  try { check(); } catch (_) {}
  retry().catch(report);
}"""
    found, _ = debt.scan("a.js", js)
    assert [r["rule"] for r in found] == ["empty rejection", "empty catch"]
    assert {r["owner"] for r in found} == {"save"}
    assert "PRIVATE_MARKER" not in json.dumps(found)
    rust, _ = debt.scan("a.rs", "fn save() {\n    let _ = write();\n    let ok = check();\n}")
    assert [r["rule"] for r in rust] == ["ignored Rust result"]
    py = "def f():\n    try: run()\n    except OSError: pass\n    except: pass\n"
    py += "    with suppress(Exception): run()\n" + "    if x: run()\n" * 101
    found, _ = debt.scan("a.py", py)
    assert Counter(r["rule"] for r in found) == {
        "long function": 1,
        "branch-heavy function": 1,
        "typed pass": 1,
        "broad suppression": 2,
    }


def test_overlapping_windows_collapse_to_one_pair():
    files = {"first.py": "one", "second.py": "two"}
    code = "\n".join(f"handle_operation({i})" for i in range(25))
    cache = {item: debt.scan(item[0], code) for item in files.items()}
    duplicates = list(debt.duplicates(files, cache))
    assert len(duplicates) == 2
    assert duplicates[0]["value"] == duplicates[1]["value"]
    assert not list(debt.duplicates({"first.py": "one"}, cache))


def test_history_stops_at_gap_and_preserves_duplicate_occurrences():
    def records(text):
        return {r["id"]: r for r in debt.scan("file.js", text)[0]}

    single = records("run().catch(() => {});")
    double = records("\n" + "run().catch(() => {});\n" * 2)
    result = debt.compare(
        double,
        single,
        [("latest", "2026-03-01", single), ("gap", "2026-02-01", {}), ("old", "2026-01-01", single)],
    )
    assert [(r["change"], r["oldest_observed"]) for r in result] == [("added", None), ("existing", "latest")]
    assert debt.compare({}, single, [])[0]["change"] == "removed"


def test_worktree_against_git_includes_new_files_and_excludes_private_vendor(tmp_path, monkeypatch):
    root = tmp_path
    debt.git(root, "init", "-q")
    folder = root / "src/lixity"
    folder.mkdir(parents=True)
    (root / ".gitignore").write_text(".artifacts/\n")
    file = folder / "test.py"
    file.write_text("try: run()\nexcept Exception: pass\n")
    debt.git(root, "add", ".")
    debt.git(
        root,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=t@example.invalid",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "-qm",
        "base",
    )
    file.write_text("run()\n")
    for sub in ("private", "vendor", "confidential"):
        (folder / sub).mkdir()
        (folder / sub / "ignore.py").write_text("invalid syntax!")
    (folder / "test.js").write_text("write().catch(() => {});")
    source = debt.source_state(root)
    directory = root / ".artifacts"
    report = debt.generate(root, directory, source)
    assert report["files"] == 2
    assert report["base"] == source["commit"]
    assert report["history"][0]["counts"] == {"broad suppression": 1}
    assert [r["change"] for r in report["findings"]] == ["added", "removed"]
    assert json.loads((directory / "debt.json").read_text()) == report
    assert "empty rejection" in (directory / "debt.md").read_text()
    # Removing a broad suppression must not offset a new silent rejection.
    monkeypatch.setattr(debt, "ROOT", root)
    monkeypatch.setattr("sys.argv", ["technical_debt.py", "--fail-on=handling"])
    assert debt.main() == 1
    (folder / "test.js").write_text("write().catch(report);")
    assert debt.main() == 0
    file.write_text("run_again()\n")
    with pytest.raises(ValueError, match="Source changed"):
        debt.generate(root, directory, source)


def test_browser_status_needs_valid_evidence_from_this_run(tmp_path):
    (tmp_path / "tests/browser").mkdir(parents=True)
    (tmp_path / "tests/browser/workbench.cjs").touch()
    (tmp_path / "browser").mkdir()
    path = tmp_path / "browser/results.json"
    path.write_text("{}")
    assert {j["status"] for j in debt.journeys(tmp_path, tmp_path, False)} == {"not_run", "missing"}
    with pytest.raises(ValueError):
        debt.journeys(tmp_path, tmp_path, True)
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "full_matrix": False,
                "jobs": 1,
                "status": "failed",
                "seconds": 1,
                "preflight": {"status": "not_required", "reason": "fixture"},
                "suites": [{"name": "workbench.cjs", "status": "failed", "seconds": 1, "exit_code": 1}],
                "counts": {"selected": 1, "completed": 1, "passed": 0, "failed": 1, "active": 0, "not_run": 0},
            }
        )
    )
    assert {j["status"] for j in debt.journeys(tmp_path, tmp_path, True)} == {"failed", "missing"}


def test_warnings_prioritize_new_handlers_and_only_report_positive_growth():
    def records(count, extra=""):
        code = "def measured():\n" + "    if condition: run()\n" * count + extra
        return {r["id"]: r for r in debt.scan("file.py", code)[0]}

    old = records(101)
    new = records(102, "    try: run()\n    except OSError: pass\n")
    warnings = debt.review_warnings(debt.compare(new, old, []))
    assert [w["category"] for w in warnings] == ["handling", "structure", "structure"]
    assert warnings[0]["message"] == "file.py:105 added typed pass"
    assert all(w["reason"] == "grew" for w in warnings[1:])
    assert not debt.review_warnings(debt.compare(old, new, []))
    assert not debt.review_warnings(debt.compare(new, new, []))
