"""Create an editable synthetic project through the normal Lixity APIs.

No browser fixtures, screenshots or publication wrappers belong to this module.
"""

import argparse
import json
import re
import shutil
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypedDict

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR / "src"))
if __package__:
    from .public_demos import DEMOS, PublicDemo
else:
    from public_demos import DEMOS, PublicDemo

DEMO_MANUSCRIPT = BASE_DIR / DEMOS["en"].manuscript
DEMO_MANUSCRIPT_DE = BASE_DIR / DEMOS["de"].manuscript
RESEARCH_ASSETS = BASE_DIR / "docs/assets/research"
WATCHMAN_STATEMENT = (
    "For the time being, all I can say is that there were two people by the gate. "
    "When I called, they ran towards the basin."
)
WATCHMAN_STATEMENT_DE = (
    "Im Augenblick kann ich nur sagen, dass zwei Personen am Tor standen. "
    "Als ich sie anrief, liefen sie hinüber zum Hafenbecken."
)


class LocalizedDemoCopy(TypedDict):
    description: str
    entry_hint: str
    about: str
    research_title: str
    research_body: str
    collection: str
    source_title: str
    source_body: str
    claim: str
    anchor: str
    harbour_alt: str
    harbour_context: str


def localized_demo_copy(language: str) -> LocalizedDemoCopy:
    """Read the authored content for a public project's localized edition."""
    catalog = json.loads((BASE_DIR / "samples/first-look-locales.json").read_text(encoding="utf-8"))
    content = catalog[language]
    if (set(content) != LocalizedDemoCopy.__required_keys__
            or any(not isinstance(value, str) or not value.strip() for value in content.values())):
        raise ValueError(f"Incomplete localized demo content: {language}")
    return content


def manuscript_title(text: str, fallback: str = "Manuscript") -> str:
    """Use the selected manuscript's title, independently of its language."""
    heading = re.search(r"(?m)^#\s+(.+?)\s*$", text)
    return heading[1] if heading else fallback


def reviewed_visual_sources(asset_dir: Path | None = None) -> list[tuple[dict, bytes]]:
    """Fail closed unless the two reviewed visual references match their manifest."""
    from lixity.research.images import validate_image

    asset_dir = asset_dir or RESEARCH_ASSETS
    manifest = json.loads((asset_dir / "sources.json").read_text(encoding="utf-8"))
    expected = {"hamburg-free-port-1900.jpg", "hamburg-harbour-1890-1900.jpg"}
    if {item["filename"] for item in manifest["sources"]} != expected or len(manifest["sources"]) != 2:
        raise ValueError("The reviewed research visual manifest must identify the two approved JPEGs")
    sources = []
    for item in manifest["sources"]:
        content = (asset_dir / item["filename"]).read_bytes()
        if sha256(content).hexdigest() != item["sha256"]:
            raise ValueError(f"Image differs from its reviewed SHA-256: {item['filename']}")
        image = validate_image(content, filename=item["filename"])
        if (image["width"], image["height"]) != (item["width"], item["height"]):
            raise ValueError(f"Image differs from its reviewed dimensions: {item['filename']}")
        sources.append((item, content))
    return sources


