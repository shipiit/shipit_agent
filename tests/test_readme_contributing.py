"""The README's Contributing section points contributors at `make test`.

The section ends with a link to CONTRIBUTING.md. The sentence telling
contributors they can run the whole suite with `make test` must come before
that link, so a reader sees the command before they follow the link.
"""

from __future__ import annotations

from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"
CONTRIBUTING_LINK = "[CONTRIBUTING.md](CONTRIBUTING.md)"


def _contributing_section() -> str:
    text = README.read_text()
    start = text.index("\n## Contributing\n") + len("\n## Contributing\n")
    end = text.find("\n## ", start)
    return text[start:] if end == -1 else text[start:end]


def test_contributing_section_tells_contributors_to_run_make_test_before_the_link() -> None:
    section = _contributing_section()
    assert "`make test`" in section, "README Contributing section does not mention `make test`"
    assert CONTRIBUTING_LINK in section, "README Contributing section lost its CONTRIBUTING.md link"
    assert section.index("`make test`") < section.index(CONTRIBUTING_LINK), (
        "`make test` is mentioned after the CONTRIBUTING.md link"
    )
