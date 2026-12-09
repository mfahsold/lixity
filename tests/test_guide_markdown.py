"""Guide and blog Markdown alternates stay generated from their HTML sources."""

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / "docs" / "guides"
BLOG = ROOT / "docs" / "blog"
sys.path.insert(0, str(ROOT / "scripts"))

from build_guide_markdown import guide_markdown  # noqa: E402
from stage_pages import stage  # noqa: E402


def test_markdown_alternates_match_their_pages(tmp_path) -> None:
    pages = sorted([*GUIDES.glob("*.html"), *BLOG.glob("*.html")])
    assert pages, "guide and blog pages"
    output = tmp_path / "site"
    stage(ROOT / "docs", output)
    for page in pages:
        rel = page.relative_to(ROOT / "docs")
        target = output / rel.with_suffix(rel.suffix + ".md")
        assert target.is_file(), f"missing staged Markdown alternate for {rel.as_posix()}"
        assert target.read_text(encoding="utf-8") == guide_markdown(page)


def test_every_page_links_its_markdown_alternate(tmp_path) -> None:
    output = tmp_path / "site"
    stage(ROOT / "docs", output)
    for page in sorted([*GUIDES.glob("*.html"), *BLOG.glob("*.html")]):
        text = page.read_text(encoding="utf-8")
        match = re.search(r'rel="alternate" type="text/markdown" href="([^"]+)"', text)
        assert match, f"{page.name} does not link a Markdown alternate"
        assert match.group(1) == page.name + ".md"
        staged_dir = output / page.parent.relative_to(ROOT / "docs")
        assert (staged_dir / match.group(1)).is_file()


def test_article_markdown_preserves_table_sections_and_figure_images(tmp_path) -> None:
    page = tmp_path / "article.html"
    page.write_text('''<main><h1>Public example</h1>
<table><thead><tr><th>Tool</th><th>Evidence</th></tr></thead>
<tbody><tr><td>Local analysis</td><td>Chapter comparison</td></tr></tbody></table>
<figure><a href="full.png"><img src="preview.png" alt="Synthetic chapter map"/></a>
<figcaption>Review the source passage.</figcaption></figure></main>''', encoding="utf-8")
    rendered = guide_markdown(page)
    assert "| Tool | Evidence |\n| --- | --- |\n| Local analysis | Chapter comparison |" in rendered
    assert "![Synthetic chapter map](preview.png)" in rendered
    assert "Review the source passage." in rendered


def test_details_markdown_preserves_paragraphs_and_code_blocks(tmp_path) -> None:
    page = tmp_path / "details.html"
    page.write_text('''<main><details>
<summary>Verify <em>release</em> files</summary>
<p>Check <code>SHA256SUMS</code>, then read the <a href="checks.html">guide</a>
and <strong>verify</strong> the download.</p>
<pre><code>echo "verify"
  sha256sum --check SHA256SUMS</code></pre>
<div><p>Grouped <code>instructions</code> stay together.</p>
<details><summary>More checks</summary><p>Run the <strong>extra</strong> check.</p>
<pre><code>echo "extra"</code></pre></details></div>
</details></main>''', encoding="utf-8")

    assert guide_markdown(page) == '''**Verify *release* files**

Check `SHA256SUMS`, then read the [guide](checks.html) and **verify** the download.

```
echo "verify"
  sha256sum --check SHA256SUMS
```

Grouped `instructions` stay together.

**More checks**

Run the **extra** check.

```
echo "extra"
```
'''


def test_markdown_preserves_details_and_section_ids(tmp_path) -> None:
    page = tmp_path / "sections.html"
    page.write_text('''<main><details id="install"><summary>Install</summary>
<p>Use the published package.</p></details><section id="verify">
<h2>Verify</h2><p>Check the installed version.</p></section></main>''', encoding="utf-8")

    rendered = guide_markdown(page)
    assert '<a id="install"></a>\n\n**Install**' in rendered
    assert '<a id="verify"></a>\n\n## Verify' in rendered