def _populate(work_dir: Path) -> dict:
    from lixity.research import api as research_api
    from lixity.research.dossier_analysis import MANUAL_DOSSIER_TAG
    from lixity.speech_direction import direction_state, save_direction

    research_proj = work_dir / "research-demo"
    manuscript_bytes = DEMO_MANUSCRIPT.read_bytes()
    manuscript_text = manuscript_bytes.decode("utf-8")
    if any(sentence not in manuscript_text for sentence in WATCHMAN_STATEMENT.split(". ")):
        raise ValueError("The reviewed synthetic recording must match the watchman’s dialogue")
    title = manuscript_title(manuscript_text)
    research_api.init(research_proj, title=title, language="en")
    (research_proj / "lixity.toml").write_text(
        f"title = {json.dumps(title, ensure_ascii=False)}\n"
        f'manuscript = "{DEMOS["en"].project_manuscript}"\nlanguage = "en"\n'
        'author_name = "Example Author"\n\n[characters.Mara]\n\n[characters.Ivo]\n\n[characters.Hansen]\n\n'
        '[motif_regexes]\n"For the time being" = \'\\bfor the time being\\b\'\n\n'
        '[audio]\nschema_version = "lixity-audio-settings/5"\nselected = "narrator"\n\n'
        '[audio.profiles.narrator]\nname = "Narrator"\nengine = "qwen3"\n'
        'voice = "Ryan"\nlanguage = "en"\nspeed = 1.0\nparagraph_pause = 0.65\nscene_pause = 1.2\n',
        encoding="utf-8",
    )
    source_text = """## Section 1: Port Authority Log – October 1923

At ten ten on the evening of October 14, 1923, the night watchman reported two unidentified figures attempting to force the external lock at the eastern gate of Warehouse 4.
The autumn mist obscured the water beyond the quay lamps. The figures ran towards the basin when challenged. No customs seals on the inner warehouse doors were broken.

## Preliminary entry: dictated before the transfer

Officer Hansen opened the crate beside the gate and found forty bundles of untaxed tobacco. The abandoned crate was prepared for transfer to the customs station at dawn.

## Follow-up: station inspection, October 15

Correction to the preliminary entry: the crate was first opened at the customs station at six ten. The count of forty tobacco bundles belongs to that inspection, not to the quay. Hansen signed this amendment after checking the transfer sheet.

A loose base board shifted while the crate was moved away from the drain. One lid plank cracked. The damaged lid was bound to prevent spillage; opening was deferred until arrival at the station. Mara identified the blood on the lid as hers. A blue label fragment and the older board number seventeen were retained separately.

## Witness limits

The watchman saw the two figures leave towards the basin. Mara saw a launch light and heard its engine after the light disappeared. Neither witness saw a crate loaded aboard, identified passengers or recovered a tool. The proposed crowbar and launch connection remain unconfirmed.
"""
    customs_file = work_dir / "customs_log_1923.txt"
    customs_file.write_text(source_text, encoding="utf-8")
    customs_res = research_api.ingest(
        research_proj,
        customs_file,
        title="Port Authority Customs Log (synthetic)",
        context={
            "genre": "Official Customs Register",
            "created_period": "1923",
            "depicted_period": "October 1923",
            "place": "Hamburg Free Port Zone",
            "perspective": "Third-Person Administrative",
            "provenance_note": "Synthetic demonstration text and Zotero identity metadata; not an archival document or verified historical account. "
                               "No live Zotero connection was used. The retained bytes remain available independently of Zotero.",
            "external_reference": {"provider": "zotero", "server_id": "synthetic-offline-example", "library": "users/0",
                                   "item_key": "DEMOLOG1", "attachment_key": "DEMOTXT1", "item_version": 1, "attachment_version": 1},
            "tags": ["Customs", "Warehouse 4"],
        },
        allow_retention=True,
    )
    weather_file = work_dir / "harbor_weather_notes.txt"
    weather_file.write_text(
        "## Harbor Weather Notes\n\n"
        "Mist covered the harbor before sunrise. A light wind carried drizzle "
        "across the eastern pier, and the quay lamps remained lit.\n\n"
        "## Setting Observations\n\n"
        "Wet cobblestones reflect a lamp more clearly than a face. From the eastern gate, "
        "the lamp lights the lock and crate but leaves the water in darkness. An engine "
        "can remain audible after the launch light disappears. This does not establish a route or boarding.\n\n"
        "## Office notebook: two entries for cart seventeen\n\n"
        "Mara copied a dispatch at eight in the evening. The ledger also lists cart seventeen "
        "as returned at six forty that evening, without a receiving signature. The earlier "
        "entry is squeezed into the margin. Reused boards, a copied number or a later ledger "
        "entry could explain the discrepancy; the notebook does not identify a culprit.\n\n"
        "## Reference limits\n\n"
        "These invented notes support a fictional scene; they are not historical evidence. "
        "The circa-1900 map and 1890–1900 harbour view are setting references. They cannot "
        "establish the lamp position, weather, warehouse layout or journey on this invented night in 1923.\n",
        encoding="utf-8",
    )
    weather_res = research_api.ingest(
        research_proj,
        weather_file,
        title="Harbor Weather Notes (synthetic)",
        context={
            "genre": "Fictional setting and office notes",
            "place": "Imaginary harbor",
            "provenance_note": "Synthetic demonstration text; not an archival document or verified historical account.",
            "tags": ["Weather", "Setting"],
        },
        allow_retention=True,
    )
    def retained_passage(source: dict, phrase: str) -> str:
        return next(passage["id"] for passage in source["passages"] if phrase in passage["verbatim"])

    customs_source = research_api.get_source(research_proj, customs_res["source_id"])
    weather_source = research_api.get_source(research_proj, weather_res["source_id"])
    passage_id = retained_passage(customs_source, "night watchman reported two unidentified figures")
    early_inspection = retained_passage(customs_source, "opened the crate beside the gate")
    corrected_inspection = retained_passage(customs_source, "crate was first opened at the customs station")
    damaged_lid = retained_passage(customs_source, "opening was deferred until arrival")
    witness_limits = retained_passage(customs_source, "Neither witness saw a crate loaded aboard")
    weather_passage = retained_passage(weather_source, "Mist covered the harbor")
    visibility_passage = retained_passage(weather_source, "An engine can remain audible")
    receipt_passage = retained_passage(weather_source, "ledger also lists cart seventeen")

    witness_file = work_dir / "watchman-reconstruction.txt"
    witness_file.write_text(
        "## Gate statement\n\n" + WATCHMAN_STATEMENT + "\n\n"
        "## Scope of the statement\n\n"
        "The watchman describes people leaving in the direction of the basin. He gives no name, "
        "boat identification or witnessed boarding. Mara separately describes a light and an engine.\n",
        encoding="utf-8",
    )
    witness_source = research_api.ingest(
        research_proj, witness_file, title="Watchman’s gate statement (synthetic transcript)",
        context={
            "genre": "Fictional witness transcript", "depicted_period": "October 1923",
            "place": "Eastern gate", "perspective": "Night watchman",
            "provenance_note": "Adapted from the authored dialogue in Questions on the Quay. The companion clip "
                               "uses synthetic narration of these words. The interview and its speaker are fictional.",
            "tags": ["Witness", "Transcript"],
        },
        allow_retention=True,
    )
    transfer_file = work_dir / "transfer-and-receipt-notes.txt"
    transfer_file.write_text(
        "## Transfer counterfoil\n\n"
        "The transfer sheet records handover after the lid was secured. The crate was handed over still closed. "
        "The station count belongs to the first opening at 06:10 on 15 October. Departure time and route are absent "
        "from the retained entries.\n\n"
        "## Receipt and ledger comparison\n\n"
        "The office register gives a return entry at 18:40 and a dispatch copied at 20:00 on 14 October. "
        "Both use seventeen. The label and receipt are cut from similar blue stock, but their torn edges do not fit. "
        "These observations leave the crate, reused board, and cart identities unresolved.\n\n"
        "## Morning handover\n\n"
        "The morning review preserves the line without a receiving signature. Mara can attest to copying the "
        "dispatch number. The receiving line leaves the carrier unidentified.\n",
        encoding="utf-8",
    )
    transfer_source = research_api.ingest(
        research_proj, transfer_file, title="Transfer and receipt notes (synthetic)",
        context={
            "genre": "Fictional transfer and office record", "depicted_period": "October 1923",
            "place": "Eastern quay, station and office",
            "provenance_note": "Author-created notes for the Warehouse 4 example. The time labels and observations "
                               "describe the fictional record. The exhibit images are authored facsimiles.",
            "tags": ["Transfer", "Receipt", "Warehouse 4"],
        },
        allow_retention=True,
    )
    witness_detail = research_api.get_source(research_proj, witness_source["source_id"])
    transfer_detail = research_api.get_source(research_proj, transfer_source["source_id"])
    watchman_passage = retained_passage(witness_detail, "When I called, they ran towards the basin")
    transfer_passage = retained_passage(transfer_detail, "The crate was handed over still closed")
    comparison_passage = retained_passage(transfer_detail, "their torn edges do not fit")
    morning_passage = retained_passage(transfer_detail, "The receiving line leaves the carrier unidentified")

    # Read-only browser responses below are serialized from this disposable,
    # API-created archive. The dashboard itself is the real controls UI.
    dossier_res = research_api.create_dossier(
        research_proj,
        title="Warehouse 4 case notes",
        body="Fictional case file for the six-chapter harbour story. Times and testimony belong to the invented case.\n\n"
        "## Timeline\n\n"
        "| Time | Working sequence | Status |\n| --- | --- | --- |\n"
        "| 14 October, 18:40 | Cart seventeen entered as returned | Receiving signature missing |\n"
        "| 20:00 | Mara copies the dispatch | Crate not seen by Mara |\n"
        "| 22:10 | Watchman calls for customs | Two figures leave towards the basin |\n"
        "| Before dawn | Cracked lid bound; crate transferred | Contents still unknown to Mara |\n"
        "| 15 October, 06:10 | Station inspection counts tobacco | Corrected log entry |\n"
        "| Morning | Mara limits her account to the dispatch she copied | Receiver still unidentified |\n\n"
        "## Accounts to compare\n\n"
        "The preliminary customs entry places the opening beside the gate. The signed follow-up "
        "moves it to the station. Preserve both passages: the correction changes the author’s "
        "working interpretation, not the retained earlier wording. The launch is heard, but boarding is not observed.\n\n"
        "## Custody and release of information\n\n"
        "The first three chapters stay with the quay witnesses. The formal note records the crate’s first opening "
        "at the station. The receipt and ledger then raise a separate office question. Keep the times in the "
        "fictional counterfoil beside the scene order; the archive chronology groups dated claims by day.\n\n"
        "## Open Questions\n\n"
        "- Who entered the return before Mara copied the dispatch?\n"
        "- Does seventeen identify this crate, a cart, or a reused board?\n"
        "- Why did Ivo reach for the label, and who told him to keep the gate clear?\n"
        "- Is the blank receiving line an omission or a deliberate removal?\n\n"
        "## Scene decisions\n\n"
        "Keep the crate closed on the quay. Let handling account for the blood and cracked plank. "
        "Introduce the number before the office scene; end with the missing signature rather than naming a culprit.\n\n"
        "## Evidence trail\n\nThese are explicit author associations, not automatic fact checks.\n\n"
        "```mermaid\nflowchart LR\n subgraph Retained evidence\n  P[Customs log passage]\n end\n"
        " P --> C[Authored claim]\n C --> Q[Manuscript quotation]\n C --> D[Author decision]\n```\n\n"
        "## Historical map\n\nCirca-1900 reference; not evidence of the invented 1923 incident.\n\n"
        "## Historical harbour view\n\n1890–1900 photochrom reference; not a photograph of the fictional event.",
        tags=[MANUAL_DOSSIER_TAG, "Warehouse", "Timeline"],
        evidence_ids=[passage_id, early_inspection, corrected_inspection, damaged_lid, receipt_passage],
        geography=json.loads((BASE_DIR / "docs/research/examples/harbour-geography.json").read_text(encoding="utf-8")),
    )
    weather_dossier = research_api.create_dossier(
        research_proj,
        title="Harbor setting notes",
        body="Fictional atmosphere and sightline notes. The weather and setting are fictional examples, not verified historical claims.\n\n"
        "## Weather\n\nMist closes the water view before it silences the launch. Rain has begun after the office closes; "
        "the covered cart seat can register as a small unexplained detail. Wet boots and a cold stove carry the night into the office scene.\n\n"
        "## Visibility and sound\n\n"
        "| Position | Available impression | Limit |\n| --- | --- | --- |\n"
        "| Quay lamp | Lock scratches, label, blood | Does not illuminate a face across the basin |\n"
        "| Eastern gate | Launch light, then engine | No witnessed boarding or cargo transfer |\n"
        "| Office desk | Paper edges, ink, ledger entries | Similar paper does not identify a sender |\n\n"
        "## Scene Planning\n\nUse the long harbour sentences before the short rescue beats. "
        "Keep Ivo’s movements visible without supplying his thoughts. Mara tries the label against her receipt; "
        "the edges do not fit. The later ledger discrepancy must therefore remain a question, not a solved identification.\n\n"
        "## Revision question\n\n"
        "Does chapter 2's shorter rhythm fit the action? Compare “A board moved. Mara turned.” with "
        "chapter 1's harbour description. Short sentences separate the physical actions; the longer opening "
        "lets Mara notice the quay before she has to act. This is an authored contrast, not a model's finding of good pace.\n\n"
        "A useful review can end with keeping those beats. If the passage feels mechanically chopped when read aloud, "
        "try joining an action to its consequence and compare the reading again. Neither shorter sentences nor "
        "matching the manuscript median is a goal. The measurement identifies what was counted; the author decides what works.\n\n"
        "## Reference boundaries\n\nThe historical map and harbour image establish their own dated visual context. "
        "The approximate walking and driving sketches are author-entered examples, not calculated routes or sightlines.\n\n"
        "## Next research questions\n\nWhich details of customs procedure need historical checking before a longer novel uses them? "
        "Could an actual warehouse layout support these movements? Leave both questions open in this fictional demonstration.\n\n"
        "## Reader introduction\n\nThe harbour in this story is an invented place within a real city's visual history. "
        "The quay, office and Warehouse 4 belong to the fiction. The old map and harbour view below offer a wider setting, "
        "rather than a plan of the characters' movements.\n\n"
        "## Reader weather\n\nLight reaches the lock more clearly than the water. Beyond the quay lamp, a sound may remain "
        "distinct after its source has disappeared into the mist. Keep that difference in mind as the witnesses describe the night.\n\n"
        "## Reader witness limits\n\nSeeing a light, hearing an engine and seeing someone board a boat are different observations. "
        "The three quay chapters leave gaps between them. The companion does not fill those gaps with an unseen journey.\n\n"
        "## Reader final clue\n\nA blank signature is an absence, not a name. The two ledger entries, reused board and torn paper "
        "leave several possible connections. The morning handover preserves the question instead of identifying a culprit.",
        tags=[MANUAL_DOSSIER_TAG, "Weather", "Setting"],
        evidence_ids=[weather_passage, visibility_passage, receipt_passage, witness_limits],
    )
    exhibits = research_api.create_dossier(
        research_proj, title="Warehouse 4 exhibit book",
        body="Authored facsimiles and witness reconstruction for the fictional Warehouse 4 case. "
        "Each exhibit helps inspect a particular limit of the case record.\n\n"
        "## Watchman’s statement\n\n"
        "Synthetic narration of dialogue from chapter 3. The watchman reports two figures and their direction "
        "of flight. The route beyond the basin remains open.\n\n"
        f"**Transcript.** “{WATCHMAN_STATEMENT}”\n\n"
        "## Transfer counterfoil\n\n"
        "The transfer records the closed crate moving from the quay to the station and places the count at the "
        "station. The sheet gives neither an exact departure time nor the cart’s path. Use the corresponding "
        "claim and the signed correction in the case notes to compare the location of first opening.\n\n"
        "## Dispatch receipt\n\n"
        "Mara can say she copied seventeen at eight. The receiving line is empty. The fictional receipt shows "
        "that limited act of copying and leaves the identity of the load unresolved.\n\n"
        "## Office ledger\n\n"
        "Read the 18:40 return against the 20:00 dispatch. Both carry seventeen. An empty signature leaves the "
        "carrier unidentified, and the register leaves the relationship between the crate and the cart unresolved.",
        evidence_ids=[watchman_passage, transfer_passage, comparison_passage, morning_passage],
        tags=[MANUAL_DOSSIER_TAG, "Warehouse", "Facsimiles", "Witness"],
    )
    image_resources = {}
    for item, visual_bytes in reviewed_visual_sources():
        dossier_current = research_api.get_dossier(research_proj, dossier_res["dossier_id"])
        caption_title = item["title"]
        if item["created_period"].casefold() not in caption_title.casefold():
            caption_title += f" ({item['created_period']})"
        credit = item["creator"] or "Library of Congress, Photochrom Print Collection"
        attached = research_api.attach_dossier_image(
            research_proj, dossier_res["dossier_id"], visual_bytes, filename=item["filename"],
            expected_snapshot=dossier_current["snapshot"], expected_revision=dossier_current["revision"],
            allow_retention=True, alt=item["alt"], title=item["title"],
            section="Historical map" if item["id"] == "hamburg-free-port-1900" else "Historical harbour view",
            caption=f"{caption_title}. {credit}. Public domain.",
            context={"genre": item["genre"], "created_period": item["created_period"], "place": item["place"],
                     "origin_url": item["origin_url"], "tags": ["Historical visual reference"],
                     "provenance_note": f"{item['provenance_note']}\nCredit: {item['credit']}\n"
                                        f"Rights: {item['rights']}\nCatalogue: {item['source_url']}"},
        )
        captured_id = attached["capture"]["source_id"]
        image = next(image for image in attached["images"] if image["source_id"] == captured_id)
        image_resources[image["url"]] = {"media_type": "image/jpeg", "asset_path": "docs/assets/research/" + item["filename"]}
    exhibit_assets = (
        (
            "warehouse-4-watchman.mp4", "290bff73d4844591b1f63f53a2857cd20eddc9f0cb0f62d4fce12a0f2ed1cbd4",
            "Watchman’s statement", "Gate statement (synthetic reconstruction)",
            "Captioned reconstruction of the fictional watchman reporting two figures and their direction of flight.",
            "Synthetic narration of the chapter 3 dialogue. Read the matching transcript in this section.",
            "Authored reconstruction voiced with the local Qwen Aiden preset and captioned in FilmCraft. "
            "The transcript preserves the stated direction toward the basin.",
        ),
        (
            "warehouse-4-receipt.png", "ad16a26f1f48b613137d306ff093ded2db8514ad382bb80b84623ca3729d77c7",
            "Dispatch receipt", "Dispatch receipt (authored facsimile)",
            "Fictional dispatch receipt dated 14 October 1923. Mara entered seventeen at 20:00. The receiving line is blank.",
            "Mara’s copied dispatch. The blank line leaves the receiver unknown.",
            "Authored facsimile of a fictional document. Its details are limited to the dispatch copied by Mara.",
        ),
        (
            "warehouse-4-ledger.png", "cad6f1f0f01c4049c533258d9365e71f06e8705c3490e629c555d6ebdb009ff8",
            "Office ledger", "Office ledger (authored facsimile)",
            "Fictional ledger dated 14 October 1923. Cart 17 returns at 18:40. A dispatch marked 17 follows at 20:00. The receiving line is blank.",
            "The return predates the copied dispatch. The missing receiving signature leaves the carrier unidentified.",
            "Authored facsimile of the fictional office register. The shared number leaves the cart and crate identities unresolved.",
        ),
    )
    current_exhibits = research_api.get_dossier(research_proj, exhibits["dossier_id"])
    exhibit_snapshot, exhibit_revision = current_exhibits["snapshot"], current_exhibits["revision"]
    for filename, digest, section, title, alt, caption, provenance in exhibit_assets:
        content = (RESEARCH_ASSETS / filename).read_bytes()
        if sha256(content).hexdigest() != digest:
            raise ValueError(f"Exhibit differs from its reviewed SHA-256: {filename}")
        attached = research_api.attach_dossier_media(
            research_proj, exhibits["dossier_id"], content,
            filename=filename, expected_snapshot=exhibit_snapshot,
            expected_revision=exhibit_revision, allow_retention=True,
            section=section, title=title, alt=alt, caption=caption,
            context={"genre": "Fictional scene exhibit", "depicted_period": "October 1923",
                     "provenance_note": provenance, "tags": ["Synthetic exhibit", "Warehouse 4"]},
        )
        exhibit_snapshot, exhibit_revision = attached["snapshot"], attached["latest_revision"]
        captured_id = attached["capture"]["source_id"]
        resource = next(item for item in [*attached["images"], *attached["media"]]
                        if item["source_id"] == captured_id)
        image_resources[resource["url"]] = {"media_type": resource["media_type"],
                                             "asset_path": "docs/assets/research/" + filename}
    research_api.create_claim(
        research_proj,
        title="Reformed customs seal",
        statement="The watchman reports intact seals on the inner warehouse doors, despite scratches on the external lock.",
        confidence="hypothetical", time_period="1922–1924", place="Hamburg Free Port Zone",
        dossier_id=dossier_res["dossier_id"],
    )
    research_api.create_claim(
        research_proj,
        title="Harbour tour research notes",
        statement="A future research visit could check the fictional warehouse layout against dated plans and surviving buildings.",
        confidence="hypothetical", time_period="present day", place="Hamburg",
    )
    claim_res = research_api.create_claim(
        research_proj,
        title="Attempted warehouse entry",
        statement="The customs log describes an attempted entry at Warehouse 4 in October 1923.",
        confidence="evidenced", time_period="1923", place="Hamburg Free Port Zone",
        actors=["Night watchman", "Customs officers"], dossier_id=dossier_res["dossier_id"],
    )
    research_api.link_evidence(
        research_proj, claim_id=claim_res["claim_id"], passage_id=passage_id,
        relation="supports", rationale="The initial fictional log reports the attempted entry; it does not identify the people.",
    )
    inspection = research_api.create_claim(
        research_proj, title="Where the crate was opened",
        statement="Hansen opened the crate on the quay before it was transferred to the customs station.",
        confidence="hypothetical", time_period="1923-10-14", place="Eastern quay",
        dossier_id=dossier_res["dossier_id"],
    )
    research_api.link_evidence(
        research_proj, claim_id=inspection["claim_id"], passage_id=early_inspection,
        relation="supports", rationale="The preliminary entry places the inspection beside the gate.",
    )
    research_api.link_evidence(
        research_proj, claim_id=inspection["claim_id"], passage_id=corrected_inspection,
        relation="contradicts", rationale="The signed correction explicitly places the first opening at the station.",
    )
    research_api.revise_record(
        research_proj, "claim", inspection["claim_id"], expected_revision=1,
        changes={"statement": "The crate was first opened at the customs station after dawn; the preliminary quay inspection entry was corrected.",
                 "confidence": "evidenced", "time_period": "1923-10-15", "place": "Customs station"},
        change_kind="supersession", reason="Prefer the signed follow-up while preserving the earlier interpretation and its conflicting citations.",
    )
    research_api.link_evidence(
        research_proj, claim_id=inspection["claim_id"], passage_id=corrected_inspection,
        relation="supports", rationale="This citation is explicitly linked to the revised interpretation, not silently transferred from version 1.",
    )
    lid = research_api.create_claim(
        research_proj, title="The cracked lid delayed inspection",
        statement="The damaged lid was bound for transport, and opening was deferred until the station.",
        confidence="evidenced", time_period="1923-10-14 / 1923-10-15", place="Eastern quay",
        dossier_id=dossier_res["dossier_id"],
    )
    research_api.link_evidence(
        research_proj, claim_id=lid["claim_id"], passage_id=damaged_lid, relation="supports",
        rationale="The follow-up records the cracked plank, binding and deferred opening in the fictional sequence.",
    )
    receipt = research_api.create_claim(
        research_proj, title="The missing receiving signature",
        statement="Cart seventeen appears as returned before the dispatch Mara copied; the missing signature leaves the connection unresolved.",
        confidence="hypothetical", time_period="1923-10-14", place="Warehouse office",
        actors=["Mara", "Foreman"], dossier_id=dossier_res["dossier_id"],
    )
    research_api.link_evidence(
        research_proj, claim_id=receipt["claim_id"], passage_id=receipt_passage, relation="contextualizes",
        rationale="The fictional working notebook keeps several explanations open; it does not identify a culprit.",
    )
    witness_claim = research_api.create_claim(
        research_proj, title="The watchman’s view ends at the basin",
        statement="The watchman reports two people by the eastern gate leaving towards the basin. "
                  "The fictional statement establishes the direction he reports and leaves their later movements unknown.",
        confidence="evidenced", time_period="1923-10-14", place="Eastern gate",
        actors=["Night watchman"], dossier_id=exhibits["dossier_id"],
    )
    research_api.link_evidence(
        research_proj, claim_id=witness_claim["claim_id"], passage_id=watchman_passage, relation="supports",
        rationale="The retained transcript gives the witness’s limited description of the figures and direction.",
    )
    research_api.link_evidence(
        research_proj, claim_id=witness_claim["claim_id"], passage_id=witness_limits, relation="qualifies",
        rationale="The customs record separates the watchman’s observation from Mara’s report of light and sound.",
    )
    custody = research_api.create_claim(
        research_proj, title="Custody passes to the customs station",
        statement="The transfer sheet records handover of the closed crate. The signed inspection counts the "
                  "contents at the station at 06:10. The cart’s precise route remains unknown.",
        confidence="evidenced", time_period="1923-10-15", place="Eastern quay and customs station",
        actors=["Hansen"], dossier_id=exhibits["dossier_id"],
    )
    research_api.link_evidence(
        research_proj, claim_id=custody["claim_id"], passage_id=transfer_passage, relation="supports",
        rationale="The fictional counterfoil records the handover between the two locations and leaves the departure time open.",
    )
    morning = research_api.create_claim(
        research_proj, title="The morning review leaves the carrier unidentified",
        statement="The missing signature leaves the carrier unidentified. Mara’s account establishes the number she copied. "
                  "The shared paper and number leave the load’s identity open.",
        confidence="evidenced", time_period="1923-10-15", place="Warehouse office",
        actors=["Mara", "Hansen", "Foreman"], dossier_id=exhibits["dossier_id"],
    )
    research_api.link_evidence(
        research_proj, claim_id=morning["claim_id"], passage_id=morning_passage, relation="supports",
        rationale="The fictional review records what Mara accepts responsibility for and preserves the signature gap.",
    )
    research_api.link_evidence(
        research_proj, claim_id=morning["claim_id"], passage_id=comparison_passage, relation="contextualizes",
        rationale="The observations explain why the dispatch receipt and ledger number still admit several interpretations.",
    )
    research_api.create_claim_relation(
        research_proj, lid["claim_id"], inspection["claim_id"], relation="causes",
        rationale="Author interpretation for the scene: securing the damaged lid moves the inspection to the station. This link does not verify causality.",
    )
    manuscript = research_proj / DEMOS["en"].project_manuscript
    manuscript.write_bytes(manuscript_bytes)
    manuscript_hash = sha256(manuscript_bytes).hexdigest()
    direction = direction_state(research_proj, manuscript)
    witness_passage = next(passage for passage in direction["passages"]
                           if passage["chapter"] == 3 and "When I called, they ran towards the basin." in passage["text"])
    save_direction(
        research_proj, manuscript,
        {"anchor": witness_passage["anchor"], "instructions": "Keep the witness matter-of-fact. Let the answer end plainly.",
         "pause_after": 0.8},
        expected_source_sha256=direction["source_sha256"], expected_settings_sha256=direction["settings_sha256"],
        expected_direction_sha256=direction["direction_sha256"],
    )
    for claim_id, revision, query in (
        (claim_res["claim_id"], 1, "Someone had tried the eastern gate of Warehouse 4."),
        (claim_res["claim_id"], 1, "Fresh scratches crossed the lock"),
        (lid["claim_id"], 1, "One plank cracked."),
        (inspection["claim_id"], 2, "The crate was first opened at the customs station at six ten."),
        (receipt["claim_id"], 1, "Cart seventeen: returned, six forty in the evening."),
        (witness_claim["claim_id"], 1, "When I called, they ran towards the basin."),
        (morning["claim_id"], 1, "She brought the torn edges together. They did not fit."),
    ):
        anchor = research_api.resolve_manuscript_anchor(research_proj, manuscript, query=query)
        research_api.link_manuscript_claim(
            research_proj, manuscript, claim_id, claim_revision=revision,
            selection={key: anchor[key] for key in ("start_line", "end_line", "paragraph_sha256", "start", "end", "quote")},
            expected_project_id=anchor["project_id"], expected_snapshot=anchor["snapshot"],
            expected_source_sha256=manuscript_hash, allow_retention=True,
            note="Explicit author association in a synthetic manuscript; not evidence that the fictional incident happened.",
        )
    research_api.revise_record(
        research_proj, "claim", claim_res["claim_id"], expected_revision=1,
        changes={"statement": "The customs log reports an attempted entry at Warehouse 4 in October 1923; the implement, people and launch connection remain unconfirmed."},
        change_kind="correction", reason="Distinguish the reported attempt from unobserved details; preserve both manuscript associations at their reviewed version 1.",
    )
    research_api.link_evidence(
        research_proj, claim_id=claim_res["claim_id"], passage_id=passage_id,
        relation="supports", rationale="The current wording describes the report, not independent verification of this invented incident.",
    )
    research_api.link_evidence(
        research_proj, claim_id=claim_res["claim_id"], passage_id=witness_limits,
        relation="qualifies", rationale="The witnesses do not establish a weapon, passengers or the launch connection.",
    )
    research_api.record_decision(
        research_proj, title="Keep the inspection at dawn",
        rationale="Use the signed station correction while preserving the contradictory preliminary entry in the research record.",
        claim_id=inspection["claim_id"], dossier_ids=[dossier_res["dossier_id"]],
        impact_on_plot="The crate stays closed through the quay scenes; the formal note reveals the tobacco after transfer.",
    )
    research_api.record_decision(
        research_proj, title="Move the discovery scene",
        rationale="Let Mara arrive before customs so her handling changes the physical evidence; this is an explicit fictional staging choice.",
        claim_id=claim_res["claim_id"], dossier_ids=[dossier_res["dossier_id"], weather_dossier["dossier_id"]],
        deviation_from_fact=True,
        impact_on_plot="The cut, cracked plank and label make her an involved witness rather than a distant observer.",
    )
    research_api.record_decision(
        research_proj, title="Leave the receiving signature blank",
        rationale="The two ledger entries and reused board support a question, not a solved identification.",
        claim_id=receipt["claim_id"], dossier_ids=[dossier_res["dossier_id"], exhibits["dossier_id"]],
        impact_on_plot="Mara takes responsibility for what she copied. The blank receiving line leaves a focused question for the ending.",
    )
    research_api.record_decision(
        research_proj, title="End the witnessed route at the basin",
        rationale="Let the watchman name a direction and let the engine supply a separate auditory clue. Keep the subsequent movement open.",
        claim_id=witness_claim["claim_id"], dossier_ids=[dossier_res["dossier_id"], exhibits["dossier_id"]],
        impact_on_plot="Mara can cross out the escape-by-boat inference. The next scene turns her attention back to the paper trail.",
    )
    from lixity.config import prepare_project_settings

    weighbridge_dossier = add_weighbridge_records(research_proj, work_dir)
    current_case = research_api.get_dossier(research_proj, dossier_res["dossier_id"])
    prepare_project_settings(research_proj, {
        "site_publications": {"readers": {
            "title": "Warehouse 4 — a reader's companion",
            "introduction": "Keep this context beside the story. Choose the last chapter you have finished to reveal the notes prepared for that point.",
            "entries": [
                {"dossier_id": weather_dossier["dossier_id"], "revision": 1, "section": "Reader introduction", "title": "The harbour around the story", "reveal_after_chapter": 0},
                {"dossier_id": dossier_res["dossier_id"], "revision": current_case["revision"], "section": "Historical map", "title": "A map from another time", "reveal_after_chapter": 0},
                {"dossier_id": dossier_res["dossier_id"], "revision": current_case["revision"], "section": "Historical harbour view", "title": "The harbour in colour", "reveal_after_chapter": 0},
                {"dossier_id": weather_dossier["dossier_id"], "revision": 1, "section": "Reader weather", "title": "Light and sound", "reveal_after_chapter": 1},
                {"dossier_id": weather_dossier["dossier_id"], "revision": 1, "section": "Reader witness limits", "title": "What a witness can tell", "reveal_after_chapter": 3},
                {"dossier_id": exhibits["dossier_id"], "revision": exhibit_revision, "section": "Watchman’s statement", "title": "The watchman’s statement", "reveal_after_chapter": 3},
                {"dossier_id": exhibits["dossier_id"], "revision": exhibit_revision, "section": "Transfer counterfoil", "title": "The transfer counterfoil", "reveal_after_chapter": 4},
                {"dossier_id": exhibits["dossier_id"], "revision": exhibit_revision, "section": "Dispatch receipt", "title": "Mara’s dispatch receipt", "reveal_after_chapter": 5},
                {"dossier_id": weather_dossier["dossier_id"], "revision": 1, "section": "Reader final clue", "title": "The receiving signature", "reveal_after_chapter": 6},
                {"dossier_id": exhibits["dossier_id"], "revision": exhibit_revision, "section": "Office ledger", "title": "The two ledger entries", "reveal_after_chapter": 6},
                {"dossier_id": weighbridge_dossier, "revision": 1, "section": "The fork at dawn", "title": "The road or the weighbridge?", "reveal_after_chapter": 6},
            ],
        }},
        "dossier_collections": {
            "case_records": {
                "name": "Warehouse Case Files",
                "dossier_ids": [dossier_res["dossier_id"], exhibits["dossier_id"], weighbridge_dossier],
            },
            "setting": {
                "name": "Atmosphere & Geography",
                "dossier_ids": [weather_dossier["dossier_id"]],
            },
        },
        "register_profiles": {
            "harbour_investigation": {
                "asl": [12.0, 22.0],
                "dialog_pct": [35.0, 65.0],
            },
            "quay_action": {
                "asl": [8.0, 16.0],
                "staccato_pct": [20.0, 50.0],
            },
        },
        "chapter_registers": {
            "1": "harbour_investigation",
            "2": "quay_action",
            "3": "harbour_investigation",
        },
    }).commit()
    research_api.reindex(research_proj)
    if not research_api.search(research_proj, "warehouse customs", limit=1)["hits"]:
        raise RuntimeError("Synthetic research source must produce a real passage citation")
    return {"project": research_proj, "image_resources": image_resources,
            "primary_claim_id": claim_res["claim_id"], "character_evidence_id": witness_limits}


