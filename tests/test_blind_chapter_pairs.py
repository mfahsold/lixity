"""Assignment and failure paths on synthetic chapter labels only."""

import csv
import json
from collections import Counter

import pytest

from scripts.blind_chapter_pairs import prepare, summarize


def test_blind_packets_and_ordinal_counts(tmp_path):
    packets = tmp_path / "packets"
    for language in ("de", "en"):
        for i in range(1, 13):
            for kind in ("random", "contrast"):
                for side in "AB":
                    name = f"{language}-{i:02}-{kind}-{side}"
                    (tmp_path / f"{name}.txt").write_text(name)
    prepare(tmp_path, packets, 42)
    with pytest.raises(FileExistsError):
        prepare(tmp_path, packets, 42)
    key = packets / "key.json"
    plan = json.loads(key.read_text())["plan"]
    assert len(plan) == 240
    assert set(Counter(item["pair"] for item in plan).values()) == {5}
    assert set(Counter((item["pair"], item["order"]) for item in plan).values()) == {2, 3}
    assert len({(item["reader"], item["work"]) for item in plan}) == 240
    assert summarize(key, [])["received"] == 0
    responses = []
    for folder in packets.glob("*-R*"):
        with (folder / "responses.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows) == 6 and all(not row["difference"] for row in rows)
        assert "contrast" not in str(rows) and "random" not in str(rows)
        path = tmp_path / (folder.name + ".csv")
        with path.open("w") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            for row in rows:
                writer.writerow({**row, "difference": "?" if folder.name.startswith("de") else "4",
                                 "familiar": "no", "impression": "private"})
        responses.append(path)
    result = summarize(key, responses)
    assert result["received"] == 240 and "private" not in str(result)
    assert result["pairs"]["de-P01"]["median"] is None
    assert result["pairs"]["en-P02"]["median"] == 4
    with pytest.raises(ValueError):
        summarize(key, [path, path])
    path.write_text(path.read_text().replace(rows[0]["assignment"], "unknown"))
    with pytest.raises(ValueError):
        summarize(key, [path])
