"""Reader publications omit unselected archive data before HTML/media assembly."""

import json
import re
from urllib.parse import unquote

import pytest

from lixity.config import prepare_project_settings
from lixity.research import api
from lixity.research.dossier_analysis import mark_character_analysis
from lixity.research.repository import ResearchError
from lixity.site_export import prepare_site
from tests.media_fixtures import png
from tests.site_export_support import file_bytes, response, site_data

pytestmark = pytest.mark.portability


@pytest.fixture
def publication_project(tmp_path):
    root = tmp_path / 'project'
    root.mkdir()
    (root / 'private-filename.md').write_text('# PRIVATE_FRONT_MATTER\n\n## EARLY_CHAPTER_TITLE\n\nEARLY_NOVEL_PROSE opens the gate.\n'
        '<!-- lixity:marker id="x" kind="todo" note="PRIVATE_MARKER_NOTE" -->\n\n'
        '## MIDDLE_CHAPTER_TITLE\n\nMIDDLE_NOVEL_PROSE closes the window.\n\n## LATE_CHAPTER_TITLE\n\nLATE_NOVEL_SENTINEL ends the story.\n\n'
        '## Anmerkungen und Literaturverzeichnis\n\nPRIVATE_APPENDIX_NOTE\n')
    (root / 'lixity.toml').write_text('manuscript = "private-filename.md"\nlanguage = "en"\n')
    api.init(root, title='PRIVATE_ARCHIVE_TITLE')
    source = tmp_path / 'source.txt'
    source.write_text('APPROVED_CITATION_QUOTE records the open gate.\n\nUNSELECTED_SOURCE_PASSAGE\n')
    captured = api.ingest(root, source, title='Approved register', allow_retention=True,
                          context={'provenance_note': 'PRIVATE_SOURCE_CONTEXT'})
    passage = api.get_source(root, captured['source_id'])['passages'][0]
    dossier = api.create_dossier(root, 'PRIVATE_ORIGINAL_DOSSIER_TITLE',
        '## Earlier\n\nAPPROVED_PUBLIC_BODY explains the place.\n\n### Detail\n\nAPPROVED_NESTED_DETAIL\n\n'
        '```text\n## Not a heading\nAPPROVED_CODE\n```\n\n## Later\n\nLATE_DOSSIER_SENTINEL\n',
        evidence_ids=[passage['id']])['dossier_id']
    attached = api.attach_dossier_image(root, dossier, png(), filename='selected.png', section='Earlier',
        alt='APPROVED_IMAGE_ALT', allow_retention=True,
        expected_snapshot=api.get_record(root, 'dossier', dossier)['snapshot'], expected_revision=1)
    claim = api.create_claim(root, title='PRIVATE_CLAIM_TITLE', statement='PRIVATE_CLAIM_STATEMENT', dossier_id=dossier)['claim_id']
    api.record_decision(root, title='PRIVATE_DECISION_TITLE', rationale='PRIVATE_DECISION_RATIONALE', claim_id=claim)
    late_image = api.ingest_image(root, png(), filename='PRIVATE_LATE_IMAGE_FILENAME.png', title='PRIVATE_LATE_IMAGE_TITLE', allow_retention=True)
    late = api.create_dossier(root, 'LATE_ENTRY_TITLE', 'LATE_ENTRY_BODY')['dossier_id']
    profiles = {'readers': {'title': 'Reader companion', 'introduction': 'APPROVED_INTRODUCTION', 'entries': [
        {'dossier_id': dossier, 'revision': 2, 'section': 'Earlier', 'title': 'Public location', 'reveal_after_chapter': 0},
        {'dossier_id': late, 'title': 'LATE_OVERRIDE_TITLE', 'reveal_after_chapter': 3},
    ]}}
    prepare_project_settings(root, {'site_publications': profiles}).commit()
    return root, profiles, dossier, captured, attached, late_image