def add_weighbridge_records(project: Path, work_dir: Path) -> str:
    """Retain two independent fictional accounts with different coverage."""
    from lixity.research import api
    from lixity.research.dossier_analysis import MANUAL_DOSSIER_TAG

    dossier = api.create_dossier(
        project, title="The road or the weighbridge?",
        body=(
            "## The fork at dawn\n\n"
            "The drain cover is before the fork. Both roads share that sound. "
            "At the end of chapter six, the cart is stationary and its shafts face the weighbridge. "
            "Mara does not see which road the driver takes with the horse.\n\n"
            "## What to check next\n\n"
            "Compare the tollkeeper's account and the shift tally. "
            "The tally records weighed vehicles. An empty slot cannot account for a horse alone."
        ),
        tags=[MANUAL_DOSSIER_TAG],
    )
    claim = api.create_claim(
        project, title="The driver may have left by the road",
        statement="After leaving the cart near the fork, the unidentified driver may have taken the horse onto the road.",
        place="Warehouse 4, road and weighbridge fork", dossier_id=dossier["dossier_id"],
    )
    for filename, title, genre, body, rationale in (
        (
            "tollkeeper-letter.txt", "Tollkeeper's letter to her sister (fictional)", "Private correspondence",
            "## October 15, after the morning bell\n\n"
            "I heard a horse on the road just before the bell. A man walked beside it. "
            "I could see the horse and the man under my lamp, but saw no cart. "
            "I couldn't see his face or where he had come from.\n",
            "Describes a man and horse on the road at a plausible time. It leaves their identity and origin open.",
        ),
        (
            "weighbridge-shift.txt", "Weighbridge morning shift tally (fictional)", "Operational shift tally",
            "## October 15, opening shift\n\n"
            "05:50 — weighbridge opened.\n"
            "06:00 — morning bell.\n"
            "06:07 — first cart weighed, south yard delivery.\n\n"
            "Tally rule: record each vehicle weighed. Horses led on foot are outside the tally.\n",
            "The first weighing gives a time boundary for recorded vehicles. The tally cannot trace an unweighed cart or a horse.",
        ),
    ):
        source_file = work_dir / filename
        source_file.write_text(body, encoding="utf-8")
        ingested = api.ingest(
            project, source_file, title=title, allow_retention=True,
            context={"genre": genre, "depicted_period": "15 October 1923",
                     "provenance_note": "Authored for this fictional incident. No historical source is claimed."},
        )
        passage = api.get_source(project, ingested["source_id"])["passages"][-1]
        api.link_evidence(project, claim_id=claim["claim_id"], passage_id=passage["id"],
                          relation="qualifies", rationale=rationale)
    return dossier["dossier_id"]


