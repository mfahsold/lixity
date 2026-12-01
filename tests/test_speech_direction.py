"""Synthetic directed speech plans preserve prose and explicit author choices."""
import hashlib

import pytest

from lixity.speech_profiles import AudioProfile

TEXT = '## First\n\nA quiet river flows. A bird calls.\n\n## Second\n\nA quiet river flows. A bird calls.\n'


def test_passage_direction_compiles_separate_model_controls_and_exact_pauses():
    from lixity.speech_direction import Direction, build_speech_plan, speech_passages
    passages = speech_passages(TEXT, 'en')
    anchor = passages[0]['anchor']
    directive = Direction(anchor=anchor, start=0, end=20, instructions='Restrained tension.',
                          pause_after=0.8, profile_id='other')
    profiles = {'other': AudioProfile(voice='Ryan', instructions='Clear narration.')}
    plan = build_speech_plan(TEXT, AudioProfile(), directions=[directive], profiles=profiles, chapter=1)
    assert plan[0].text == 'First'
    spoken = [row for row in plan if row.anchor]
    assert spoken[0].text == 'A quiet river flows.'
    assert spoken[0].profile.voice == 'Ryan'
    assert spoken[0].profile.instructions == 'Clear narration. Restrained tension.'
    assert spoken[0].pause_after == 0.8
    assert spoken[1].text == 'A bird calls.'
    assert spoken[1].profile.instructions == ''
    assert TEXT.count('A quiet river flows.') == 2


def test_mlx_rejects_ineffective_free_text_delivery_instructions():
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match='require explicit provider support'):
        AudioProfile(engine='mlx-audio', language='de', instructions='Knappe Spannung.')


def test_mlx_render_explains_unsupported_saved_direction():
    from lixity.speech_direction import Direction, build_speech_plan, speech_passages

    profile = AudioProfile(engine='mlx-audio', language='de')
    anchor = speech_passages(TEXT, 'de')[0]['anchor']
    direction = Direction(anchor=anchor, start=0, end=5, instructions='Knappe Spannung.')
    with pytest.raises(ValueError, match=r'Export the direction.*--no-direction'):
        build_speech_plan(TEXT, profile, directions=[direction], chapter=1)


def test_provider_direction_support_follows_the_profile_and_export_preserves_text():
    from lixity.speech_direction import (
        Direction,
        UnsupportedDirection,
        build_speech_plan,
        plan_json,
        speech_passages,
    )

    profile = AudioProfile(engine='openai-compatible', base_url='http://127.0.0.1:8768/v1',
                           model='test-model', voice='narrator')
    anchor = speech_passages(TEXT, 'en')[0]['anchor']
    direction = Direction(anchor=anchor, instructions='Read quietly.')
    with pytest.raises(UnsupportedDirection, match='does not declare support'):
        build_speech_plan(TEXT, profile, directions=[direction], chapter=1)

    plan = plan_json(build_speech_plan(TEXT, profile, directions=[direction], chapter=1, for_export=True))
    assert plan['controls']['instructions'] == 'unsupported'
    assert next(row for row in plan['segments'] if row['anchor'] == anchor)['instructions'] == 'Read quietly.'

    supported = AudioProfile.model_validate({**profile.model_dump(), 'supports_instructions': True})
    render_plan = build_speech_plan(TEXT, supported, directions=[direction], chapter=1)
    assert next(row for row in render_plan if row.anchor == anchor).profile.instructions == 'Read quietly.'
    assert plan_json(render_plan)['controls']['instructions'] == 'model-interpreted'