def test_standalone_companion_contains_only_curated_content_and_no_manuscript_or_archive(publication_project):
    root, _profiles, _dossier, _source, _image, _late_image = publication_project
    before = file_bytes(root)
    bundle = prepare_site(root, mode='companion', publication_profile='readers', max_chapter=1)
    assert file_bytes(root) == before
    data = site_data(bundle)
    assert b'href="https://github.com/mfahsold/lixity/blob/main/LICENSE"' in bundle.files['index.html']
    assert data['responses'] == {} and data['resources'] == {}
    publication = data['publication']
    assert publication['profile'] == 'readers'
    assert publication['mode'] == 'companion'
    assert publication['max_chapter'] == 1
    assert publication['chapters'] == [{'number': 1}]
    assert publication['entries'][0]['title'] == 'Public location'
    assert publication['entries'][0]['revision'] == 2
    assert publication['entries'][0]['citations'] == []
    assert publication['entries'][0]['geography'] is None
    assert 'APPROVED_NESTED_DETAIL' in publication['entries'][0]['body']
    assert 'APPROVED_CODE' in publication['entries'][0]['body']
    public = b'\n'.join(bundle.files.values())
    for sentinel in ('EARLY_NOVEL_PROSE', 'MIDDLE_NOVEL_PROSE', 'LATE_NOVEL_SENTINEL', 'EARLY_CHAPTER_TITLE', 'MIDDLE_CHAPTER_TITLE',
                     'LATE_CHAPTER_TITLE', 'PRIVATE_FRONT_MATTER', 'PRIVATE_APPENDIX_NOTE', 'PRIVATE_MARKER_NOTE',
                     'PRIVATE_ORIGINAL_DOSSIER_TITLE', 'LATE_DOSSIER_SENTINEL', 'LATE_ENTRY_BODY', 'LATE_OVERRIDE_TITLE',
                     'PRIVATE_CLAIM_TITLE', 'PRIVATE_CLAIM_STATEMENT', 'PRIVATE_DECISION_RATIONALE',
                     'APPROVED_CITATION_QUOTE', 'UNSELECTED_SOURCE_PASSAGE', 'PRIVATE_SOURCE_CONTEXT',
                     'PRIVATE_LATE_IMAGE_TITLE', 'private-filename.md'):
        assert sentinel.encode() not in public, sentinel
    assert bundle.files['index.html'].count(b'<main ') == 1
    assert b'<main class="publication-context panel" id="publication-context"' in bundle.files['index.html']
    assert bundle.manifest['mode'] == 'companion'
    assert bundle.manifest['analysis'] is None
    assert bundle.manifest['capabilities']['analysis'] is False
    assert bundle.manifest['research']['included'] is False
    assert not any(name.startswith('assets/sources/') for name in bundle.files)


@pytest.mark.parametrize('mode', ('reader', 'companion'))
def test_curated_publications_do_not_spend_an_unexported_archive_history_budget(publication_project, monkeypatch, mode):
    import lixity.site_export as module

    root, *_ = publication_project
    before = file_bytes(root)
    monkeypatch.setattr(module, 'MAX_SITE_REVISIONS', 1)

    bundle = module.prepare_site(root, mode=mode, publication_profile='readers', max_chapter=1)

    assert file_bytes(root) == before
    assert bundle.manifest['research'] == {'included': False, 'snapshot': None, 'revision_count': 0}
    assert site_data(bundle)['publication']['entries'][0]['revision'] == 2
    assert b'LATE_ENTRY_BODY' not in bundle.files['index.html']


