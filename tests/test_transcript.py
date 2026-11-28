from ytsum.transcript import Transcript, extract_video_id, Snippet, _vtt_to_text


def test_extract_video_id_accepts_plain_id():
    assert extract_video_id("dQw4w9WgXcQ") == "dQw4w9WgXcQ"


def test_extract_video_id_accepts_common_url_shapes():
    cases = [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PL1234567890ab&index=3",
        "https://youtu.be/dQw4w9WgXcQ",
        "https://www.youtube.com/shorts/dQw4w9WgXcQ",
        "https://www.youtube.com/embed/dQw4w9WgXcQ",
        "https://www.youtube.com/live/dQw4w9WgXcQ",
        "  https://m.youtube.com/watch?v=dQw4w9WgXcQ  ",
    ]
    for url in cases:
        assert extract_video_id(url) == "dQw4w9WgXcQ", url


def test_extract_video_id_rejects_junk():
    for value in ["", "not a url", "https://example.com/", "https://youtube.com/playlist?list=PL1234"]:
        try:
            extract_video_id(value)
        except ValueError:
            continue
        raise AssertionError(f"{value!r} should not parse")


def test_transcript_text_joins_snippets():
    transcript = Transcript(
        video_id="abc",
        snippets=[Snippet(0, 2, "hello"), Snippet(2, 3, "world")],
    )
    assert transcript.text == "hello world"
    assert transcript.duration_seconds == 5


def test_vtt_to_text_strips_timestamps_and_dupes():
    vtt = """WEBVTT
Kind: subtitles
Language: en

00:00:00.000 --> 00:00:02.000
<b>hello</b>

00:00:02.000 --> 00:00:04.000
hello

00:00:04.000 --> 00:00:06.000
world
"""
    assert _vtt_to_text(vtt) == "hello world"
