"""Release publication depends on checks for the actual tagged commit."""

import ast
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
RELEASE_GATES = {
    "source_checks": "tests.yml",
    "browser_checks": "browser.yml",
    "native_checks": "research-platforms.yml",
    "dependency_checks": "dependencies.yml",
}


def workflow(name):
    return (WORKFLOWS / name).read_text(encoding="utf-8")


def job(source, name):
    match = re.search(rf"(?ms)^  {re.escape(name)}:\n(.*?)(?=^  [a-zA-Z][\w-]*:\n|\Z)", source)
    assert match, f"Missing workflow job: {name}"
    return match.group(1)


def test_source_gate_runs_full_suite_on_minimum_supported_python():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    minimum = re.fullmatch(r">=(\d+\.\d+)", project["project"]["requires-python"])
    assert minimum, "Review the source gate when the supported Python range changes"
    gate = job(workflow("tests.yml"), "check")
    versions = re.search(r"(?m)^\s+python-version:\s*(\[[^\n]+\])\s*$", gate)
    assert versions, "Source checks need an explicit supported-interpreter matrix"
    assert {minimum.group(1), "3.12"} <= set(ast.literal_eval(versions.group(1)))
    assert "python-version: ${{ matrix.python-version }}" in gate
    assert 'time make test VPY=python PYTEST_ARGS="-n $PYTEST_WORKERS"' in gate
    assert "continue-on-error" not in gate


def test_source_gate_runs_shared_static_checks_once():
    gate = job(workflow("tests.yml"), "check")
    assert (
        "      - name: Run shared static checks\n"
        "        if: matrix.python-version == '3.12'\n"
        "        run: make lint typecheck VPY=python\n"
    ) in gate


def test_catchup_uses_workflow_helpers_and_immutable_assets_without_rebuilding():
    source = workflow("release.yml")
    pypi = job(source, "pypi")
    assert re.search(r"(?m)^    needs: publish\s*$", pypi)
    assert "github.event_name == 'workflow_dispatch' || needs.publish.result == 'success'" in pypi
    assert "ref: ${{ github.event_name == 'workflow_dispatch'" in pypi
    assert "ref: ${{ github.workflow_sha }}" in pypi
    assert "path: .release-tools" in pypi and "path: release-source" in pypi
    assert "release_channels.py recover" in pypi
    assert "release_channels.py stage-pypi" in pypi
    assert "release_channels.py verify-pypi" in pypi
    assert "--build" not in pypi and "pip install build" not in pypi
    assert "skip-existing" not in pypi
    assert "steps.reconcile.outputs.upload_count != '0'" in pypi
    assert "environment: pypi" in pypi
    assert "id-token: write" in pypi
    pages = job(source, "pages")
    assert "needs: [publish, pypi]" in pages
    assert "github.event_name == 'push'" in pages
    assert "vars.PAGES_DEFERRED_RELEASE_TAG != github.ref_name" in pages
    assert "workflow_dispatch" not in pages and "inputs.tag" not in pages
    assert "needs.pypi.result == 'success'" in pages
    assert "vars.PUBLISH_PYPI != 'true' && needs.pypi.result == 'skipped'" in pages
    assert "source_ref: ${{ github.sha }}" in pages


def test_first_publication_and_reruns_select_one_verified_artifact_set():
    source = workflow("release.yml")
    publish = job(source, "publish")
    assert "release_channels.py inspect" in publish
    assert "release_channels.py recover" in publish
    assert "release_channels.py verify-draft" in publish
    assert "release_channels.py verify-github" in publish
    assert "--build" not in publish and "--smoke" not in publish
    assert "actions/download-artifact@" in publish
    assert "run-id: ${{ needs.preflight.outputs.candidate_run_id }}" in publish
    assert "artifact-ids: ${{ needs.preflight.outputs.candidate_artifact_id }}" in publish
    assert "skip-decompress: true" in publish
    assert 'python -m zipfile -e "$RUNNER_TEMP/candidate-archive/"* .release-candidate' in publish
    verify = publish.index("scripts/release_channels.py verify-rc-artifacts")
    attest = publish.index("Attest the promoted release artifacts for this tag")
    assert verify < attest < publish.index("Create draft release with artifacts")
    assert '--expected-commit "$GITHUB_SHA" --repo "$GITHUB_REPOSITORY"' in publish
    assert "--dist .release-candidate/dist --sbom .release-candidate/lixity-release.cdx.json" in publish
    assert "if: steps.release_state.outputs.state != 'published'" in publish
    assert "if: steps.release_state.outputs.state == 'published'" in publish
    assert "echo missing" not in publish
    assert "2>/dev/null" not in publish
    assert "name: dist" in publish and "path: dist/" in publish
    pypi = job(source, "pypi")
    assert "actions/download-artifact@" in pypi
    assert "skip-decompress: true" in pypi
    assert 'python -m zipfile -e "$RUNNER_TEMP/distribution-archive/"* dist' in pypi
    assert "if: github.event_name == 'push'" in pypi