@pytest.mark.parametrize('mode', ('review', 'reader', 'companion'))
def test_all_research_reading_modes_keep_the_aggregate_record_input_limit(publication_project, monkeypatch, mode):
    import lixity.site_export as module
    from lixity.research.repository import Repository

    root, *_ = publication_project
    repository = Repository(root)
    total = sum(repository.record_path(entry).stat().st_size for entry in repository.snapshot().manifest.entries)
    before = file_bytes(root)
    monkeypatch.setattr(module, 'MAX_SITE_DATA_BYTES', total - 1)
    options = {'include_research': True} if mode == 'review' else {'publication_profile': 'readers'}

    with pytest.raises(module.SiteExportLimitError) as caught:
        module.prepare_site(root, mode=mode, **options)
    assert caught.value.diagnostic['limit'] == 'research_record_bytes'
    assert caught.value.diagnostic['overflow_bytes'] == 1
    assert file_bytes(root) == before


def test_manuscript_only_reader_never_loads_research_and_omits_later_chapters(publication_project, monkeypatch):
    import lixity.site_export as module

    root, *_ = publication_project
    before = file_bytes(root)

    def unexpected_snapshot(*args, **kwargs):
        pytest.fail("Manuscript-only reading must not open the research snapshot")

    monkeypatch.setattr(module, "_snapshot", unexpected_snapshot)
    bundle = prepare_site(root, mode="reader", max_chapter=1)
    publication = site_data(bundle)["publication"]
    assert publication["profile"] is None
    assert "project_id" not in publication
    assert publication["entries"] == []
    assert bundle.manifest["publication"]["max_chapter"] == 1
    assert b"EARLY_NOVEL_PROSE" in bundle.files["index.html"]
    for hidden in (b"MIDDLE_NOVEL_PROSE", b"PRIVATE_MARKER_NOTE", b"APPROVED_PUBLIC_BODY"):
        assert hidden not in bundle.files["index.html"]
    assert file_bytes(root) == before


def test_reader_cap_removes_later_prose_and_diagnostics_before_rendering(publication_project):
    root, *_ = publication_project
    bundle = prepare_site(root, mode='reader', publication_profile='readers', max_chapter=1)
    page = bundle.files['index.html'].decode()
    assert 'href="https://github.com/mfahsold/lixity/blob/main/LICENSE"' in page
    assert 'EARLY_NOVEL_PROSE' in page and 'EARLY_CHAPTER_TITLE' in page
    for sentinel in ('MIDDLE_NOVEL_PROSE', 'LATE_NOVEL_SENTINEL', 'PRIVATE_MARKER_NOTE', 'PRIVATE_APPENDIX_NOTE', 'LATE_ENTRY_BODY'):
        assert sentinel not in page
    assert 'data-paragraph-evidence=' not in page
    for private_control in ('analysis-overview', 'analysis-outline-document', 'workbench-overview-open'):
        assert f'id="{private_control}"' not in page
    publication = site_data(bundle)['publication']
    assert 'EARLY_NOVEL_PROSE' not in json.dumps(publication)


def test_cap_zero_has_only_prechapter_entries_and_no_novel(publication_project):
    root, *_ = publication_project
    bundle = prepare_site(root, mode='reader', publication_profile='readers', max_chapter=0)
    assert site_data(bundle)['publication']['chapters'] == []
    assert b'EARLY_NOVEL_PROSE' not in bundle.files['index.html']
    assert 'APPROVED_PUBLIC_BODY' in site_data(bundle)['publication']['entries'][0]['body']


def test_full_dossier_reading_projection_in_all_website_modes(publication_project):
    root, profiles, *_ = publication_project
    quote = "Mira closed the garden gate."
    analysis = mark_character_analysis(f"## Manuscript evidence\n\n> {quote}")
    raw = f"## Author notes\n\nCheck the gate motif.\n\n{analysis}\n\n{analysis}"
    dossier = api.create_dossier(root, "Character: Mira", raw, tags=["manuscript-draft", "character"])["dossier_id"]
    profiles['readers']['entries'] = [
        {"dossier_id": dossier, "revision": 1},
        {"dossier_id": dossier, "revision": 1, "section": "Author notes"},
    ]
    prepare_project_settings(root, {'site_publications': profiles}).commit()

    review = site_data(prepare_site(root, mode="review", include_research=True))
    current = response(review, "dossiers", id=dossier)
    pinned = response(review, "record", kind="dossier", id=dossier, revision=1)
    assert current["body"] == pinned["record"]["body"] == raw
    assert current["display_body"] == pinned["display_body"]
    assert current["display_body"].count(quote) == 1

    for mode in ("reader", "companion"):
        publication = site_data(prepare_site(root, mode=mode, publication_profile="readers"))["publication"]
        full, section = publication["entries"]
        assert full["body"] == current["display_body"]
        assert section["body"].strip() == "Check the gate motif."