def _populate_de(work_dir: Path) -> dict:
    """Create the native German WIP book project (Die Kiste an Schuppen 4)."""
    from lixity.analysis_review import record_analysis_review, review_analysis
    from lixity.config import prepare_project_settings
    from lixity.research import api as research_api
    from lixity.research.dossier_analysis import MANUAL_DOSSIER_TAG
    from lixity.speech_direction import direction_state, save_direction

    research_proj = work_dir / "research-demo-de"
    manuscript_bytes = DEMO_MANUSCRIPT_DE.read_bytes()
    manuscript_text = manuscript_bytes.decode("utf-8")
    title = manuscript_title(manuscript_text)
    research_api.init(research_proj, title=title, language="de")
    (research_proj / "lixity.toml").write_text(
        f"title = {json.dumps(title, ensure_ascii=False)}\n"
        f'manuscript = "{DEMOS["de"].project_manuscript}"\nlanguage = "de"\n'
        'author_name = "Beispielautor:in"\n\n[characters.Mara]\n\n[characters.Ivo]\n\n[characters.Hansen]\n\n'
        '[motif_regexes]\n"Im Augenblick kann ich nur sagen" = \'\\bim augenblick kann ich nur sagen\\b\'\n\n'
        '[audio]\nschema_version = "lixity-audio-settings/5"\nselected = "narrator"\n\n'
        '[audio.profiles.narrator]\nname = "Erzählerin"\nengine = "qwen3"\n'
        'voice = "Ryan"\nlanguage = "de"\nspeed = 1.0\nparagraph_pause = 0.65\nscene_pause = 1.2\n',
        encoding="utf-8",
    )

    customs_file = work_dir / "zollprotokoll_1923.txt"
    customs_file.write_text(
        "## Abschnitt 1: Hafenamt-Zollvermerk – Oktober 1923\n\n"
        "Gegen 22:10 Uhr am Abend des 14. Oktober 1923 meldete der Nachtwächter zwei unbekannte Personen am Osttor von Schuppen 4. "
        "Herbstnebel nahm die Sicht über das Wasser. Als er sie anrief, liefen sie hinüber zum Hafenbecken. "
        "Die Zollplomben an den inneren Lagertüren blieben unversehrt.\n\n"
        "## Vorläufiger Eintrag (vor der Überführung)\n\n"
        "Beamter Hansen öffnete die Kiste noch am Kai und zählte vierzig Bündel unverzollten Rohtabaks.\n\n"
        "## Berichtigter Nachtrag – Zolldienststelle, 15. Oktober 1923\n\n"
        "Berichtigung des vorläufigen Eintrags: Die erstmalige Eröffnung der Kiste erfolgte am 15. Oktober 1923 um 06:10 Uhr in der Zolldienststelle. "
        "Die Zählung von vierzig Bündeln Rohtabak gehört zu dieser Prüfung, nicht zum Kai. Hansen zeichnete die Berichtigung gegen.\n\n"
        "## Grenzen der Zeugenaussagen\n\n"
        "Der Wächter sah zwei Personen Richtung Hafenbecken laufen. Mara sah ein Positionslicht und hörte ein Motorengeräusch. "
        "Keine Auskunftsperson beobachtete das Verladen der Kiste oder erkannte Personen an Bord.\n",
        encoding="utf-8",
    )
    customs_res = research_api.ingest(
        research_proj, customs_file, title="Zollvermerk Schuppen 4 (synthetisch)",
        context={
            "genre": "Fiktiver Zollvermerk", "created_period": "1923", "depicted_period": "Oktober 1923",
            "place": "Hamburger Freihafen", "perspective": "Amtlicher Bericht",
            "provenance_note": "Synthetischer Demonstrationstext ohne historische Belegkraft.",
            "tags": ["Zoll", "Schuppen 4"],
        },
        allow_retention=True,
    )

    weather_file = work_dir / "hafen_wetter_notizen.txt"
    weather_file.write_text(
        "## Wetter und Sichtweite am Kai\n\n"
        "Dichter Herbstnebel schloss die Sicht über das Hafenbecken, bevor das Motorengeräusch erstarb. "
        "Die Kailaterne beleuchtet Schloss und Kiste, lässt das Wasser jedoch im Dunkeln.\n\n"
        "## Kontornotiz: Zwei Einträge zu Karren siebzehn\n\n"
        "Mara trug den Versand um 20:00 Uhr ein. Im Hauptbuch steht Karren siebzehn bereits um 18:40 Uhr als zurückgekehrt – "
        "ohne Empfangsbestätigung und eng an den Rand gequetscht.\n",
        encoding="utf-8",
    )
    weather_res = research_api.ingest(
        research_proj, weather_file, title="Hafen- und Kontornotizen (synthetisch)",
        context={
            "genre": "Fiktive Setting- und Kontornotizen", "place": "Hamburger Freihafen (fiktiv)",
            "provenance_note": "Synthetischer Demonstrationstext; kein historisches Archivdokument.",
            "tags": ["Wetter", "Kontor"],
        },
        allow_retention=True,
    )

    witness_file = work_dir / "waechter_aussage.txt"
    witness_file.write_text(
        "## Aussage am Osttor\n\n" + WATCHMAN_STATEMENT_DE + "\n\n"
        "## Reichweite der Aussage\n\n"
        "Der Wächter nennt nur die Fluchtrichtung zum Hafenbecken. Weder Namen noch ein Einsteigen in die Barkasse sind bezeugt.\n",
        encoding="utf-8",
    )
    witness_res = research_api.ingest(
        research_proj, witness_file, title="Aussage des Nachtwächters (synthetisches Transkript)",
        context={
            "genre": "Fiktives Zeugenprotokoll", "depicted_period": "Oktober 1923",
            "place": "Osttor", "perspective": "Nachtwächter",
            "provenance_note": "Abgeleitet aus dem Dialog in Kapitel 3 (Fragen am Kai).",
            "tags": ["Zeuge", "Transkript"],
        },
        allow_retention=True,
    )

    weighbridge_file = work_dir / "waagemeisterin_schichtliste.txt"
    weighbridge_file.write_text(
        "## 15. Oktober 1923 – Frühschicht Brückenwaage Südkai\n\n"
        "05:50 Uhr – Brückenwaage geöffnet.\n"
        "06:00 Uhr – Morgenglocke zum Schichtwechsel.\n"
        "06:07 Uhr – Erster gewogener Karren (Südhof-Lieferung).\n\n"
        "Wiegeordnung: Erfasst werden nur beladene oder gezogene Fahrzeuge. Einzeln geführte Zugpferde erscheinen nicht im Wiegebuch.\n",
        encoding="utf-8",
    )
    weighbridge_res = research_api.ingest(
        research_proj, weighbridge_file, title="Schichtliste Brückenwaage Südkai (synthetisch)",
        context={
            "genre": "Fiktive Schichtliste", "depicted_period": "15. Oktober 1923",
            "place": "Brückenwaage Südkai",
            "provenance_note": "Arbeitsnotiz für den offenen WIP-Handlungsstrang in Kapitel 7.",
            "tags": ["Brückenwaage", "WIP"],
        },
        allow_retention=True,
    )

    receipt_file = work_dir / "versandschein_17.txt"
    receipt_file.write_text(
        "## Versandschein, 14. Oktober 1923\n\n"
        "Versandnummer siebzehn, um 20:00 Uhr von Mara eingetragen. "
        "Die Zeile für die Empfangsbestätigung ist leer.\n",
        encoding="utf-8",
    )
    receipt_res = research_api.ingest(
        research_proj, receipt_file, title="Versandschein siebzehn (fiktiv)",
        context={"genre": "Fiktiver Versandschein", "provenance_note":
                 "Lesefassung der eigens für die Erzählung gestalteten Requisite."},
        allow_retention=True,
    )

    def retained_passage(source: dict, phrase: str) -> str:
        return next(passage["id"] for passage in source["passages"] if phrase in passage["verbatim"])

    customs_source = research_api.get_source(research_proj, customs_res["source_id"])
    weather_source = research_api.get_source(research_proj, weather_res["source_id"])
    witness_source = research_api.get_source(research_proj, witness_res["source_id"])
    weighbridge_source = research_api.get_source(research_proj, weighbridge_res["source_id"])

    gate_passage = retained_passage(customs_source, "zwei unbekannte Personen am Osttor")
    early_inspection = retained_passage(customs_source, "öffnete die Kiste noch am Kai")
    corrected_inspection = retained_passage(customs_source, "erstmalige Eröffnung der Kiste erfolgte am 15. Oktober")
    witness_limits = retained_passage(customs_source, "Keine Auskunftsperson beobachtete das Verladen")
    weather_passage = retained_passage(weather_source, "Dichter Herbstnebel schloss die Sicht")
    ledger_passage = retained_passage(weather_source, "Im Hauptbuch steht Karren siebzehn")
    watchman_passage = retained_passage(witness_source, "liefen sie hinüber zum Hafenbecken")
    weighbridge_passage = retained_passage(weighbridge_source, "Einzeln geführte Zugpferde erscheinen nicht")

    receipt_passage = retained_passage(
        research_api.get_source(research_proj, receipt_res["source_id"]), "Versandnummer siebzehn",
    )

    dossier_res = research_api.create_dossier(
        research_proj,
        title="Schuppen 4 – Fallakte & Kapitelplan (WIP)",
        body=(
            "Aktives Arbeitsdossier für das fiktive WIP-Buchprojekt *Die Kiste an Schuppen 4* (Hamburger Freihafen, 1923).\n\n"
            "## Kapitelstatus & Manuskriptplanung\n\n"
            "| Kapitel | Titel | Status | Fokus / Offene Prüfung |\n| --- | --- | --- | --- |\n"
            "| 1 | Das Osttor | Rohfassung | Einstiegsrhythmus, Sachcheck Beleuchtung 1923 |\n"
            "| 2 | Das lose Brett | Rohfassung | Stakkato-Takt + Audio-Pause nach dem 1. Satz |\n"
            "| 3 | Fragen am Kai | Rohfassung | Audio-Regie gespeichert; Wiederholung im Dialog prüfen |\n"
            "| 4 | Der Zollvermerk | Rohfassung | Behörden-Passiv & Nominalstil, Sachcheck 1923 |\n"
            "| 5 | Die leere Zeile | Rohfassung | Funktionswort-Satz (42 W.) + ruhige Warteszene |\n"
            "| 6 | Übergabe am Morgen | Rohfassung | Tempusbruch in Analyse-Review zurückgestellt |\n"
            "| 7 | Die Waage am Südkai (Entwurf) | **WIP / Unvollständig** | 96 Wörter; Waagemeisterin-Dialog & Ivo-Strang offen |\n\n"
            "## Zeitleiste des Vorfalls\n\n"
            "| Uhrzeit | Arbeitsstand | Belegstatus |\n| --- | --- | --- |\n"
            "| 14. Okt., 18:40 | Karren siebzehn als zurückgekehrt eingetragen | Empfangsbestätigung fehlt |\n"
            "| 20:00 | Mara trägt Versandschein ein | Kiste nicht gesehen |\n"
            "| 22:10 | Nachtwächter ruft Zoll | Zwei Personen laufen Richtung Becken |\n"
            "| 15. Okt., 06:10 | Zolldienststelle zählt 40 Bündel Tabak | Berichtigter Nachtrag |\n\n"
            "## Belegkette\n\n"
            "```mermaid\nflowchart LR\n  P[Zollvermerk-Passage] --> C[Aussage im Dossier]\n"
            "  C --> Q[Manuskriptstelle]\n  C --> D[Autorenentscheidung]\n```\n\n"
            "## Historische Karte\n\nReferenz um 1900; kein Beleg für den erfundenen Vorfall 1923.\n\n"
            "## Historische Hafenansicht\n\nPhotochrom um 1890–1900; rein atmosphärische Setting-Referenz."
        ),
        tags=[MANUAL_DOSSIER_TAG, "Schuppen 4", "Kapitelplan", "WIP"],
        evidence_ids=[gate_passage, early_inspection, corrected_inspection, ledger_passage],
        geography=json.loads((BASE_DIR / "docs/research/examples/harbour-geography.json").read_text(encoding="utf-8")),
    )
    weather_dossier = research_api.create_dossier(
        research_proj,
        title="Hafen-Setting & Szenenplanung",
        body=(
            "Fiktive Atmosphären-, Sichtlinien- und Rhythmusnotizen für die Überarbeitung.\n\n"
            "## Rhythmus- und Überarbeitungsfragen\n\n"
            "- **Kapitel 2 vs. Kapitel 1:** Trägt der kurze Stakkato-Takt in *Das lose Brett* (5,37 Wörter/Satz) die Handlung?\n"
            "- **Kapitel 5 (Warteszene):** Wirken die drei kurzen *Mara…*-Sätze bewusst ruhig oder eintönig?\n"
            "- **Kapitel 5 (Funktionswort-Satz):** Bleibt das Zögern im 42-Wort-Satz spürbar oder braucht er eine Kürzung?\n\n"
            "## Einführung für Leserinnen und Leser\n\n"
            "Der Hafen dieser Geschichte ist ein fiktiver Schauplatz vor realer historischer Kulisse. "
            "Die Karten und historischen Ansichten geben Atmosphäre, keinen Nachweis der Handlung.\n\n"
            "## Grenzen der Wahrnehmung\n\n"
            "Ein Licht sehen, einen Motor hören und jemanden an Bord steigen sehen sind drei verschiedene Beobachtungen."
        ),
        tags=[MANUAL_DOSSIER_TAG, "Setting", "Szenenplanung"],
        evidence_ids=[weather_passage, witness_limits, watchman_passage],
    )
    weighbridge_dossier = research_api.create_dossier(
        research_proj,
        title="Kapitel 7 (WIP): Straße oder Brückenwaage?",
        body=(
            "## Offene Szenenplanung für Kapitel 7\n\n"
            "Der leere Karren zeigt zur Brückenwaage, aber das Zugpferd fehlt. "
            "Laut Schichtliste ab 05:50 Uhr erscheinen einzeln geführte Pferde nicht im Wiegebuch.\n\n"
            "## Nächste Arbeitsschritte\n\n"
            "- Dialog mit der Waagemeisterin ausschreiben (~350 Wörter).\n"
            "- Klären, ob Ivo bereits in Kapitel 7 einen zweiten blauen Schein vorlegt.\n"
            "- Historisch prüfen, was die Waage 1923 erfasste. Die Schichtliste ist für den Entwurf erfunden."
        ),
        tags=[MANUAL_DOSSIER_TAG, "WIP", "Brückenwaage"],
        evidence_ids=[weighbridge_passage],
    )

    exhibits = research_api.create_dossier(
        research_proj, title="Versandschein und Kontorbuch",
        body=(
            "Zwei fiktive Arbeitsbelege für die Spur um Nummer siebzehn.\n\n"
            "## Versandschein\n\n"
            "Mara hat die Nummer um 20 Uhr eingetragen. Das Feld für den Empfang blieb leer.\n\n"
            "## Kontorbuch\n\n"
            "Die Rückkehr um 18:40 Uhr ist früher vermerkt als der Versand. "
            "Die gemeinsame Nummer klärt weder die Herkunft der Kiste noch, wer den Karren zurückbrachte."
        ),
        tags=[MANUAL_DOSSIER_TAG, "Kontor", "Requisiten"],
        evidence_ids=[receipt_passage, ledger_passage],
    )

    image_resources = {}
    for item, visual_bytes in reviewed_visual_sources():
        dossier_current = research_api.get_dossier(research_proj, dossier_res["dossier_id"])
        caption_title = item["title"]
        credit = item["creator"] or "Library of Congress, Photochrom Print Collection"
        attached = research_api.attach_dossier_image(
            research_proj, dossier_res["dossier_id"], visual_bytes, filename=item["filename"],
            expected_snapshot=dossier_current["snapshot"], expected_revision=dossier_current["revision"],
            allow_retention=True, alt=item["alt"], title=item["title"],
            section="Historische Karte" if item["id"] == "hamburg-free-port-1900" else "Historische Hafenansicht",
            caption=f"{caption_title}. {credit}. Public domain.",
        )
        captured_id = attached["capture"]["source_id"]
        image = next(image for image in attached["images"] if image["source_id"] == captured_id)
        image_resources[image["url"]] = {"media_type": "image/jpeg", "asset_path": "docs/assets/research/" + item["filename"]}

    for filename, section, caption in (
        ("warehouse-4-receipt.png", "Versandschein", "Nummer siebzehn, 20 Uhr; das Empfangsfeld bleibt leer."),
        ("warehouse-4-ledger.png", "Kontorbuch", "Zwei Einträge unter derselben Nummer: 18:40 und 20:00 Uhr."),
    ):
        current = research_api.get_dossier(research_proj, exhibits["dossier_id"])
        attached = research_api.attach_dossier_image(
            research_proj, exhibits["dossier_id"], (RESEARCH_ASSETS / filename).read_bytes(),
            filename=filename, expected_snapshot=current["snapshot"], expected_revision=current["revision"],
            allow_retention=True, title=section, section=section, alt=caption,
            caption=f"{caption} Fiktive Requisite, englisch beschriftet.",
            context={"genre": "Gestaltete Requisite", "provenance_note": "Für die Erzählung erstellt."},
        )
        captured_id = attached["capture"]["source_id"]
        image = next(image for image in attached["images"] if image["source_id"] == captured_id)
        image_resources[image["url"]] = {"media_type": "image/png", "asset_path": "docs/assets/research/" + filename}

    gate_claim = research_api.create_claim(
        research_proj, title="Versuchter Zugang am Osttor von Schuppen 4",
        statement="Der Zollvermerk meldet am 14. Oktober 1923 gegen 22:10 Uhr einen versuchten Zugang am Osttor; Werkzeug und Täter bleiben ungeklärt.",
        confidence="evidenced", time_period="1923-10-14", place="Schuppen 4, Osttor",
        actors=["Nachtwächter", "Mara"], dossier_id=dossier_res["dossier_id"],
    )
    research_api.link_evidence(
        research_proj, claim_id=gate_claim["claim_id"], passage_id=gate_passage,
        relation="supports", rationale="Stützt Zeit und Ort des gemeldeten Vorfalls im fiktiven Protokoll.",
    )
    inspection_claim = research_api.create_claim(
        research_proj, title="Erstmalige Öffnung erst auf der Zolldienststelle",
        statement="Der berichtigte Nachtrag verlegt die Öffnung der Kiste vom Kai auf 06:10 Uhr in der Zolldienststelle (40 Bündel Rohtabak).",
        confidence="evidenced", time_period="1923-10-15", place="Zolldienststelle",
        actors=["Hansen"], dossier_id=dossier_res["dossier_id"],
    )
    research_api.link_evidence(
        research_proj, claim_id=inspection_claim["claim_id"], passage_id=corrected_inspection,
        relation="supports", rationale="Unterzeichneter Nachtrag berichtigt den vorläufigen Kai-Eintrag.",
    )
    research_api.link_evidence(
        research_proj, claim_id=inspection_claim["claim_id"], passage_id=early_inspection,
        relation="contradicts", rationale="Vorläufiger Eintrag wird als widersprechende Vorfassung bewahrt.",
    )
    ledger_claim = research_api.create_claim(
        research_proj, title="Zwei Einträge zu Karren siebzehn ohne Empfangsbestätigung",
        statement="Das Hauptbuch verzeichnet eine Rückkehr um 18:40 Uhr und Maras Versand um 20:00 Uhr unter derselben Nummer ohne Unterschrift.",
        confidence="evidenced", time_period="1923-10-14", place="Kontor Schuppen 4",
        actors=["Mara", "Vorarbeiter", "Hansen"], dossier_id=exhibits["dossier_id"],
    )
    research_api.link_evidence(
        research_proj, claim_id=ledger_claim["claim_id"], passage_id=ledger_passage,
        relation="supports", rationale="Dokumentiert die zeitliche Überschneidung im fiktiven Hauptbuch.",
    )
    witness_claim = research_api.create_claim(
        research_proj, title="Fluchtrichtung zum Hafenbecken ohne bezeugtes Einsteigen",
        statement="Der Nachtwächter beobachtet zwei Personen Richtung Hafenbecken; ein Einsteigen in die Barkasse ist nicht belegt.",
        confidence="evidenced", time_period="1923-10-14", place="Osttor und Hafenbecken",
        actors=["Nachtwächter", "Mara"], dossier_id=weather_dossier["dossier_id"],
    )
    research_api.link_evidence(
        research_proj, claim_id=witness_claim["claim_id"], passage_id=watchman_passage,
        relation="supports", rationale="Belegt die beobachtete Richtung.",
    )
    research_api.link_evidence(
        research_proj, claim_id=witness_claim["claim_id"], passage_id=witness_limits,
        relation="qualifies", rationale="Grenzt die Beobachtung gegen bloße Vermutungen ab.",
    )

    receipt_claim = research_api.create_claim(
        research_proj, title="Versandschein siebzehn ohne Empfangsbestätigung",
        statement="Der fiktive Schein hält Maras Eintrag von 20 Uhr fest. Wer die Sendung erhielt, geht daraus nicht hervor.",
        confidence="evidenced", dossier_id=exhibits["dossier_id"],
    )
    research_api.link_evidence(
        research_proj, claim_id=receipt_claim["claim_id"], passage_id=receipt_passage,
        relation="supports", rationale="Die Lesefassung hält Nummer, Eintragszeit und leere Empfangszeile fest.",
    )
    weighbridge_claim = research_api.create_claim(
        research_proj, title="Einzeln geführte Pferde fehlen im Wiegebuch der Erzählung",
        statement="Laut fiktiver Schichtliste erfasst die Waage Fahrzeuge. Der Weg des Fuhrmanns bleibt offen.",
        confidence="evidenced", dossier_id=weighbridge_dossier["dossier_id"],
    )
    research_api.link_evidence(
        research_proj, claim_id=weighbridge_claim["claim_id"], passage_id=weighbridge_passage,
        relation="supports", rationale="Arbeitsregel für die Szene; historischer Sachcheck bleibt offen.",
    )

    manuscript = research_proj / DEMOS["de"].project_manuscript
    manuscript.write_bytes(manuscript_bytes)
    manuscript_hash = sha256(manuscript_bytes).hexdigest()

    # 3 native audio/teleprompter stage-direction cues (schema v4 with reader_note)
    direction = direction_state(research_proj, manuscript)
    for chapter_num, snippet, payload in (
        (
            2, "Ein Brett gab nach.",
            {"instructions": "Knapp, getrieben, ohne Hektik; jeden kurzen Satz klar absetzen.",
             "pause_after": 0.6,
             "reader_note": "Beim Lautlesen prüfen, ob der Stakkato-Auftakt trägt oder abgehackt wirkt."},
        ),
        (
            3, "Als ich sie anrief, liefen sie hinüber zum Hafenbecken.",
            {"instructions": "Sachlich, trocken, ohne Dramatisierung; Aussage schlicht enden lassen.",
             "pause_after": 0.8,
             "reader_note": "Kontrast zu Maras atemloser Antwort im übernächsten Absatz."},
        ),
        (
            5, "Mara wartete an der Tür.",
            {"instructions": "Ruhig, gleichmäßig, gedämpft; zwischen den drei Mara-Sätzen leichten Atem lassen.",
             "pause_before": 0.5, "pause_after": 1.0,
             "reader_note": "Prüfen, ob die Wiederholung hörbar Stillstand erzeugt."},
        ),
    ):
        passage = next(
            item for item in direction["passages"]
            if item["chapter"] == chapter_num and snippet in item["text"]
        )
        save_direction(
            research_proj, manuscript, {"anchor": passage["anchor"], **payload},
            expected_source_sha256=direction["source_sha256"],
            expected_settings_sha256=direction["settings_sha256"],
            expected_direction_sha256=direction["direction_sha256"],
        )
        direction = direction_state(research_proj, manuscript)

    for claim, query, note in (
        (gate_claim, "Jemand hatte sich am Osttor von Schuppen 4 zu schaffen gemacht.",
         "Der spätere Zollvermerk hält den Versuch am Osttor fest; wer dort war, bleibt offen."),
        (receipt_claim, "nicht gegengezeichnete Versandschein vom Abend",
         "Die leere Empfangszeile ist schon beim ersten Auftreten des Scheins wichtig."),
        (receipt_claim, "Darunter schimmerte eine ältere Zahl durch: siebzehn.",
         "Dieselbe Nummer steht auf dem Schein. Ob das Brett zur Sendung gehört, bleibt offen."),
        (witness_claim, "Als ich sie anrief, liefen sie hinüber zum Hafenbecken.",
         "Der Wächter bezeugt die Richtung bis zum Hafenbecken."),
        (witness_claim, "Ich konnte die Lampe erkennen, aber ich sah niemanden an Bord.",
         "Maras Aussage ergänzt das Protokoll um ihre eigene Beobachtungsgrenze."),
        (witness_claim, "eine Besteigung des gemeldeten Fahrzeugs",
         "Der Zollvermerk übernimmt die Grenzen beider Aussagen."),
        (inspection_claim, "Die erstmalige Eröffnung der Kiste erfolgte am 15. Oktober 1923 um sechs Uhr zehn",
         "Der Nachtrag korrigiert die vorläufige Fassung: Erst auf der Dienststelle wird geöffnet."),
        (receipt_claim, "Die Zeile für die Empfangsbestätigung war leer.",
         "Hier lässt sich die fehlende Unterschrift am Versandschein selbst nachvollziehen."),
        (receipt_claim, "Mit dem Schein konnte sie belegen, welche Zahl sie um acht Uhr eingetragen hatte.",
         "Die Requisite begrenzt, was Mara mit ihrem Eintrag belegen kann."),
        (ledger_claim, "Karren siebzehn: zurückgekehrt, achtzehn Uhr vierzig.",
         "Im Kontorbuch steht die Rückkehr zeitlich vor dem Versand."),
        (receipt_claim, "Die Empfangszeile blieb leer.",
         "Mara unterschreibt ihre eigene Beobachtung im Notizbuch; das Empfangsfeld bleibt frei."),
        (weighbridge_claim, "Wenn er ohne Karren weiter ist, taucht er in keinem Wiegebuch auf.",
         "Hansens Schluss folgt der fiktiven Schichtliste. Die tatsächliche Praxis von 1923 ist ein offener Sachcheck."),
    ):
        anchor = research_api.resolve_manuscript_anchor(research_proj, manuscript, query=query)
        research_api.link_manuscript_claim(
            research_proj, manuscript, claim["claim_id"], claim_revision=1,
            selection={key: anchor[key] for key in ("start_line", "end_line", "paragraph_sha256", "start", "end", "quote")},
            expected_project_id=anchor["project_id"], expected_snapshot=anchor["snapshot"],
            expected_source_sha256=manuscript_hash, allow_retention=True,
            note=note,
        )

    research_api.record_decision(
        research_proj, title="Kiste erst auf der Zolldienststelle öffnen",
        rationale="Der berichtigte Nachtrag verlegt die Öffnung auf den Morgen; der widersprechende Vorentwurf bleibt im Archiv sichtbar.",
        claim_id=inspection_claim["claim_id"], dossier_ids=[dossier_res["dossier_id"]],
        impact_on_plot="Die Kiste bleibt in den Kaiszenen geschlossen; der Tabak wird erst im Zollvermerk offengelegt.",
    )
    research_api.record_decision(
        research_proj, title="Mara lässt die Empfangszeile offen",
        rationale="Ihr Schein belegt ihren eigenen Eintrag. Für eine beobachtete Ankunft fehlt ihr die Grundlage.",
        claim_id=receipt_claim["claim_id"], dossier_ids=[dossier_res["dossier_id"], exhibits["dossier_id"]],
        impact_on_plot="Mara unterschreibt ihren eigenen Vermerk und übergibt beide Blätter an Hansen.",
    )

    current_case = research_api.get_dossier(research_proj, dossier_res["dossier_id"])
    current_exhibits = research_api.get_dossier(research_proj, exhibits["dossier_id"])
    prepare_project_settings(research_proj, {
        "site_publications": {"readers": {
            "title": "Schuppen 4 – Begleitheft für Leserinnen und Leser",
            "introduction": "Wähle dein zuletzt gelesenes Kapitel, um passende Hintergrundnotizen freizuschalten.",
            "entries": [
                {"dossier_id": weather_dossier["dossier_id"], "revision": 1, "section": "Einführung für Leserinnen und Leser", "title": "Der Hafen rund um die Geschichte", "reveal_after_chapter": 0},
                {"dossier_id": dossier_res["dossier_id"], "revision": current_case["revision"], "section": "Historische Karte", "title": "Eine Karte aus einer anderen Zeit", "reveal_after_chapter": 0},
                {"dossier_id": weather_dossier["dossier_id"], "revision": 1, "section": "Grenzen der Wahrnehmung", "title": "Was Zeugen tatsächlich sehen", "reveal_after_chapter": 3},
                {"dossier_id": exhibits["dossier_id"], "revision": current_exhibits["revision"], "section": "Versandschein", "title": "Die leere Empfangszeile", "reveal_after_chapter": 5},
                {"dossier_id": exhibits["dossier_id"], "revision": current_exhibits["revision"], "section": "Kontorbuch", "title": "Zwei Einträge unter derselben Nummer", "reveal_after_chapter": 6},
                {"dossier_id": weighbridge_dossier["dossier_id"], "revision": 1, "section": "Offene Szenenplanung für Kapitel 7", "title": "Ausblick: Straße oder Brückenwaage?", "reveal_after_chapter": 6},
            ],
        }},
        "dossier_collections": {
            "case_records": {
                "name": "Fallakte & Planung",
                "dossier_ids": [dossier_res["dossier_id"], exhibits["dossier_id"], weighbridge_dossier["dossier_id"]],
            },
            "setting": {
                "name": "Atmosphäre & Rhythmus",
                "dossier_ids": [weather_dossier["dossier_id"]],
            },
        },
        "register_profiles": {
            "hafen_ermittlung": {"asl": [12.0, 22.0], "dialog_pct": [35.0, 65.0]},
            "kai_aktion": {"asl": [5.0, 12.0], "staccato_pct": [35.0, 80.0]},
            "behoerden_protokoll": {"passive_density": [20.0, 70.0]},
        },
        "chapter_registers": {
            "1": "hafen_ermittlung",
            "2": "kai_aktion",
            "3": "hafen_ermittlung",
            "4": "behoerden_protokoll",
        },
    }).commit()
    # Record 1 native analysis-review tense decision on Ch 6's planted tense slip
    # after final project settings commit so analysis_sha256 stays fresh.
    review = review_analysis(research_proj, manuscript=manuscript, language="de")
    ch6_obs = next(
        (obs for obs in review["observations"] if obs.get("chapter") == 6),
        review["observations"][0] if review["observations"] else None,
    )
    if ch6_obs is not None:
        record_analysis_review(
            research_proj, ch6_obs["id"], "later",
            expected_source_sha256=review["source_sha256"],
            expected_analysis_sha256=review["analysis_sha256"],
            expected_review_sha256=review["review_sha256"],
            manuscript=manuscript, language="de",
        )
    research_api.reindex(research_proj)
    return {
        "project": research_proj,
        "image_resources": image_resources,
        "primary_claim_id": gate_claim["claim_id"],
        "character_evidence_id": witness_limits,
    }


