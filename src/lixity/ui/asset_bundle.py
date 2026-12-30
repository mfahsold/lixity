"""Ordered packaged assets shared by UI renderers and local asset routes."""

from functools import lru_cache
from pathlib import Path

ASSET_DIR = Path(__file__).with_name("assets")
DIAGRAM_LIBRARY_FILE = "vendor/mermaid-tiny-12.4.1.min.js"
DIAGRAM_LIBRARY_ROUTE = "/api/" + DIAGRAM_LIBRARY_FILE
MAP_LIBRARY_FILE = "vendor/leaflet-1.9.4.min.js"
MAP_LIBRARY_ROUTE = "/api/" + MAP_LIBRARY_FILE
TELEPROMPTER_SCRIPTS = ("teleprompter.js",)
TELEPROMPTER_BUNDLE_ROUTE = "/api/optional/teleprompter.js"
SPEECH_BUNDLE_ROUTE = "/api/optional/speech.js"
PASSAGE_NAVIGATION_SCRIPT = "analysis-passage-navigation.js"
_DOSSIER_CHARACTER_SCRIPT = "research-dossier-character.js"
_DOSSIER_CHARACTER_STYLE = "research-dossier-character.css"
WORKSPACE_STYLES = (
    "design-tokens.css",
    "components.css",
    "dashboard.css",
    "vendor/photoswipe-5.4.4.css",
    "research-media.css",
    "research-navigation.css",
    "research-tools.css",
    "research-collections.css",
    _DOSSIER_CHARACTER_STYLE,
    "dossier-images.css",
    "vendor/leaflet-1.9.4.css",
    "dossier-geography.css",
    "workspace-reader.css",
    "manuscript-links.css",
    "excerpt.css",
    "workshop.css",
    "manuscript-reader.css", "literary-traces.css",
    "decision-review.css",
    "analysis-scope.css",
    "analysis-navigation.css",
    "section-navigation.css",
    "analysis-evidence.css",
    "reader-publication.css",
    "project-overview.css",
    "teleprompter.css",
)
WORKSPACE_SCRIPTS = (
    "read-only-site.js",
    "vendor/preact-11.3.0.min.js",
    "vendor/htm-3.1.1.umd.js",
    "vendor/photoswipe-5.4.4.umd.min.js",
    "research-media.js",
    "icons.js",
    "component-layer.js",
    "logging.js",
    "tooltips.js",
    "analysis-navigation.js",
    "interactions.js",
    "command-palette.js",
    "section-navigation.js",
    "register-settings.js", "word-bank.js",
    "site-publication-settings.js",
    "dashboard.js",
    PASSAGE_NAVIGATION_SCRIPT,
    "analysis-scope.js",
    "zotero-results.js",
    "research-cards.js",
    "research-core.js",
    _DOSSIER_CHARACTER_SCRIPT,
    "vendor/jsdiff-9.0.0.min.js",
    "research-content.js",
    "research-evidence.js",
    "research-lists.js",
    "research-collections.js",
    "research-review.js",
    "research-workspace.js",
    "research-dossier-drafts.js",
    "research-tools.js",
    "markdown-editor.js",
    "research-revisions.js",
    "workspace-state.js",
    "workspace-motion.js",
    "project-ui.js",
    "project-overview.js",
    "dossier-images.js",
    "dossier-geography.js",
    "style-space.js",
    "metric-context.js",
    "workspace-reader.js",
    "manuscript-selection.js",
    "manuscript-links.js",
    "manuscript-reader.js", "reader-trends.js", "quotation-review.js", "voice-review.js", "literary-traces.js",
    "excerpt.js",
    "workshop.js",
    "vendor/floating-ui-core-1.8.0.min.js",
    "vendor/floating-ui-dom-1.8.0.min.js",
    "analysis-evidence.js",
    "analysis-review.js",
    "reader-publication.js",
    "audio-take.js",
    "speech-presentation.js",
    "optional-bundles.js",
)
NATIVE_AUDIO_SCRIPTS = (
    "speech-direction.js",
    "speech-player.js",
    "audio-editions.js",
    "speech-recording.js",
    "speech-jobs.js",
    "speech-profiles.js",
    "speech-references.js",
    "speech-dialog-voice.js",
    "speech-dialog-studio.js",
    "speech.js",
)
# Standalone analysis reports have no workspace research or map controls.
REPORT_SCRIPTS = tuple(name for name in WORKSPACE_SCRIPTS if name not in (
    "manuscript-reader.js", "reader-trends.js", "quotation-review.js", "voice-review.js", "literary-traces.js", "optional-bundles.js", "speech-presentation.js",
    "audio-take.js", "register-settings.js", "word-bank.js", "site-publication-settings.js", "research-collections.js", "research-tools.js", "analysis-navigation.js",
    "research-dossier-drafts.js", "research-revisions.js", "project-overview.js", "workspace-reader.js",
    "dossier-geography.js", "excerpt.js", "workshop.js", "manuscript-selection.js", "manuscript-links.js",
    PASSAGE_NAVIGATION_SCRIPT, _DOSSIER_CHARACTER_SCRIPT, "vendor/jsdiff-9.0.0.min.js",
))
REPORT_STYLES = tuple(
    name for name in WORKSPACE_STYLES if name not in {
        "literary-traces.css", "teleprompter.css", "research-collections.css", "research-tools.css", "analysis-navigation.css",
        _DOSSIER_CHARACTER_STYLE, "excerpt.css", "workshop.css",
    }
)

# Curated publications reuse the shared renderers without dormant workspace controls.
PUBLICATION_STYLES = tuple(name for name in REPORT_STYLES if name != "analysis-evidence.css")
PUBLICATION_SCRIPTS = tuple(
    name for name in WORKSPACE_SCRIPTS if name not in {
        "register-settings.js", "word-bank.js", "site-publication-settings.js", "analysis-scope.js",
        "project-overview.js", "style-space.js", "metric-context.js", "workspace-reader.js",
        "manuscript-reader.js", "reader-trends.js", "quotation-review.js", "voice-review.js", "literary-traces.js", "manuscript-links.js", "manuscript-selection.js", "excerpt.js", "workshop.js",
        "analysis-evidence.js", "analysis-review.js",
        "vendor/floating-ui-core-1.8.0.min.js", "vendor/floating-ui-dom-1.8.0.min.js",
        "optional-bundles.js", "speech-presentation.js", "audio-take.js",
        "research-collections.js", "research-dossier-drafts.js", "research-tools.js",
        PASSAGE_NAVIGATION_SCRIPT, _DOSSIER_CHARACTER_SCRIPT, "vendor/jsdiff-9.0.0.min.js",
    }
)


@lru_cache(maxsize=16)
def bundle_assets(files: tuple[str, ...]) -> str:
    """Join packaged assets on first use; importing the module does no I/O."""
    return "\n".join((ASSET_DIR / name).read_text(encoding="utf-8") for name in files)