def test_current_selection_resolves_once_and_reveals_only_selected_version(publication_project):
    root, profiles, dossier, *_ = publication_project
    profiles['readers']['entries'][0]['revision'] = None
    prepare_project_settings(root, {'site_publications': profiles}).commit()
    api.revise_record(root, 'dossier', dossier, changes={'body': '## Earlier\n\nCURRENT_APPROVED_VERSION\n\n## Later\n\nLATE_UNSELECTED_VERSION'},
        expected_revision=2, change_kind='correction', reason='PRIVATE_REVISION_REASON')
    bundle = prepare_site(root, mode='companion', publication_profile='readers', max_chapter=1)
    entry = site_data(bundle)['publication']['entries'][0]
    assert entry['revision'] == 3 and entry['body'].strip() == 'CURRENT_APPROVED_VERSION'
    assert b'PRIVATE_REVISION_REASON' not in b'\n'.join(bundle.files.values())


def test_selected_sources_and_images_require_optin_and_never_expand_to_archive(publication_project):
    root, profiles, _dossier, source, image, late_image = publication_project
    profiles['readers']['entries'][0]['include_citations'] = True
    prepare_project_settings(root, {'site_publications': profiles}).commit()
    excerpt = prepare_site(root, mode='companion', publication_profile='readers', max_chapter=1)
    entry = site_data(excerpt)['publication']['entries'][0]
    assert [cite['verbatim'] for cite in entry['citations']] == ['APPROVED_CITATION_QUOTE records the open gate.']
    assert site_data(excerpt)['resources'] == {}
    bundle = prepare_site(root, mode='companion', publication_profile='readers', max_chapter=1, include_source_files=True)
    data = site_data(bundle)
    assert data['responses'] == {}
    keys = unquote('\n'.join(data['resources']))
    assert source['source_id'] in keys
    assert image['images'][0]['source_id'] in keys
    assert late_image['source_id'] not in keys
    serialized = json.dumps(data)
    assert 'UNSELECTED_SOURCE_PASSAGE' not in serialized
    assert 'PRIVATE_SOURCE_CONTEXT' not in serialized
    assert len([path for path in bundle.files if path.endswith('.png')]) == 1


@pytest.mark.parametrize('changes', [
    {'max_chapter': 4}, {'max_chapter': True}, {'publication_profile': 'unknown'},
    {'include_research': True},
])
def test_invalid_publication_selection_fails_closed(publication_project, changes):
    root, *_ = publication_project
    with pytest.raises((ResearchError, ValueError)):
        prepare_site(root, **{'mode': 'companion', 'publication_profile': 'readers', **changes})


def test_ambiguous_sections_fail_instead_of_exporting_wrong_text(publication_project):
    root, profiles, dossier, *_ = publication_project
    api.revise_record(root, 'dossier', dossier, changes={'body': '## Earlier\n\nOne.\n\n## Earlier\n\nTwo.'},
        expected_revision=2, change_kind='correction', reason='Synthetic ambiguity')
    profiles['readers']['entries'][0]['revision'] = None
    prepare_project_settings(root, {'site_publications': profiles}).commit()
    with pytest.raises(ResearchError, match='ambiguous'):
        prepare_site(root, mode='companion', publication_profile='readers', max_chapter=1)