def _populate_localized(work_dir: Path, demo: PublicDemo) -> dict:
    """Build the same native manuscript, source and claim relationship for each edition."""
    from lixity.research import api
    from lixity.research.dossier_analysis import MANUAL_DOSSIER_TAG

    content = localized_demo_copy(demo.language)
    sample = BASE_DIR / demo.manuscript
    project = work_dir / "warehouse-4"
    manuscript = project / demo.project_manuscript
    draft = sample.read_bytes()
    title = manuscript_title(draft.decode("utf-8"))
    api.init(project, title=title, language=demo.language)
    manuscript.write_bytes(draft)
    (project / "lixity.toml").write_text(
        f"title = {json.dumps(title, ensure_ascii=False)}\n"
        f"manuscript = {json.dumps(manuscript.name)}\n"
        f"language = {json.dumps(demo.language)}\n"
        "\n[characters.Mara]\n\n[characters.Ivo]\n\n[characters.Hansen]\n",
        encoding="utf-8",
    )

    record = work_dir / "source.txt"
    record.write_text(content["source_body"] + "\n", encoding="utf-8")
    source = api.ingest(project, record, title=content["source_title"], allow_retention=True)
    passages = api.get_source(project, source["source_id"])["passages"]
    evidence = [passage["id"] for passage in passages]
    if not evidence:
        raise ValueError(f"The localized demo source has no retained evidence: {demo.language}")
    dossier = api.create_dossier(
        project, title=content["research_title"], body=content["research_body"],
        tags=[MANUAL_DOSSIER_TAG], evidence_ids=evidence,
    )
    current = api.get_dossier(project, dossier["dossier_id"])
    harbour, image = next(
        (item, data) for item, data in reviewed_visual_sources()
        if item["id"] == "hamburg-harbour-1890-1900"
    )
    api.attach_dossier_image(
        project, dossier["dossier_id"], image, filename=harbour["filename"],
        expected_snapshot=current["snapshot"], expected_revision=current["revision"],
        allow_retention=True, alt=content["harbour_alt"], title=harbour["title"],
        caption=content["harbour_context"],
        context={
            "genre": harbour["genre"], "created_period": harbour["created_period"],
            "place": harbour["place"], "origin_url": harbour["source_url"],
            "provenance_note": f'{harbour["credit"]}\n{harbour["rights"]}',
        },
    )
    claim = api.create_claim(
        project, title=content["claim"], statement=content["claim"],
        confidence="evidenced", dossier_id=dossier["dossier_id"],
    )
    for passage_id in evidence:
        api.link_evidence(project, claim_id=claim["claim_id"], passage_id=passage_id, relation="supports")
    api.save_dossier_collection(project, "warehouse-4", name=content["collection"],
                                dossier_ids=[dossier["dossier_id"]])
    anchor = api.resolve_manuscript_anchor(project, manuscript, query=content["anchor"])
    api.link_manuscript_claim(
        project, manuscript, claim["claim_id"], claim_revision=1,
        selection={key: anchor[key] for key in ("start_line", "end_line", "paragraph_sha256", "start", "end", "quote")},
        expected_project_id=anchor["project_id"], expected_snapshot=anchor["snapshot"],
        expected_source_sha256=sha256(draft).hexdigest(), allow_retention=True,
    )
    api.reindex(project)
    return {"project": project, "primary_claim_id": claim["claim_id"]}


