import pytest

from scripts.evaluate_unmarked import diagnose


def test_unmarked_uses_paragraphs_and_retains_contractions():
    text = '“I can’t,” he said. “Stay.”\n\nEmpty.\n\n“Wait!”\n\nShe said: Doors.'
    mask = [i in (2, text.index("Wait"), text.index("Stay")) for i in range(len(text))]
    assert diagnose(text, mask, "en") == {"tp": 1, "fp": 1, "tn": 1, "fn": 2}
    with pytest.raises(ValueError):
        diagnose(text, mask[:-1], "en")