def test_curated_modes_never_run_analysis_or_internal_archive_serializers(publication_project, monkeypatch):
    import lixity.site_export as module

    root, *_ = publication_project
    def forbidden(*args, **kwargs):
        pytest.fail('Reader publications must not build internal analysis/archive payloads')
    monkeypatch.setattr(module, 'analyze_document', forbidden)
    monkeypatch.setattr(module, '_research', forbidden)
    monkeypatch.setattr(api, '_project_overview', forbidden)
    monkeypatch.setattr(api, '_get_dossier', forbidden)
    for mode in ('reader', 'companion'):
        bundle = prepare_site(root, mode=mode, publication_profile='readers', max_chapter=1)
        assert site_data(bundle)['responses'] == {}


def test_later_entries_are_excluded_before_reference_resolution(publication_project):
    root, profiles, *_ = publication_project
    profiles['readers']['entries'][1]['dossier_id'] = 'urn:uuid:00000000-0000-4000-8000-000000000099'
    prepare_project_settings(root, {'site_publications': profiles}).commit()
    assert len(site_data(prepare_site(root, mode='companion', publication_profile='readers', max_chapter=1))['publication']['entries']) == 1
    with pytest.raises(ResearchError):
        prepare_site(root, mode='companion', publication_profile='readers', max_chapter=3)


def test_withdrawn_selection_fails_instead_of_publishing_historical_private_notes(publication_project):
    root, _profiles, dossier, *_ = publication_project
    current = api.get_record(root, 'dossier', dossier)
    api.withdraw(root, dossier_id=dossier, expected_revision=2,
                 expected_snapshot=current['snapshot'], reason='Retired synthetic notes')
    with pytest.raises(ResearchError, match='withdrawn'):
        prepare_site(root, mode='companion', publication_profile='readers', max_chapter=1)


def test_geography_is_a_separate_explicit_whole_dossier_choice(publication_project):
    root, profiles, dossier, *_ = publication_project
    geography = {'type': 'FeatureCollection', 'features': [{'type': 'Feature',
        'geometry': {'type': 'Point', 'coordinates': [11.0, 46.0]},
        'properties': {'label': 'APPROVED_MAP_LABEL', 'description': 'MAP_DESCRIPTION_SENTINEL'}}]}
    api.revise_record(root, 'dossier', dossier, changes={'geography': geography},
        expected_revision=2, change_kind='correction', reason='Synthetic map')
    profiles['readers']['entries'][0]['revision'] = None
    prepare_project_settings(root, {'site_publications': profiles}).commit()
    default = prepare_site(root, mode='companion', publication_profile='readers', max_chapter=1)
    assert b'MAP_DESCRIPTION_SENTINEL' not in b'\n'.join(default.files.values())
    profiles['readers']['entries'][0]['include_geography'] = True
    prepare_project_settings(root, {'site_publications': profiles}).commit()
    selected = prepare_site(root, mode='companion', publication_profile='readers', max_chapter=1)
    feature = site_data(selected)['publication']['entries'][0]['geography']['features'][0]
    assert feature['geometry'] == {'type': 'Point', 'coordinates': [11.0, 46.0]}
    assert feature['properties']['label'] == 'APPROVED_MAP_LABEL'
    assert feature['properties']['description'] == 'MAP_DESCRIPTION_SENTINEL'
    assert site_data(selected)['resources'] == {}


def test_publication_still_rejects_manuscript_changes_during_render(publication_project, monkeypatch):
    import lixity.ui.reader_publication as renderer

    root, *_ = publication_project
    original = renderer.render_publication
    def changed(*args, **kwargs):
        document = original(*args, **kwargs)
        (root / 'private-filename.md').write_text('## Changed\n\nThis source changed during the export.\n')
        return document
    monkeypatch.setattr(renderer, 'render_publication', changed)
    with pytest.raises(ResearchError, match='changed'):
        prepare_site(root, mode='companion', publication_profile='readers', max_chapter=1)