def test_external_narrator_identity_uses_canonical_url_and_credential_name():
    from lixity.speech_direction import same_narrator

    first = AudioProfile(engine='openai-compatible', base_url='http://127.0.0.1:8768/v1/',
                         model='synthetic-model', voice='narrator', api_key_env='VOICE_KEY_A')
    same = AudioProfile(engine='openai-compatible', base_url='http://127.0.0.1:8768/v1',
                        model='synthetic-model', voice='narrator', api_key_env='VOICE_KEY_A')
    other = AudioProfile.model_validate({**same.model_dump(), 'api_key_env': 'VOICE_KEY_B'})
    assert same_narrator(first, same)
    assert not same_narrator(first, other)


def test_prepared_mlx_render_does_not_drop_legacy_profile_direction(tmp_path):
    from lixity.speech import render_speech_audio
    from lixity.speech_direction import MLXDirectionConflict, SpeechSegment
    from lixity.speech_providers import external_speech_request

    profile = AudioProfile(engine='mlx-audio', language='de', model='custom-mlx-model',
                           supports_instructions=True, instructions='Knappe Spannung.')
    manuscript = tmp_path / 'synthetic.md'
    manuscript.write_text('Wasser fliesst.')
    output = tmp_path / 'test.wav'
    plan = [SpeechSegment('Wasser fliesst.', profile)]
    with pytest.raises(MLXDirectionConflict, match='cannot render'):
        render_speech_audio(manuscript, output, profile=profile, plan=plan)
    assert not output.exists()
    with pytest.raises(MLXDirectionConflict, match='cannot render'):
        external_speech_request('Wasser fliesst.', profile)


def test_adjacent_directions_do_not_emit_whitespace_segments():
    from lixity.speech_direction import Direction, build_speech_plan, speech_passages
    text = '## First\n\nEins. Zwei. Drei.\n'
    profile = AudioProfile(engine='qwen3', language='de', voice='Ryan',
                           instructions='Ruhig und klar.')
    anchor = speech_passages(text, 'de')[0]['anchor']
    directions = [
        Direction(anchor=anchor, start=0, end=5, instructions='Ruhig.'),
        Direction(anchor=anchor, start=6, end=11, instructions='Bestimmt.'),
    ]
    spoken = [row for row in build_speech_plan(text, profile, directions=directions, chapter=1)
              if row.anchor]
    assert [row.text for row in spoken] == ['Eins.', 'Zwei.', 'Drei.']
    assert all(row.text.strip() for row in spoken)
    assert spoken[0].profile.instructions.endswith('Ruhig.')
    assert spoken[1].profile.instructions.endswith('Bestimmt.')
    assert spoken[2].profile.instructions == 'Ruhig und klar.'


def test_zonos_bundles_complete_sentences_within_transport_limit():
    from lixity.speech_direction import build_speech_plan, segment_speech_text
    from lixity.speech_profiles import MLX_AUDIO_ZONOS_SEGMENT_CHARS

    passage = ' '.join(f'Satz Nummer {index} bleibt verständlich.' for index in range(60))
    text = f'## First\n\n{passage}\n'
    profile = AudioProfile(engine='mlx-audio', language='de')
    spoken = [row for row in build_speech_plan(text, profile, chapter=1) if row.anchor]
    assert len(spoken) > 1
    assert max(len(row.text) for row in spoken) <= MLX_AUDIO_ZONOS_SEGMENT_CHARS
    assert ''.join(''.join(row.text.split()) for row in spoken) == ''.join(passage.split())

    paragraph = ' '.join(f'Satz Nummer {index} bleibt verständlich.' for index in range(9))
    assert segment_speech_text(paragraph, profile) == [paragraph]