def test_publication_permissions_and_serialization_are_job_scoped():
    source = workflow("release.yml")
    global_settings = source[:source.index("jobs:")]
    assert "contents: write" not in global_settings and "id-token: write" not in global_settings
    for name in ("publish", "pypi"):
        publishing = job(source, name)
        assert "concurrency:" in publishing
        assert "cancel-in-progress: false" in publishing
    publish = job(source, "publish")
    assert "contents: write" in publish and "attestations: write" in publish
    assert "persist-credentials: false" in publish


def test_desktop_publication_qualifies_exact_run_before_the_combined_draft():
    release = workflow("release.yml")
    preflight = job(release, "preflight")
    publish = job(release, "publish")
    assert "vars.DESKTOP_RELEASE_TAG == env.RELEASE_TAG" in preflight
    assert '.tag == $tag and .source_sha == $sha' in preflight
    assert '.head_branch == "main" and .head_sha == $sha' in preflight
    assert '.path == ".github/workflows/desktop-release.yml"' in preflight
    assert '.name == "lixity-desktop-release-bundle" and .expired == false' in preflight
    assert "qualification_digest=" in preflight
    assert "artifact-ids: ${{ needs.preflight.outputs.desktop_artifact_id }}" in publish
    assert "run-id: ${{ needs.preflight.outputs.desktop_run_id }}" in publish
    assert "DESKTOP_QUALIFICATION_DIGEST: ${{ needs.preflight.outputs.desktop_qualification_digest }}" in publish
    assert "| sha256sum --check -" in publish
    stage = publish.index("scripts/release_channels.py stage-desktop")
    draft = publish.index("Create draft release with artifacts")
    verify = publish.index("scripts/release_channels.py verify-draft")
    promote = publish.index("gh release edit")
    assert stage < draft < verify < promote
    assert '--require-desktop --desktop-dist dist-desktop' in publish
    assert "if [[ -d dist-desktop ]]; then echo 'dist-desktop/*'; fi" in publish
    pypi = job(release, "pypi")
    assert "--dist dist --python-only" in pypi
    assert "dist-desktop" not in pypi


def test_release_preflight_preserves_immutable_recovery():
    release = workflow("release.yml")
    preflight = job(release, "preflight")
    assert "if: github.event_name == 'push'" in preflight
    assert "--source-only --require-release-notes --tag" in preflight
    selection = preflight.split("- name: Resolve the qualified release candidate", 1)[1].split("- name:", 1)[0]
    assert "release_channels.py verify-rc" in selection
    assert '--expected-commit "$GITHUB_SHA"' in selection
    assert "if: steps.release_state.outputs.state != 'published'" in selection
    assert "contents: write" not in preflight and "id-token: write" not in preflight
    publish = job(release, "publish")
    assert "needs: preflight" in publish
    assert "if: github.event_name == 'push'" in publish
    assert "always()" not in publish and "continue-on-error" not in publish
    assert re.search(r"(?m)^\s+ref: \$\{\{ github\.sha \}\}\s*$", publish)
    for gate in RELEASE_GATES.values():
        assert f"uses: ./.github/workflows/{gate}" not in release
    recover = publish.split("- name: Recover immutable published artifacts on a rerun", 1)[1].split("- name:", 1)[0]
    assert "if: steps.release_state.outputs.state == 'published'" in recover
    assert "DESKTOP_RELEASE_" not in recover and "--require-desktop" not in recover


