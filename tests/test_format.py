from ytsum.format import render_text
from ytsum.gemini import Summary
from ytsum.transcript import Snippet, Transcript


def test_render_text_shows_title_url_and_summary():
    transcript = Transcript(video_id="abc12345678", snippets=[Snippet(0, 1, "hello")])
    summary = Summary(
        tldr="It is short.",
        key_points=["One point", "Another point"],
        topics=["testing"],
        filler="None, it is two minutes.",
    )
    out = render_text(transcript, summary, {"title": "A video", "channel": "Someone"})
    assert "A video — Someone" in out
    assert "https://www.youtube.com/watch?v=abc12345678" in out
    assert "It is short." in out
    assert "- One point" in out
    assert "Topics: testing" in out


def test_render_text_without_a_video_or_a_summary():
    transcript = Transcript(video_id="", snippets=[Snippet(0, 1, "hello")], source="stdin")
    out = render_text(transcript, None, {})
    assert "watch?v=" not in out
    assert "pasted" in out
