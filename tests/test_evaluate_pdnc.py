"""Synthetic PDNC editions exercise byte offsets and aggregate-only reporting."""

import csv
import hashlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.evaluate_pdnc import evaluate, reference_mask


def _table(*records):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["quoteID", "quoteByteSpans", "subQuotationList"])
    for identifier, spans, parts in records:
        writer.writerow([identifier, json.dumps(spans), repr(parts)])
    return stream.getvalue().encode("utf-8-sig")


def _span(raw, fragment):
    part = fragment.encode("utf-8")
    start = raw.index(part)
    return [start, start + len(part)]


def _write_work(folder, raw, table):
    folder.mkdir()
    (folder / "novel_text.txt").write_bytes(raw)
    (folder / "quotation_info.csv").write_bytes(table)
    return folder


def _run(*works, module=True):
    args = ["-m", "scripts.evaluate_pdnc"] if module else ["scripts/evaluate_pdnc.py"]
    return subprocess.run(  # noqa: S603 - fixed interpreter and local script
        [sys.executable, *args, *map(str, works)],
        cwd=Path(__file__).resolve().parents[1], env={**os.environ, "PYTHONPATH": "src"},
        capture_output=True, check=False, text=True,
    )


def test_discontinuous_quotation_maps_utf8_bytes_to_codepoints_without_filling_gaps():
    text = "🪶 Mara said, “Café,\nplease,” then “go now.”"
    raw = text.encode("utf-8")
    spans = [_span(raw, "Café,\nplease,"), _span(raw, "go now.")]
    table = _table(("q", spans, ["Café, please,", "go now."]))
    actual, mask, quotes, parts = reference_mask(raw, table)
    assert actual == text
    assert len(mask) == len(text) < len(raw)
    assert "".join(c for c, selected in zip(text, mask, strict=True) if selected) == "Café,\nplease,go now."
    assert "".join(c for c, selected in zip(text, mask, strict=True) if not selected) == "🪶 Mara said, “” then “”"
    assert (quotes, parts) == (1, 2)


def test_ascii_reference_is_checked_per_segment_and_per_id():
    raw = b"Don't wait. Come back."
    table = _table(
        ("q1", [_span(raw, "Don't"), _span(raw, "wait")], ["Don't", "wait"]),
        ("q2", [_span(raw, "Come back")], ["Come back"]),
    )
    _, mask, quotes, parts = reference_mask(raw, table)
    assert (quotes, parts) == (2, 3)
    assert sum(mask) == len("Don'twaitCome back")
    assert not mask[5] and not mask[-1]


@pytest.mark.parametrize("span", [[1, 4], [0, 3], [2, 3]])
def test_utf8_character_cannot_be_split_at_either_boundary(span):
    raw = "🪶".encode()
    with pytest.raises(ValueError, match="splits a Unicode character"):
        reference_mask(raw, _table(("q", [span], ["🪶"])))


@pytest.mark.parametrize(("spans", "parts"), [
    ([], []), ([[0, 2]], []), ([[0, 2]], ["Hi", "Hi"]), ([[0, 2], [0, 2]], ["Hi"]),
    ([[0, 2]], ["hi"]), ([[0, 2]], [" "]), ([[0, 2]], [None]), ([[0, 2]], "Hi"),
    ([[-1, 2]], ["Hi"]), ([[1, 1]], ["Hi"]), ([[2, 1]], ["Hi"]), ([[0, 3]], ["Hi"]),
    ([[0, 1, 2]], ["Hi"]), ([[0.0, 2]], ["Hi"]), ([[False, 2]], ["Hi"]),
])
def test_bad_ranges_unpaired_segments_and_wrong_edition_are_rejected(spans, parts):
    with pytest.raises(ValueError):
        reference_mask(b"Hi", _table(("q", spans, parts)))


@pytest.mark.parametrize("table", [
    b"", _table(), b"quoteID,quoteID,quoteByteSpans,subQuotationList\n",
    b"quoteID,quoteByteSpans,wrongField\nq,[],[]\n",
    _table(("", [[0, 2]], ["Hi"])), _table(("  ", [[0, 2]], ["Hi"])),
    _table(("q", [[0, 2]], ["Hi"]), ("q", [[0, 2]], ["Hi"])),
    _table(("q", [[0, 2]], ["Hi"]), (" q ", [[0, 2]], ["Hi"])),
    b"quoteID,quoteByteSpans,subQuotationList\nq,invalid,[]\n",
])
def test_annotation_rows_require_valid_headers_ids_and_metadata(table):
    with pytest.raises(ValueError):
        reference_mask(b"Hi", table)