def test_only_fully_signed_main_desktop_builds_supply_release_bundle():
    desktop = workflow("desktop-release.yml")
    assert "--source-only --desktop-version" in job(desktop, "preflight")
    build = job(desktop, "build-installers")
    assert "needs: preflight" in build
    assert "rustc -vV" in build and '"$host_target" != "$EXPECTED_TARGET"' in build
    combine = job(desktop, "combine-checksums")
    assert "--require-public-inventory" in combine
    assert "github.ref == 'refs/heads/main' && inputs.notarize_macos && inputs.sign_windows" in combine
    assert "&& 'lixity-desktop-release-bundle' || 'lixity-desktop-test-bundle'" in combine


def test_desktop_runtime_action_builds_and_verifies_the_complete_current_distribution():
    action = (ROOT / ".github" / "actions" / "build-desktop-runtime" / "action.yml").read_text(encoding="utf-8")
    build = shlex.split(next(line.strip() for line in action.splitlines() if line.strip().startswith("uv build ")))
    assert {"--no-create-gitignore", "--no-sources", "--managed-python", "--python", "--out-dir"} <= set(build)
    assert build[build.index("--python") + 1] == "$LIXITY_DESKTOP_PYTHON_VERSION"
    assert build[build.index("--out-dir") + 1] == "dist"
    assert {"--wheel", "--sdist"}.isdisjoint(build)
    assert "from scripts.check_release import validate, write_checksums" in action
    assert action.index("validate(root, dist)") < action.index("write_checksums(dist)")
    assert action.index("write_checksums(dist)") < action.index("python desktop/scripts/build_runtime_bundle.py")
    assert "smoke_desktop_runtime.py" in action


def test_desktop_previews_use_unique_immutable_tags_and_generate_the_download_record():
    desktop = workflow("desktop-release.yml")
    assert "preview_release_suffix:" in desktop
    assert 'PREVIEW_SUFFIX="${PREVIEW_RELEASE_SUFFIX:-$RUN_ID}"' in desktop
    preview = job(desktop, "publish-preview-release")
    assert 'PREVIEW_TAG="desktop-preview-v${VERSION}-${PREVIEW_SUFFIX}"' in preview
    assert "gh release edit" not in preview
    assert "gh release upload" not in preview
    assert "--clobber" not in preview
    assert 'grep -q \'HTTP 404\'' in preview
    assert 'if gh api "repos/$GITHUB_REPOSITORY/git/ref/tags/$PREVIEW_TAG"' in preview
    assert 'repos/$GITHUB_REPOSITORY/commits/$PREVIEW_TAG' in preview
    assert 'TAG_EXISTS=false' in preview
    assert 'already exists without a published immutable release' in preview
    assert '"$SOURCE_SHA"' in preview
    assert "--preview-release-info" in preview
    assert "--tag-commit" in preview
    assert "--output docs/desktop-test-build.json" in preview
    assert "new positive numeric preview_release_suffix" in preview
    assert "run: make docs-sync" in preview
    assert "lixity-desktop-preview-docs-${{ github.run_id }}-${{ github.run_attempt }}" in preview
    assert "docs/desktop-test-build.json" in preview


def test_browser_release_gate_uses_the_shared_full_suite_command():
    source = workflow("browser.yml")
    assert "github.event_name == 'workflow_dispatch' && inputs.suites || ''" in source
    assert 'python scripts/run_browser_suites.py --only "${suite_names[@]}" --jobs 3' in source
    assert "LIXITY_BROWSER_FULL=1 python scripts/run_browser_suites.py" in source
    assert "fromJson('[1, 2, 3, 4, 5, 6]')" in source
    assert '--shard "$SHARD/6"' in source


def test_source_gate_runs_wheel_smoke_on_each_python_matrix_version():
    gate = job(workflow("tests.yml"), "check")
    assert "scripts/check_release.py --build --smoke" in gate
    assert "--install-report" in gate
    assert "name: verified-release-candidate" in gate
    assert "inputs.stage_candidate && matrix.python-version == '3.12'" in gate
    assert "stage_candidate: true" in job(workflow("rc.yml"), "source_checks")