def test_base_allows_passage_pauses_and_other_explicit_profiles():
    from lixity.speech_direction import Direction, build_speech_plan, speech_passages

    anchor = speech_passages(TEXT, 'en')[0]['anchor']
    base = AudioProfile(engine='qwen3-base', voice='reference', reference_id='a' * 64)
    pause = Direction(anchor=anchor, pause_before=0.4, pause_after=0.6)
    spoken = [row for row in build_speech_plan(TEXT, base, directions=[pause], chapter=1) if row.anchor]
    assert spoken[0].profile.engine == 'qwen3-base'
    assert spoken[0].pause_before == 0.4 and spoken[-1].pause_after == 0.6

    # Read-aloud keeps one narrator: another voice is refused, not cast.
    from lixity.speech_direction import NarratorConflict
    assigned = Direction(anchor=anchor, instructions='Quietly.', profile_id='preset')
    with pytest.raises(NarratorConflict, match='one narrator'):
        build_speech_plan(TEXT, base, directions=[assigned], chapter=1, profiles={'preset': AudioProfile()})

    # A conflict in a different chapter must not stop this chapter's plan.
    other = Direction(anchor=speech_passages(TEXT, 'en')[1]['anchor'], instructions='Quietly.')
    assert any(row.text for row in build_speech_plan(TEXT, base, directions=[other], chapter=1))


def test_overlap_stale_anchor_and_unsupported_fields_fail_before_synthesis():
    from lixity.speech_direction import Direction, build_speech_plan, speech_passages
    anchor = speech_passages(TEXT, 'en')[0]['anchor']
    a = Direction(anchor=anchor, start=0, end=20, instructions='Calm.')
    b = Direction(anchor=anchor, start=10, end=25, instructions='Tense.')
    with pytest.raises(ValueError, match='overlap'):
        build_speech_plan(TEXT, AudioProfile(), directions=[a,b])
    changed = TEXT.replace('quiet', 'gentle', 1)
    with pytest.raises(ValueError, match=r'changed|stale'):
        build_speech_plan(changed, AudioProfile(), directions=[a])
    with pytest.raises(ValueError):
        Direction(anchor=anchor, pitch=1.2)


def test_identical_paragraphs_are_bound_to_line_identity_not_first_text_match():
    from lixity.speech_direction import Direction, build_speech_plan, speech_passages
    passages = speech_passages(TEXT, 'en')
    direction = Direction(anchor=passages[1]['anchor'], instructions='Whisper softly.')
    plan = build_speech_plan(TEXT, AudioProfile(), directions=[direction])
    assert [row.profile.instructions for row in plan if row.anchor] == ['', 'Whisper softly.']


def test_direction_roundtrip_is_guarded_atomic_and_does_not_write_manuscript(tmp_path):
    from lixity.speech_direction import direction_state, save_direction, speech_passages
    source=tmp_path/'draft.md'
    source.write_text(TEXT)
    (tmp_path/'lixity.toml').write_text('language = "en"\n')
    before=source.read_bytes()
    state=direction_state(tmp_path, source, language='en')
    entry={'anchor':speech_passages(TEXT,'en')[0]['anchor'], 'instructions':'Read calmly.'}
    updated=save_direction(tmp_path,source,entry,expected_source_sha256=state['source_sha256'],
                           expected_settings_sha256=state['settings_sha256'],
                           expected_direction_sha256=state['direction_sha256'],language='en')
    assert len(updated['directions'])==1
    annotated = save_direction(tmp_path, source, {**entry, 'reader_note': 'Remember the question.'},
                               expected_source_sha256=updated['source_sha256'],
                               expected_settings_sha256=updated['settings_sha256'],
                               expected_direction_sha256=updated['direction_sha256'])
    assert annotated['schema_version'] == 'lixity-audio-direction-view/4'
    assert direction_state(tmp_path, source)['directions'][0]['reader_note'] == 'Remember the question.'
    assert annotated['render_direction_sha256'] == updated['render_direction_sha256']
    assert annotated['direction_sha256'] != updated['direction_sha256']
    assert source.read_bytes()==before
    with pytest.raises(ValueError,match='changed'):
        save_direction(tmp_path,source,entry,expected_source_sha256=hashlib.sha256(before).hexdigest(),
                       expected_settings_sha256=state['settings_sha256'],
                       expected_direction_sha256=state['direction_sha256'],language='en')