def test_implicit_canonical_chapter_has_a_reader_target_without_an_analysis_profile(publication_project):
    root, profiles, *_ = publication_project
    (root / 'private-filename.md').write_text('IMPLICIT_NOVEL_PROSE has no chapter heading.\n')
    profiles['readers']['entries'] = profiles['readers']['entries'][:1]
    prepare_project_settings(root, {'site_publications': profiles}).commit()
    bundle = prepare_site(root, mode='reader', publication_profile='readers', max_chapter=1)
    page = bundle.files['index.html'].decode()
    assert 'IMPLICIT_NOVEL_PROSE' in page
    assert 'id="publication-chapter-1"' in page
    assert site_data(bundle)['publication']['chapters'] == [{'number': 1}]


def test_repeated_entries_stop_at_data_budget_before_resolving_all_selections(publication_project, monkeypatch):
    import lixity.site_export as module

    root, profiles, dossier, *_ = publication_project
    api.revise_record(root, 'dossier', dossier, changes={'body': '## Earlier\n\n' + 'Bounded publication text. ' * 100},
        expected_revision=2, change_kind='correction', reason='Synthetic bounded repeated content')
    profiles['readers']['entries'] = [{'dossier_id': dossier, 'section': 'Earlier'} for _ in range(40)]
    prepare_project_settings(root, {'site_publications': profiles}).commit()
    monkeypatch.setattr(module, 'MAX_SITE_DATA_BYTES', 30000)
    resolved = []
    original = module._record
    def counted(*args, **kwargs):
        resolved.append(args[2])
        return original(*args, **kwargs)
    monkeypatch.setattr(module, '_record', counted)
    with pytest.raises(module.SiteExportLimitError) as caught:
        prepare_site(root, mode='companion', publication_profile='readers', max_chapter=1)
    assert caught.value.diagnostic['limit'] == 'publication_bytes'
    assert 0 < len(resolved) < 40


def test_total_prepared_envelope_includes_resource_mapping_in_data_budget(publication_project, monkeypatch):
    import lixity.site_export as module

    root, profiles, *_ = publication_project
    profiles['readers']['entries'] = [profiles['readers']['entries'][0]] * 40
    prepare_project_settings(root, {'site_publications': profiles}).commit()
    options = {'mode': 'companion', 'publication_profile': 'readers',
               'max_chapter': 1, 'include_source_files': True}
    bundle = prepare_site(root, **options)
    prepared = site_data(bundle)
    assert prepared['resources']
    inline = re.search(rb'<script[^>]*id="lixity-site-data"[^>]*>(.*?)</script>', bundle.files['index.html'], re.S)
    assert inline
    complete_size = len(inline[1])
    assert module._site_data_size(prepared['publication']) < complete_size - 1
    monkeypatch.setattr(module, 'MAX_SITE_DATA_BYTES', complete_size - 1)
    with pytest.raises(module.SiteExportLimitError) as caught:
        prepare_site(root, **options)
    assert caught.value.diagnostic['limit'] == 'prepared_data_bytes'
    assert caught.value.diagnostic['overflow_bytes'] == 1


@pytest.mark.parametrize('mode', ('reader', 'companion'))
def test_reduced_publication_assets_keep_measured_bundle_limits(publication_project, monkeypatch, mode):
    import lixity.site_export as module

    root, *_ = publication_project
    before = file_bytes(root)
    bundle = prepare_site(root, mode=mode, publication_profile='readers', max_chapter=1)
    html = bundle.files['index.html']
    assert b'id="research-diagram-library"' not in html
    assert b'speech_project_profile_summary' not in html
    assert len(html) < 1_500_000
    report = bundle.preflight()
    total = sum(map(len, bundle.files.values()))
    assert report['sizes']['html_bytes'] == len(html)
    assert report['sizes']['total_bytes'] == total
    monkeypatch.setattr(module, 'MAX_SITE_BYTES', total - 1)
    with pytest.raises(module.SiteExportLimitError) as caught:
        bundle.to_zip()
    assert caught.value.diagnostic['limit'] == 'bundle_bytes'
    assert caught.value.diagnostic['overflow_bytes'] == 1
    assert file_bytes(root) == before


