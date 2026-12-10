"""Opt-in loopback providers configured by the local installation."""
from __future__ import annotations

import http.client
import json
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlencode

from .research.models import GeographicFeature


class LocalProviderError(ValueError):
    """The configured optional provider is unavailable or returned invalid data."""


@dataclass(frozen=True)
class LocalProvider:
    port: int
    snapshot: str | None = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"


def local_provider(name: str) -> LocalProvider | None:
    from .service import _locations

    state, _runtime = _locations()
    try:
        configuration = json.loads((state / "local-providers.json").read_text(encoding="utf-8"))
        if not isinstance(configuration, dict):
            raise ValueError
        provider = configuration.get(name)
        if provider is None:
            return None
        port = provider["port"]
        if type(port) is not int or not 1024 <= port <= 65535:
            raise ValueError
        snapshot = date.fromisoformat(provider["snapshot"]).isoformat() if name == "tachyon" else None
        return LocalProvider(port, snapshot)
    except FileNotFoundError:
        return None
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise LocalProviderError("Invalid local-providers.json configuration") from exc


def search_places(provider: LocalProvider, query: str, language: str) -> list[dict[str, object]]:
    """Return bounded, validated point suggestions in the dossier's own format."""
    if not isinstance(query, str) or not 2 <= len(query.strip()) <= 160 or not query.isprintable():
        raise ValueError("Enter a place name between 2 and 160 characters")
    params = {"q": query.strip(), "limit": 6}
    if language in {"de", "en", "fr", "it"}:
        params["lang"] = language
    connection = http.client.HTTPConnection("127.0.0.1", provider.port, timeout=3)
    try:
        connection.request("GET", "/api?" + urlencode(params))
        response = connection.getresponse()
        if response.status != 200:
            raise LocalProviderError("Tachyon search is unavailable")
        decoded = json.loads(response.read(256 * 1024))
        features = decoded["features"]
        if decoded["type"] != "FeatureCollection" or not isinstance(features, list) or len(features) > 6:
            raise ValueError
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError) as exc:
        raise LocalProviderError("Tachyon search is unavailable") from exc
    finally:
        connection.close()

    results: list[dict[str, object]] = []
    for hit in features:
        try:
            properties = hit["properties"]
            name = properties.get("name") or properties.get("street") or properties.get("city")
            kind, identifier = properties["osm_type"], properties["osm_id"]
            if kind not in {"N", "W", "R"} or type(identifier) is not int or identifier <= 0:
                continue
            object_type = {"N": "node", "W": "way", "R": "relation"}[kind]
            osm_url = f"https://www.openstreetmap.org/{object_type}/{identifier}"
            description = f"© OpenStreetMap contributors (ODbL), {provider.snapshot}. {osm_url}"
            feature = GeographicFeature.model_validate({
                "type": "Feature", "geometry": hit["geometry"],
                "properties": {"label": name, "description": description},
            }, strict=False)
            if feature.geometry is None or feature.geometry.type != "Point":
                continue
            context = [properties.get(key) for key in ("type", "district", "city", "country")]
            results.append({
                "feature": feature.model_dump(exclude_none=True),
                "context": list(dict.fromkeys(item[:100] for item in context if isinstance(item, str) and item)),
            })
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return results