def test_renderer_and_plan_share_effective_controls_and_cache_keys(tmp_path, monkeypatch):
    import lixity.speech_qwen as qwen
    from lixity.speech import generate_silence_wav, render_speech_audio
    from lixity.speech_direction import Direction, build_speech_plan, speech_passages
    source=tmp_path/'source.md'
    source.write_text(TEXT)
    direction=Direction(anchor=speech_passages(TEXT,'en')[0]['anchor'], instructions='Quietly.')
    plan=build_speech_plan(TEXT,AudioProfile(),directions=[direction],chapter=1)
    seen=[]
    def synth(text, profile, **kw):
        seen.append((text,profile.instructions))
        return generate_silence_wav(.01)
    monkeypatch.setattr(qwen,'synthesize_qwen',synth)
    render_speech_audio(source,tmp_path/'reading.wav',profile=AudioProfile(),plan=plan)
    assert seen == [(row.text,row.profile.instructions) for row in plan if row.text]
    assert 'Quietly.' not in source.read_text()


def test_cli_plan_only_reads_saved_direction_without_worker_or_output(tmp_path, capsys):
    from lixity.cli import main
    from lixity.speech_direction import direction_state, save_direction
    source=tmp_path/'draft.md'
    source.write_text(TEXT)
    (tmp_path/'lixity.toml').write_text('language = "en"\n')
    state=direction_state(tmp_path,source)
    save_direction(tmp_path,source,{'anchor':state['passages'][0]['anchor'],'instructions':'Tense.'},
                   expected_source_sha256=state['source_sha256'], expected_settings_sha256=state['settings_sha256'],
                   expected_direction_sha256=state['direction_sha256'])
    assert main(['read-aloud','--project',str(tmp_path),'--plan-only'])==0
    import json
    output=json.loads(capsys.readouterr().out)
    assert any(row['profile']['instructions']=='Tense.' for row in output['segments'])
    assert output['run_summary']['matching_saved_instructions'] == 1
    assert main(['read-aloud', '--project', str(tmp_path), '--plan-only', '--no-direction']) == 0
    ignored = json.loads(capsys.readouterr().out)
    assert ignored['run_summary']['saved_direction'] == 'ignored'
    assert ignored['run_summary']['matching_saved_instructions'] == 1
    assert all(row['profile']['instructions'] != 'Tense.' for row in ignored['segments'])
    assert not list(tmp_path.glob('*.wav'))


def test_multiline_direction_is_normalized_without_spoken_control_characters():
    from lixity.speech_direction import Direction, build_speech_plan, speech_passages
    profile=AudioProfile(instructions='Read clearly.\nKeep a steady pace.')
    direction=Direction(anchor=speech_passages(TEXT,'en')[0]['anchor'],instructions='Restrained tension.\nNo shouting.')
    plan=build_speech_plan(TEXT,profile,directions=[direction])
    assert plan[1].profile.instructions=='Read clearly. Keep a steady pace. Restrained tension. No shouting.'
    assert '\n' not in plan[1].text


def test_block_quote_with_identical_words_cannot_take_a_prose_direction():
    from lixity.speech_direction import Direction, build_speech_plan, speech_passages
    text='## One\n\n> A river flows.\n\nA river flows.\n'
    d=Direction(anchor=speech_passages(text,'en')[0]['anchor'],instructions='Tense.')
    plan=build_speech_plan(text,AudioProfile(),directions=[d])
    rows=[p for p in plan if p.text=='A river flows.']
    assert [p.profile.instructions for p in rows]==['','Tense.']


