"""Regression checks for the configuration review queue and demo ownership."""
import json
from copy import deepcopy
from pathlib import Path

import pytest

from scripts.audit_configuration import candidates, scope
from scripts.public_demos import WORKSHOP, load_workshop


def test_audit_locations_and_scopes():
    assert candidates(Path("sample.py"), 'if language == "de" and score > 0.4:\n    words = ("a", "b")') == [
        (1, "numeric comparison"), (1, "possible language branch"), (2, "string collection")
    ]
    assert candidates(Path("view.js"), "setTimeout(reset, 250)") == [(1, "timer")]
    assert candidates(Path("host.rs"), "Duration::from_secs(8)") == [(1, "timer")]
    assert scope("docs/demo/report.html") == "generated examples"
    assert scope("src/ui/vendor/chart.js") == "vendor"


@pytest.mark.parametrize("key", ["entryChapter", "socialSeconds", "reportBytes", "publicationBytes"])
@pytest.mark.parametrize("value", [False, 0, -1, 0.5])
def test_demo_positive_integers(tmp_path, key, value):
    catalog = deepcopy(WORKSHOP)
    catalog["demo"][key] = value
    path = tmp_path / "workshop.json"
    path.write_text(json.dumps(catalog), encoding="utf-8")
    with pytest.raises(ValueError, match=key):
        load_workshop(path)


def test_demo_paths(tmp_path):
    catalog = deepcopy(WORKSHOP)
    demo = catalog["demo"]
    path = tmp_path / "workshop.json"
    for filename in ("../sample.pdf", next(iter(demo["layouts"].values()))["file"]):
        demo["dossier"]["file"] = filename
        path.write_text(json.dumps(catalog), encoding="utf-8")
        with pytest.raises(ValueError, match="download"):
            load_workshop(path)
    demo["dossier"]["file"] = WORKSHOP["demo"]["dossier"]["file"]
    demo["media"][next(iter(demo["media"]))] = "../other.jpg"
    path.write_text(json.dumps(catalog), encoding="utf-8")
    with pytest.raises(ValueError, match="media"):
        load_workshop(path)