def create_example_project(destination: Path, *, language: str = "en") -> dict:
    """Create a new ordinary project; never overwrite an existing destination."""
    if language not in DEMOS:
        raise ValueError(f"Unsupported example language: {language}")
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Example destination already exists: {destination}")
    with TemporaryDirectory(prefix="lixity-example-project-") as directory:
        # Temporary roots may use macOS /var aliases or Windows short names.
        work_dir = Path(directory).resolve()
        builder = {"en": _populate, "de": _populate_de}.get(language)
        result = builder(work_dir) if builder else _populate_localized(work_dir, DEMOS[language])
        shutil.copytree(result["project"], destination)
    return {**result, "project": destination}


def save_example_character_dossier(project: Path, evidence_id: str, *, language: str = "en") -> tuple[str, int]:
    """Prepare the same reviewed Warehouse 4 dossier for the video and PDF."""
    from lixity.research import api
    from lixity.research.character_evidence import character_dossier_text
    from lixity.research.dossier_analysis import prepare_character_analysis
    from lixity.research.dossiers import read_dossier_manuscript

    manuscript_name = DEMOS[language].project_manuscript
    manuscript = project / manuscript_name
    drafts = api.manuscript_dossier_drafts(project, manuscript, kind="character")
    mara = next(draft for draft in drafts["drafts"] if draft["evidence_hints"]["character"] == "Mara")
    dossier = api.create_dossier_from_manuscript(
        project, manuscript, draft_id=mara["id"], preview_sha256=mara["preview_sha256"],
        expected_project_id=drafts["project_id"],
    )
    text, source_sha256, settings = read_dossier_manuscript(manuscript, project)
    analysis = character_dossier_text(text, source_sha256, character="Mara", language=language, settings=settings)
    body = prepare_character_analysis(mara["body"], analysis["body"], language)
    identifier = dossier["dossier_id"]
    reason = (
        "Figurenpassagen prüfen und zugehörige Zeugenaussage verknüpfen."
        if language == "de"
        else "Review the character passages and retain the related witness statement."
    )
    revision = api.revise_record(
        project, "dossier", identifier, expected_revision=1, change_kind="correction",
        reason=reason,
        changes={"body": body, "evidence_ids": [evidence_id]},
    )
    return identifier, int(revision["record"]["revision"])