@pytest.mark.parametrize('text', ['Der Fluss rauscht.','La rivière coule.','El río fluye.','Il fiume scorre.','O rio corre.','De rivier stroomt.','静かな川です。鳥が鳴きます。','A river 🌊 flows.'])
def test_passage_ranges_preserve_multilingual_spoken_text(text):
    from lixity.speech_direction import Direction, build_speech_plan, speech_passages
    source='## One\n\n'+text+'\n'
    d=Direction(anchor=speech_passages(source,'en')[0]['anchor'],instructions='Read calmly.')
    rows=[p for p in build_speech_plan(source,AudioProfile(),directions=[d]) if p.anchor]
    assert ''.join(row.text for row in rows)==text
    assert all(row.profile.instructions=='Read calmly.' for row in rows)


def test_identical_save_is_idempotent_and_config_change_is_rejected(tmp_path):
    from lixity.speech_direction import direction_state, save_direction
    source=tmp_path/'draft.md'
    source.write_text(TEXT)
    config=tmp_path/'lixity.toml'
    config.write_text('language="en"\n')
    def save(view, entry):
        return save_direction(tmp_path,source,entry,expected_source_sha256=view['source_sha256'],
            expected_settings_sha256=view['settings_sha256'],expected_direction_sha256=view['direction_sha256'])
    view=direction_state(tmp_path,source)
    entry={'anchor':view['passages'][0]['anchor'],'instructions':'Calm.'}
    updated=save(view,entry)
    assert save(updated,entry)['direction_sha256']==updated['direction_sha256']
    config.write_text('language="de"\n')
    with pytest.raises(ValueError,match='changed'):
        save(updated,entry)


def test_direction_offsets_are_resolved_before_whitespace_transport_normalization():
    from lixity.speech_direction import Direction, build_speech_plan, speech_passages
    text='## One\n\nA river flows.\nAnother bird calls.\n'
    p=speech_passages(text,'en')[0]
    start=p['text'].index('Another')
    d=Direction(anchor=p['anchor'],start=start,instructions='Tense.')
    plan=build_speech_plan(text,AudioProfile(),directions=[d])
    assert [(row.text,row.profile.instructions) for row in plan if row.anchor]==[
        ('A river flows.',''),('Another bird calls.','Tense.')]


def test_keep_markers_cannot_silently_shift_saved_direction_offsets():
    from lixity.speech_direction import Direction, build_speech_plan, speech_passages
    text='## One\n\nBefore [TODO edit] after words.\n'
    p=speech_passages(text,'en')[0]
    d=Direction(anchor=p['anchor'],start=p['text'].index('after'),instructions='Tense.')
    with pytest.raises(ValueError,match='marker'):
        build_speech_plan(text,AudioProfile(),directions=[d],skip_markers=False)


def test_implicit_preface_is_not_dropped_before_explicit_chapters():
    from lixity.speech_direction import build_speech_plan
    text='Preface\n\nThis is introductory prose.\n\n## One\n\nThis is chapter prose.\n'
    all_text=' '.join(row.text for row in build_speech_plan(text,AudioProfile()))
    assert 'This is introductory prose.' in all_text
    first=' '.join(row.text for row in build_speech_plan(text,AudioProfile(),chapter=1))
    assert 'This is introductory prose.' in first and 'chapter prose' not in first


def test_reselecting_a_saved_range_replaces_that_range_without_retaining_old_direction(tmp_path):
    from lixity.speech_direction import direction_state, save_direction
    source=tmp_path/'draft.md'
    source.write_text(TEXT)
    (tmp_path/'lixity.toml').write_text('language="en"\n')
    def save(view, entry, **kw):
        return save_direction(tmp_path,source,entry,expected_source_sha256=view['source_sha256'],
            expected_settings_sha256=view['settings_sha256'],expected_direction_sha256=view['direction_sha256'],**kw)
    view=direction_state(tmp_path,source)
    a={'anchor':view['passages'][0]['anchor'],'start':0,'end':20,'instructions':'Calm.'}
    saved=save(view,a)
    changed=save(saved,{**a,'end':10},replace_id=saved['directions'][0]['id'])
    assert len(changed['directions'])==1 and changed['directions'][0]['end']==10


