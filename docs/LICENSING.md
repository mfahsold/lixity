# Licensing

Lixity is licensed under **AGPL-3.0-or-later**. You can use it for private
writing, commercial publishing, paid editing, teaching and research. Using
Lixity does not transfer rights to your manuscript, research or book. A
separate written commercial license is available for Lixity-owned code.
[Full AGPL text](https://github.com/mfahsold/lixity/blob/main/LICENSE).

The compact `AGPL-3.0` label in GitHub and the app names the license family.
The package metadata declares `AGPL-3.0-or-later`.

## Sharing or integrating Lixity

When you convey Lixity, preserve the applicable license and copyright notices
and provide Corresponding Source as the AGPL requires. Section 13 also requires
an offer of Corresponding Source to users who interact remotely with a modified
version over a network. Separate commercial terms for Lixity-owned code leave
third-party licenses in force.

### When to talk to the maintainer

If you need proprietary integration or other terms beyond those the AGPL
permits, [contact the maintainer](mailto:mfahsold@googlemail.com?subject=Lixity%20Commercial%20License)
with the intended use and distribution.

The current release line has used AGPL-3.0-or-later since v0.4.0. The v0.3.0
release and the older 1.x through 3.x releases carried the
[Lixity Non-Commercial License 1.0](https://github.com/mfahsold/lixity/blob/main/licenses/historical/LICENSE-LNCL-1.0).
The [release history](releases/README.md) explains the numbering reset.

## Project funding

[Project funding](https://lixity.de/guides/support.html) is independent of
software licensing.

## Third-party components

| Component | Where its notices belong |
| :--- | :--- |
| Vendored browser libraries, including Leaflet and CodeMirror | The [vendor inventory](https://github.com/mfahsold/lixity/blob/main/src/lixity/ui/assets/vendor/README.md) records exact versions, sources and local changes. License files ship as package data. Static reading exports carry notices in `licenses/`. |
| Python dependencies and the desktop Python runtime | Installed wheels retain their upstream license files in package metadata. The desktop runtime retains those directories and the CPython license under `runtime/python/`. Check the actual platform bundle before redistribution. |
| Native Rust desktop host | The [desktop lockfile](https://github.com/mfahsold/lixity/blob/main/desktop/Cargo.lock) identifies the dependency set. The [cargo-deny policy](https://github.com/mfahsold/lixity/blob/main/desktop/deny.toml) checks dependency license expressions. Each native package carries the [generated notices](https://github.com/mfahsold/lixity/blob/main/desktop/THIRD_PARTY_NOTICES.txt) with upstream supplements. |

The Rust notices include upstream objc2's explanation of the bindings derived
from Apple SDKs. Review applicable platform terms for the distribution you plan.
The generated inventory covers the locked Rust workspace. Python runtime
dependencies and system libraries have their own notices and terms.

### Optional local providers

The Lixity distribution includes its integration code. Install the providers,
models and indexes separately. Redistribution of a provider, its dependencies
or its data is governed by their respective licenses.

| Component | License and provenance |
| :--- | :--- |
| Tachyon v0.1.12 | [MIT license and copyright notice](https://github.com/marselnenaj/tachyon/blob/v0.1.12/LICENSE). Preserve the notice when copying or distributing the executable. |
| Hamburg OpenStreetMap extract and derived search index | [OpenStreetMap contributors, ODbL 1.0](https://www.openstreetmap.org/copyright). Our local example uses the [Geofabrik Hamburg extract](https://download.geofabrik.de/europe/germany/hamburg.html). Keep the source, extract date and license with the index. Public distribution of a derived database is subject to the ODbL attribution and share-alike terms. |
| tiny-voca-de v0.1.1 | Code and model weights are Apache-2.0. Preserve the upstream [LICENSE](https://github.com/marselnenaj/tiny-voca-de/blob/v0.1.1/LICENSE) and [NOTICE](https://github.com/marselnenaj/tiny-voca-de/blob/v0.1.1/NOTICE). The notice credits the original tiny-voca project and identifies the training sources. |
| eSpeak NG | [GPL-3.0-or-later](https://github.com/espeak-ng/espeak-ng/blob/1.52.0/COPYING). The installed tiny-voca-de environment loads it through `espeakng-loader`. It sits outside the Lixity distribution, alongside the worker's other separately installed dependencies. Keep applicable notices and meet the GPL source obligations if distributing that version of eSpeak NG. |

The searchable OpenStreetMap index and the optional map tile service are
separately sourced. The [OSMF tile policy](https://operations.osmfoundation.org/policies/tiles/)
applies to the standard OpenStreetMap tile endpoint. The manuscript's saved
place suggestions retain the OpenStreetMap credit, extract date and object
reference. Keep this provenance visible when sharing maps or place data.

[Local provider setup](INSTALLATION.md#optional-local-providers) ·
[Demo image provenance and rights](assets/research/sources.json)

## Rights in imported research sources and citations

Permission to retain a source or a manuscript quotation applies to the local
copy. Before sharing a project backup, reading export or evidence excerpt,
check the publication rights for the material it contains. The AGPL governs
Lixity software. Independently copyrighted, licensed or public-domain material
keeps its own status.
[Quote retention workflow](research/USAGE.md#associate-a-manuscript-quote-with-a-claim).