def test_build_reports_and_removes_only_orphaned_generated_alternates(tmp_path) -> None:
    from build_guide_markdown import build

    guides = tmp_path / "docs" / "guides"
    blog = tmp_path / "docs" / "blog"
    guides.mkdir(parents=True)
    blog.mkdir(parents=True)
    (guides / "current.html").write_text("<main><h1>Current</h1></main>", encoding="utf-8")
    (guides / "current.html.md").write_text("stale", encoding="utf-8")
    (guides / "deleted.html.md").write_text("orphan", encoding="utf-8")
    (guides / "notes.md").write_text("authored", encoding="utf-8")
    (blog / "deleted.html.md").write_text("orphan", encoding="utf-8")

    assert set(build(check_only=True, root=tmp_path)) == {
        "guides/current.html.md", "guides/deleted.html.md", "blog/deleted.html.md"
    }
    assert (guides / "deleted.html.md").is_file()

    build(root=tmp_path)
    assert not (guides / "deleted.html.md").exists()
    assert not (blog / "deleted.html.md").exists()
    assert (guides / "notes.md").read_text(encoding="utf-8") == "authored"
    assert build(check_only=True, root=tmp_path) == []


def test_build_rejects_symlinked_sources_and_generated_targets(tmp_path) -> None:
    from build_guide_markdown import build

    guides = tmp_path / "docs" / "guides"
    blog = tmp_path / "docs" / "blog"
    guides.mkdir(parents=True)
    blog.mkdir(parents=True)
    private_page = tmp_path / "private.html"
    private_page.write_text("<main><h1>Private</h1></main>", encoding="utf-8")
    (guides / "linked.html").symlink_to(private_page)
    with pytest.raises(ValueError, match="must not be symlinks"):
        build(root=tmp_path)

    (guides / "linked.html").unlink()
    (guides / "current.html").write_text("<main><h1>Current</h1></main>", encoding="utf-8")
    private_markdown = tmp_path / "private.md"
    private_markdown.write_text("keep", encoding="utf-8")
    (guides / "current.html.md").symlink_to(private_markdown)
    with pytest.raises(ValueError, match="must not be symlinks"):
        build(root=tmp_path)
    assert private_markdown.read_text(encoding="utf-8") == "keep"


def test_build_rejects_a_symlinked_documentation_root(tmp_path) -> None:
    from build_guide_markdown import build

    private_docs = tmp_path / "private-docs"
    private_docs.mkdir()
    (tmp_path / "docs").symlink_to(private_docs, target_is_directory=True)
    with pytest.raises(ValueError, match="Documentation root"):
        build(root=tmp_path)


def test_markdown_preserves_authored_heading_links_and_aliases(tmp_path) -> None:
    page = tmp_path / "translated.html"
    page.write_text('''<main><h1>Einführung</h1>
<p><a href="#rhythmus">Zum Satzrhythmus</a> oder <a href="#contrast">zum Beispiel</a>.</p>
<a id="contrast"></a><h2 id="rhythmus">Passt der kürzere Rhythmus zur Handlung?</h2>
<p>Ein Beispiel.</p></main>''', encoding="utf-8")

    rendered = guide_markdown(page)
    assert "[Zum Satzrhythmus](#rhythmus) oder [zum Beispiel](#contrast)." in rendered
    assert ('<a id="contrast"></a>\n\n<a id="rhythmus"></a>\n\n'
            '## Passt der kürzere Rhythmus zur Handlung?') in rendered


def test_markdown_retains_quoted_examples_as_blockquotes(tmp_path) -> None:
    page = tmp_path / "passage.html"
    page.write_text('''<main><h1>Read the sentence</h1>
<blockquote>A board moved.</blockquote>
<blockquote><p>Read this <em>line</em>.</p><p>Then read the next.</p></blockquote>
<p>Consider the rhythm.</p></main>''', encoding="utf-8")

    rendered = guide_markdown(page)
    assert "> A board moved." in rendered
    assert "> Read this *line*.\n>\n> Then read the next.\n\nConsider the rhythm." in rendered
