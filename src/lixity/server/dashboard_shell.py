"""A reusable UTF-8 dashboard with slots for per-response markup."""

import re
from collections.abc import Mapping
from dataclasses import dataclass

_SLOTS = re.compile(rb"<script>|</body>|<!--dashboard-freshness-->|</head>|<body(?=[\s>])")


@dataclass(frozen=True)
class DashboardShell:
    body: bytes = b""
    slots: tuple[tuple[int, int, bytes], ...] = ()

    @classmethod
    def from_html(cls, html: str | bytes) -> "DashboardShell":
        body = html if isinstance(html, bytes) else html.encode("utf-8")
        return cls(body, tuple((match.start(), match.end(), match[0]) for match in _SLOTS.finditer(body)))

    def chunks(self, replacements: Mapping[bytes, bytes]) -> list[bytes | memoryview]:
        """Borrow all unchanged bytes, replacing only the small requested slots."""
        raw = memoryview(self.body)
        chunks: list[bytes | memoryview] = []
        start = 0
        for left, right, token in self.slots:
            if token in replacements:
                chunks.extend((raw[start:left], replacements[token]))
                start = right
        chunks.append(raw[start:])
        return chunks
