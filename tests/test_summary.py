from ytsum.summary import parse_summary, split_chunks, truncate


def test_short_text_is_not_truncated():
    text, dropped = truncate("short one", 100)
    assert text == "short one"
    assert dropped == 0


def test_long_text_keeps_head_and_tail():
    text = "a" * 1000 + "MIDDLE" + "b" * 1000
    cut, dropped = truncate(text, 500)
    assert dropped == 1000 + 1000 + len("MIDDLE") - len(cut)
    assert cut.startswith("a" * 400)
    assert cut.endswith("b" * 100)
    assert "MIDDLE" not in cut


def test_split_chunks_cuts_at_sentence_ends():
    text = "one. two. three. four. five. six."
    chunks = split_chunks(text, 12)
    assert all(chunk.endswith(".") for chunk in chunks)
    assert " ".join(chunks).split() == text.split()


def test_split_chunks_keeps_a_short_transcript_whole():
    assert split_chunks("one. two.", 100) == ["one. two."]


def test_parse_summary_reads_clean_json():
    summary = parse_summary(
        '{"tldr": "It is about batteries.", "key_points": ["Lithium is heavy", "Solid state is fragile"], '
        '"topics": ["energy"], "filler": "20% is sponsor read."}'
    )
    assert summary.tldr == "It is about batteries."
    assert len(summary.key_points) == 2
    assert summary.topics == ["energy"]
    assert summary.filler == "20% is sponsor read."


def test_parse_summary_tolerates_markdown_fences():
    summary = parse_summary('```json\n{"tldr": "plain", "key_points": []}\n```')
    assert summary.tldr == "plain"


def test_parse_summary_falls_back_to_prose():
    summary = parse_summary("The video is about batteries, I think.")
    assert summary.tldr == "The video is about batteries, I think."
    assert summary.key_points == []