@pytest.mark.parametrize(('text','expected'),[
    ('Preface\nThis is introductory prose.\n\n## One\n\nBody text.', ['Preface','This is introductory prose.','One','Body text.']),
    ('# Book\n\n## Empty\n\n## One\n\nBody text.', ['One','Body text.']),
])
def test_speech_preserves_shared_chapter_acceptance_with_soft_preface_lines_and_empty_chapters(text, expected):
    from lixity.speech_direction import build_speech_plan
    assert [row.text for row in build_speech_plan(text,AudioProfile()) if row.text]==expected


def test_yaml_metadata_cannot_capture_an_identically_worded_spoken_anchor():
    from lixity.speech_direction import Direction, build_speech_plan, speech_passages
    text='---\ntitle: Same prose.\n---\n\nSame prose.'
    p=speech_passages(text,'en')[0]
    plan=build_speech_plan(text,AudioProfile(),directions=[Direction(anchor=p['anchor'],instructions='Calm.')])
    assert [(row.text,row.profile.instructions) for row in plan if row.text]==[('Same prose.','Calm.')]


def test_cli_can_preview_an_explicit_voice_design_profile_without_worker(tmp_path, capsys):
    import json

    from lixity.cli import main
    (tmp_path/'draft.md').write_text(TEXT)
    (tmp_path/'lixity.toml').write_text('language="de"\n')
    assert main(['read-aloud', '--project', str(tmp_path), '--plan-only', '--engine', 'qwen3-design',
                 '--voice', 'design', '--voice-description', 'A natural German voice.']) == 0
    plan=json.loads(capsys.readouterr().out)
    assert plan['segments'][0]['profile']['engine'] == 'qwen3-design'
    assert plan['segments'][0]['profile']['voice_description'] == 'A natural German voice.'


def test_plan_to_ssml_formats_w3c_standard_tags_and_escapes_xml(tmp_path, capsys):
    from lixity.cli import main
    from lixity.speech_direction import build_speech_plan, plan_to_ssml
    prof = AudioProfile(voice="Aiden", language="en", speed=1.15)
    plan = build_speech_plan("Hello <World> & Friends.", prof)
    ssml = plan_to_ssml(plan)
    assert ssml.startswith('<speak xmlns="http://www.w3.org/2001/10/synthesis"')
    assert '<voice name="Aiden" xml:lang="en"><prosody rate="1.15">Hello &lt;World&gt; &amp; Friends.</prosody></voice>' in ssml
    assert '<break time="450ms" />' in ssml

    (tmp_path/'draft.md').write_text("Hello <World>.")
    (tmp_path/'lixity.toml').write_text('language="en"\n')
    assert main(['read-aloud', '--project', str(tmp_path), '--plan-only', '--ssml']) == 0
    out = capsys.readouterr().out
    assert out.startswith('<speak')
    assert 'Hello &lt;World&gt;.' in out


def test_reader_note_is_editorial_and_preserves_render_controls():
    from lixity.speech_direction import Direction, build_speech_plan, speech_passages

    profile = AudioProfile(engine='mlx-audio', language='de')
    anchor = speech_passages(TEXT, 'de')[0]['anchor']
    note = Direction(anchor=anchor, end=20, reader_note='Recall the promise.')
    baseline = build_speech_plan(TEXT, profile)
    assert build_speech_plan(TEXT, profile, directions=[note]) == baseline
    pause = note.model_copy(update={'pause_after': 0.22})
    control = pause.model_copy(update={'reader_note': ''})
    assert build_speech_plan(TEXT, profile, directions=[pause]) == build_speech_plan(TEXT, profile, directions=[control])
    timeline = build_speech_plan(TEXT, profile, directions=[pause], for_export=True)
    assert any(row.export_info and row.export_info.direction == pause for row in timeline)
    assert all(note.reader_note not in row.text + row.profile.instructions for row in timeline)
    assert 'reader_note' not in control.model_dump()