def test_release_candidate_workflow_qualifies_source_browser_and_native_before_tagging():
    source = workflow("rc.yml")
    assert "workflow_dispatch:" in source
    assert re.search(r"(?m)^      expected_sha:\s*$", source)
    preflight = job(source, "preflight")
    assert "--source-only --require-release-notes" in preflight
    assert '"$GITHUB_SHA" != "$EXPECTED_SHA"' in preflight
    assert "EXPECTED_SHA: ${{ inputs.expected_sha }}" in preflight
    for job_name, filename in RELEASE_GATES.items():
        gate = job(source, job_name)
        assert f"uses: ./.github/workflows/{filename}" in gate
        assert "needs: preflight" in gate
        assert "continue-on-error" not in gate
        assert re.search(r"(?m)^      contents: read$", gate)
        called = workflow(filename)
        assert re.search(r"(?m)^  workflow_dispatch:\s*$", called)
        assert re.search(r"(?m)^  workflow_call:\s*$", called)
        assert re.search(r"(?m)^\s+ref: \$\{\{ github\.sha \}\}\s*$", called)
    assert "scope: full" in job(source, "native_checks")
    ready = job(source, "ready")
    assert f"needs: [{', '.join(RELEASE_GATES)}]" in ready
    for gate in RELEASE_GATES:
        assert f"${{{{ needs.{gate}.result }}}}" in ready
    assert "always()" not in ready and "continue-on-error" not in ready
    assert "name: verified-release-candidate" in ready
    assert "skip-decompress: true" in ready
    assert 'python -m zipfile -e "$RUNNER_TEMP/candidate-archive/"* .release-candidate' in ready
    assert ready.index("scripts/release_channels.py validate-rc-artifacts") < ready.index("actions/attest@")
    assert '--expected-commit "$GITHUB_SHA"' in ready
    assert "--dist .release-candidate/dist --sbom .release-candidate/lixity-release.cdx.json" in ready
    assert "subject-path: .release-candidate/dist/*" in ready
    assert "sbom-path: .release-candidate/lixity-release.cdx.json" in ready
    assert ready.count("if: github.ref == 'refs/heads/main'") == 2


def test_release_checks_install_synthetic_audio_prerequisites():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert any(re.match(r"numpy(?:[<>=!~; ]|$)", dep, re.IGNORECASE)
               for dep in project["project"]["optional-dependencies"]["dev"])
    source = workflow("tests.yml")
    assert 'python -m pip install ".[dev]"' in source
    assert re.search(r"apt-get install -y [^\n]*\bffmpeg\b", source)
    browser = workflow("browser.yml")
    assert 'python -m pip install ".[dev]"' in browser
    assert re.search(r"npm install --no-save [^\n]*\baxe-core@", browser)


def test_native_scope_validation_rejects_unknown_scopes_before_pytest():
    source = workflow("research-platforms.yml")
    assert "NATIVE_SCOPE: ${{ inputs.scope }}" in source
    assert "run: python scripts/run_native_tests.py" in source
    result = subprocess.run(  # noqa: S603 - checked-in workflow command, fixed interpreter
        [sys.executable, str(ROOT / "scripts/run_native_tests.py"), "--collect-only"],
        env={**os.environ, "NATIVE_SCOPE": "invalid"}, cwd=ROOT,
        text=True, capture_output=True, check=False, timeout=10,
    )
    assert result.returncode == 2
    assert "Unsupported native check scope: invalid" in result.stderr
    assert not result.stdout
    callable_inputs = source.split("  workflow_call:", 1)[1].split("permissions:", 1)[0]
    assert "type: string" in callable_inputs and "default: full" in callable_inputs
    assert "group: research-platforms-" in source


def test_ruff_hook_uses_the_dev_dependency_version():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    dependency = next(item for item in project["project"]["optional-dependencies"]["dev"]
                      if item.startswith("ruff=="))
    config = (ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    hook = re.search(r"(?m)^  - repo: https://github\.com/astral-sh/ruff-pre-commit\n    rev: v(\S+)$", config)
    assert hook and f"ruff=={hook.group(1)}" == dependency