def save_example_scene_dossier(project: Path, *, language: str = "en") -> None:
    from lixity.research import api

    manuscript_name = DEMOS[language].project_manuscript
    manuscript = project / manuscript_name
    drafts = api.manuscript_dossier_drafts(project, manuscript, kind="scene")
    final_scene = next(draft for draft in drafts["drafts"] if draft["id"] == "scene:6:1")
    api.create_dossier_from_manuscript(
        project, manuscript, draft_id=final_scene["id"], preview_sha256=final_scene["preview_sha256"],
        expected_project_id=drafts["project_id"],
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True,
                        help="New project directory; existing destinations are refused")
    parser.add_argument("--language", choices=tuple(DEMOS), default="en",
                        help="Example project language")
    parser.add_argument("--backup", action="store_true", help="Build the packaged project backup")
    options = parser.parse_args()
    language = options.language
    demo = DEMOS[language]
    manuscript_name = demo.project_manuscript
    if options.backup:
        from lixity.project_backup import backup

        with TemporaryDirectory(prefix="lixity-example-backup-") as directory:
            example = create_example_project(Path(directory).resolve() / "project", language=language)
            project = example["project"]
            if demo.publication_modes:
                save_example_character_dossier(project, example["character_evidence_id"], language=language)
                save_example_scene_dossier(project, language=language)
            backup(project, options.output, manuscript=manuscript_name, settings=["lixity.toml"])
        return 0
    result = create_example_project(options.output, language=options.language)
    print(f"Created editable example project ({options.language}): {result['project']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
