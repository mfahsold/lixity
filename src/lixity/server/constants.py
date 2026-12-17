"""Shared limits and defaults for the native server."""

from __future__ import annotations

from ..config import DEFAULT_HOST as DEFAULT_HOST  # re-exported
from ..config import DEFAULT_PORT as DEFAULT_PORT  # re-exported
from ..language import LANGUAGE_CHOICES as LANGUAGE_CHOICES  # re-exported

MAX_DASHBOARD_SOURCE_BYTES = 16 * 1024 * 1024
MAX_PAYLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_IMAGE_PAYLOAD_BYTES = 32 * 1024 * 1024
MAX_MEDIA_PAYLOAD_BYTES = 72 * 1024 * 1024
MAX_ARTIFACT_BYTES = 200 * 1024 * 1024  # 200 MB
# 180 seconds of mono 24 kHz PCM16 is 8.64 MiB, about 11.52 MiB in base64.
MAX_REFERENCE_SET_PAYLOAD_BYTES = 16 * 1024 * 1024
AUDIO_CAPTURE_ROUTE = "/api/audio-capture.js"

# Native UI capabilities, also used by synthetic documentation captures.
NATIVE_UI_ACTIONS = (
    "speech-render",
    "speech-plan",
    "voice-probe",
    "voice-reference-take",
    "audio-reference-set",
    "audio-audit",
    "site-export",
    "site-preflight",
    "analyze", "nda-draft", "manuscript-pdf", "submission", "research-reader", "research-image-ingest", "research-dossier-image",
    "research-media-ingest", "research-dossier-media", "research-dossier-pdf",
    "analysis-review",
    "motif-search",
    "research-compare",
    "research-manuscript-link",
    "research-manuscript-reanchor",
)

MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".pdf": "application/pdf",
    ".epub": "application/epub+zip",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
}
