from ytsum.prompts import SYSTEM_PROMPT
from ytsum.web import render


def test_generated_page_has_no_leftover_placeholders():
    page = render()
    for placeholder in ("__SYSTEM_PROMPT__", "__DEFAULT_MODEL__", "__MAX_CHARS__", "/* CSS */", "/* JS */"):
        assert placeholder not in page, placeholder


def test_generated_page_embeds_the_shared_prompt():
    page = render()
    assert SYSTEM_PROMPT[:40] in page
    assert "generateContent" in page
