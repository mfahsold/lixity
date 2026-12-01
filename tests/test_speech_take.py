from lixity.speech_take import select_reference_take


def test_reference_take_keeps_contiguous_text_and_shorter_endpoint():
    first = ("Mara öffnete die Werkstatttür. Draußen war es kühl. "
             "Hat jemand den Schlüssel gesehen? Mara sah auf den leeren Hof.")
    second = "Dies war eine andere Gegend. Der Bus fuhr langsam über die Brücke."
    text = f"# Anfang\n\n{first}\n\n# Ende\n\n{second}"
    result = select_reference_take(text, language="de", settings={}, seconds=30)
    assert result["status"] == "ready"
    take = result["selection"]
    assert take["text"] == first
    assert take["estimated_seconds"] < 30
    assert take["shorter_text"] == first.rsplit(" Mara", 1)[0]
    assert take["chapter"] == 1


def test_reference_take_handles_empty_manuscript():
    result = select_reference_take("# An empty chapter", language="en", settings={})
    assert result["status"] == "insufficient_source"
    assert result["selection"] is None
