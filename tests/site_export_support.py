"""Shared synthetic projects and assertions for website export tests."""

import json
import re
from pathlib import Path
from urllib.parse import urlencode

from lixity.config import prepare_project_settings
from lixity.research import api as research


def file_bytes(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file()}


def site_data(bundle):
    page = bundle.files['index.html'].decode()
    match = re.search(r'<script[^>]*id="lixity-site-data"[^>]*>(.*?)</script>', page, re.S)
    assert match, 'The shared app needs its frozen read provider'
    return json.loads(match[1])


def response(data, route, **query):
    suffix = '?' + urlencode(sorted(query.items())) if query else ''
    path = '/api/research/' + route + suffix
    return data['responses'][data.get('response_aliases', {}).get(path, path)]


def make_reader_project(root: Path) -> Path:
    root.mkdir()
    manuscript = root / 'private-draft-name.md'
    manuscript.write_text('## One\n\nEARLY_PUBLIC_PROSE opens the door.\n\n## Two\n\nLATER_PRIVATE_PROSE closes it.\n')
    (root / 'lixity.toml').write_text('manuscript = "private-draft-name.md"\nlanguage = "de"\n')
    research.init(root, title='Internal working archive')
    dossier = research.create_dossier(root, 'Internal dossier title',
                                      '## Place\n\nSELECTED_PUBLIC_NOTE\n\n## Secret\n\nPRIVATE_SECTION')['dossier_id']
    prepare_project_settings(root, {'site_publications': {'readers': {
        'title': 'Public reading companion', 'entries': [{'dossier_id': dossier,
            'section': 'Place', 'title': 'The place', 'reveal_after_chapter': 0}],
    }}}).commit()
    return manuscript


def assert_reader_disclosure(page: str, mode: str) -> None:
    """Check the shared reader/companion scope at each public entry point."""
    assert 'SELECTED_PUBLIC_NOTE' in page
    for sentinel in ('PRIVATE_SECTION', 'LATER_PRIVATE_PROSE', 'private-draft-name.md'):
        assert sentinel not in page, sentinel
    assert ('EARLY_PUBLIC_PROSE' in page) is (mode == 'reader')