def test_local_image_export_resolves_only_selected_files(publication_project):
    root, *_ = publication_project
    directory = root / "notes"
    directory.mkdir()
    for folder, width in (("one", 1), ("two", 2)):
        (directory / folder).mkdir()
        (directory / folder / "map.png").write_bytes(png(width))
    body = "\n".join(f"![Map]({name})" for name in
                     ("one/map.png", "one/map.png", "two/map.png", "absent.png", "../outside.png"))
    did = api.create_dossier(root, "Maps", body)["dossier_id"]
    prepare_project_settings(root, {"site_publications": {"maps": {
        "title": "Maps", "entries": [{"dossier_id": did}]}}}).commit()
    options = {"mode": "companion", "publication_profile": "maps"}
    ordinary = prepare_site(root, **options)
    assert ordinary.preflight()["warnings"] == ["ordinary_images_unchecked"]
    bundle = prepare_site(root, local_image_base="notes", **options)
    assert {data for name, data in bundle.files.items() if name.startswith("assets/images/")} == {png(1), png(2)}
    report = bundle.preflight()
    assert report["warnings"] == ["ordinary_images_unresolved"]
    rows = report["media"]["ordinary_image_locations"]
    assert [(row["status"], row["occurrences"]) for row in rows] == [
        ("packaged", 2), ("packaged", 1), ("unresolved", 1), ("unresolved", 1)]


def test_reader_inline_note_links_follow_publication_cap(publication_project):
    root, *_ = publication_project
    (root / "private-filename.md").write_text(
        "## Opening\n\nThe *record*[^2] and another[^3].\n\n[^2]: First *note*.\n\n"
        "## Later\n\nLater prose.\n\n[^3]: Later secret.\n\n## Last\n\nFinal chapter[^4].\n\n## Anmerkungen und Literaturverzeichnis\n\n[^4]: Appendix note.\n\n[^5]: Private note.\n")
    page = prepare_site(root, mode="reader", publication_profile="readers", max_chapter=1).files["index.html"].decode()
    assert "<em>record</em>" in page and 'href="#fn2"' in page and 'id="fn2"' in page
    assert "First <em>note</em>" in page
    assert 'href="#fn3"' not in page and "Later secret." not in page
    full = prepare_site(root, mode="reader", publication_profile="readers").files["index.html"].decode()
    assert 'href="#fn4"' in full and 'id="fn4"' in full and "Appendix note." in full
    assert "Private note." not in full


def test_capped_preflight_lists_only_released_complete_entries(publication_project):
    root, *_ = publication_project
    partial = prepare_site(root, mode="reader", publication_profile="readers", max_chapter=1).preflight()
    assert partial["full_dossiers"] == []
    full = prepare_site(root, mode="reader", publication_profile="readers", max_chapter=3).preflight()
    entry, = full["full_dossiers"]
    assert entry["title"] == "LATE_OVERRIDE_TITLE" and entry["reveal_after_chapter"] == 3
    assert "full_dossiers_not_spoiler_checked" in full["warnings"]


def test_search_and_revision_report_context_separately_from_support(publication_project):
    root, *_ = publication_project
    hit, = api.search(root, "PRIVATE_CLAIM_TITLE", scope="claims", ensure_fresh=True)["hits"]
    dossier = api.get_record(root, "dossier", publication_project[2])
    api.link_evidence(root, claim_id=hit["record_id"], passage_id=dossier["record"]["evidence_refs"][0]["id"],
                      relation="contextualizes")
    hit, = api.search(root, "PRIVATE_CLAIM_TITLE", scope="claims", ensure_fresh=True)["hits"]
    detail = api.get_record(root, "claim", hit["record_id"])
    assert hit["evidence_counts"] == detail["evidence_counts"]
    assert hit["evidence_counts"]["supports"] == 0 and hit["evidence_counts"]["contextualizes"] == 1