def test_work_names_and_texts_must_be_distinct(tmp_path):
    table = _table(("q", [[0, 2]], ["Hi"]))
    first = _write_work(tmp_path / "A", b"Hi", table)
    copy = _write_work(tmp_path / "B", b"Hi", table)
    with pytest.raises(ValueError, match="distinct"):
        evaluate([first, first])
    with pytest.raises(ValueError, match="Repeated novel text"):
        evaluate([first, copy])


def test_cli_reports_checksums_and_counts_without_quotes_ids_or_parent_paths(tmp_path):
    raw = "🪶 Mara said, “Café,\nplease,” then “go now.”".encode()
    table = _table(("private-id", [_span(raw, "Café,\nplease,"), _span(raw, "go now.")],
                    ["Café, please,", "go now."]))
    first = _write_work(tmp_path / "A", raw, table)
    second = _write_work(tmp_path / "B", b"Unmarked", _table(("secret", [[0, 8]], ["Unmarked"])))
    result = _run(first, second)
    assert result.returncode == 0 and not result.stderr
    direct = _run(first, second, module=False)
    assert direct.returncode == 0 and direct.stdout == result.stdout and not direct.stderr
    report = json.loads(result.stdout)
    assert report["corpus"] == "PDNC" and report["documents"] == 2
    work = report["works"]["A"]
    assert work["text_sha256"] == hashlib.sha256(raw).hexdigest()
    assert work["annotations_sha256"] == hashlib.sha256(table).hexdigest()
    assert (work["quotations"], work["subquotations"]) == (1, 2)
    assert (work["tokens"]["tp"], work["tokens"]["tn"]) == (4, 3)
    assert report["pooled"]["recall"] == 4 / 5
    assert report["macro"]["recall"] == 1 / 2
    assert report["macro_documents"] == {"precision": 1, "recall": 2, "f1": 2}
    assert all(value not in result.stdout for value in ("Mara", "please", "Unmarked", "private-id", "secret", str(tmp_path)))
    assert (first / "novel_text.txt").read_bytes() == raw
    assert (first / "quotation_info.csv").read_bytes() == table


@pytest.mark.parametrize("table", [
    _table(("private-id", [[0, 4]], ["Wrong edition"])),
    b"quoteID,quoteByteSpans,subQuotationList\nprivate-id,[],Unclosed[\n",
])
def test_cli_invalid_edition_stops_without_partial_results_or_private_details(tmp_path, table):
    valid = _write_work(tmp_path / "A", b"Hi", _table(("q", [[0, 2]], ["Hi"])))
    invalid = _write_work(tmp_path / "private-folder", b"Mara", table)
    result = _run(valid, invalid)
    assert result.returncode == 2
    assert not result.stdout
    assert "Check the PDNC" in result.stderr
    assert all(value not in result.stderr for value in (
        "Mara", "Wrong edition", "Unclosed", "private-id", "private-folder", "Traceback", str(tmp_path)
    ))


def test_numbered_chapters_reset_scanner_without_changing_token_population(tmp_path):
    raw = b'Chapter I. Opening\n\n"Stay here.\n\nCHAPTER II\n\n"I agree."\n\nIII.\n\nAfter.'
    work = _write_work(tmp_path / "A", raw, _table(("q", [_span(raw, "I agree.")], ["I agree."])))
    result = _run("--numbered-chapters", work)
    assert result.returncode == 0
    report = json.loads(result.stdout)
    assert report["chapter_regex"] and report["works"]["A"]["numbered_headings"] == 3
    normal = evaluate([work])["pooled"]
    bounded = report["pooled"]
    assert normal["fp"] > bounded["fp"] == 0
    assert normal["tp"] == bounded["tp"] == 2
    assert normal["fp"] + normal["tn"] == bounded["tn"]
    assert bounded["unresolved_tokens"] == 2


def test_numbered_chapter_experiment_rejects_unmatched_editions(tmp_path):
    work = _write_work(tmp_path / "A", b"Hi", _table(("q", [[0, 2]], ["Hi"])))
    with pytest.raises(ValueError, match="headings"):
        evaluate([work], numbered_chapters=True)
