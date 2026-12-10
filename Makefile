.PHONY: help install install-dev
.PHONY: test browser-tools browser browser-changed
.PHONY: browser-full lint typecheck workflow-check check fast-check audit
.PHONY: build github-check rc-gate rc-verify release-check release-rehearsal release-prepare release-verify release-tools-ready
.PHONY: screenshots videos videos-manifest videos-fetch videos-upload website-media share-cards video-review mcp-check examples brand-assets media
.PHONY: clean-caches clean docs-check docs-generated-check docs-sync pages-preview pages-deploy
.PHONY: pages-verify macos-desktop-rollout macos-desktop-verify
.PHONY: desktop-native-check run start serve stop restart status doctor

PYTHON ?= python3
VENV ?= .venv
VPY := $(VENV)/bin/python
AUDIT_PYTHON ?= $(VPY)
RELEASE_DIST ?= dist
SCRIPT_PYTHON := $(if $(wildcard $(VPY)),$(VPY),$(PYTHON))
RUFF_CACHE ?= .ruff_cache
MYPY_CACHE ?= .mypy_cache
PYTEST_CACHE ?= .pytest_cache
PYTEST_FLAGS := -W error -q -p no:asyncio -o "cache_dir=$(PYTEST_CACHE)"
ACTIONLINT ?= actionlint
BROWSER_JOBS ?= $(shell (nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 4) | awk '{j=int($$1/2); if(j<2)j=2; if(j>8)j=8; print j}')
BROWSER_TOOLS_DIR ?= $(HOME)/.local/share/lixity/browser-tools
PLAYWRIGHT_VERSION ?= 1.65.2
AXE_CORE_VERSION ?= 4.14.1
PYTEST_ARGS ?= -n auto

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
	  awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-16s\033[0m %s\n", $$1, $$2}'

install: ## Create .venv and install the local CLI/API without dev tools
	$(PYTHON) -m venv "$(VENV)"
	"$(VPY)" -m pip install -e .
	"$(VPY)" -m pip check
	"$(VPY)" -m lixity.cli --version

install-dev: ## Create .venv and install with dev extras
	$(PYTHON) -m venv "$(VENV)"
	"$(VPY)" -m pip install -e ".[dev]"
	"$(VPY)" -m pip check
	"$(VPY)" -m lixity.cli --version

test: ## Run the full test suite (warnings as errors, slowest cases reported)
	PYTHONPATH="$(CURDIR)/src" "$(VPY)" -m pytest $(PYTEST_FLAGS) --durations=15 $(PYTEST_ARGS)

browser-tools: ## Install isolated versioned Playwright, Chromium and axe-core
	npm install --prefix "$(BROWSER_TOOLS_DIR)" playwright@$(PLAYWRIGHT_VERSION) axe-core@$(AXE_CORE_VERSION)
	PLAYWRIGHT_BROWSERS_PATH="$(BROWSER_TOOLS_DIR)/browsers" "$(BROWSER_TOOLS_DIR)/node_modules/.bin/playwright" install chromium

browser: ## Run the everyday browser checks (needs Node and Playwright)
	$(SCRIPT_PYTHON) scripts/run_browser_suites.py --group fast --jobs $(BROWSER_JOBS)

browser-changed: ## Run only the browser suites for modified paths (safe fallback to full)
	$(SCRIPT_PYTHON) scripts/run_browser_suites.py --changed --jobs $(BROWSER_JOBS)

browser-full: ## Run every browser suite with the full locale/theme/pointer matrix before a release
	LIXITY_BROWSER_FULL=1 $(SCRIPT_PYTHON) scripts/run_browser_suites.py --jobs $(BROWSER_JOBS) $(BROWSER_ARGS)

lint: ## Ruff lint (src, tests, scripts)
	RUFF_CACHE_DIR="$(RUFF_CACHE)" "$(VPY)" -m ruff check src tests scripts

typecheck: ## mypy --strict on the package
	MYPY_CACHE_DIR="$(MYPY_CACHE)" "$(VPY)" -m mypy --strict src

workflow-check: ## Lint GitHub workflows (needs actionlint; override ACTIONLINT for its path)
	"$(ACTIONLINT)" .github/workflows/*.yml

audit: ## Dependency audit baseline (needs Python 3.11+ with pip-audit)
	"$(AUDIT_PYTHON)" -m pip_audit . --progress-spinner off --strict

check: lint typecheck test ## Canonical local source checks: Ruff, strict mypy and the full test suite

fast-check: lint typecheck docs-generated-check ## Quick pre-commit check without full pytest (~5s)

build: ## Build fresh source-verified sdist + wheel and checksums into dist/
	$(VPY) scripts/check_release.py --build --dist "$(RELEASE_DIST)"

release-check: ## Validate the tag first, then test once, check generated docs, audit and verify artifacts
	@test -n "$(RELEASE_TAG)" || (echo "Set RELEASE_TAG=vX.Y.Z to match the source version"; exit 1)
	$(VPY) scripts/check_release.py --source-only --require-release-notes --tag "$(RELEASE_TAG)"
	@commit=$$(git rev-parse --verify HEAD) && \
		status=$$(git status --porcelain=v1 --untracked-files=all --ignore-submodules=none) && \
		{ test -z "$$status" || { echo "Use a clean checkout for release-check." >&2; exit 1; }; } && \
		$(MAKE) check docs-generated-check audit && \
		$(VPY) scripts/run_release_rehearsal.py --expected-commit "$$commit" \
		--tag "$(RELEASE_TAG)" --dist "$(RELEASE_DIST)" --jobs "$(BROWSER_JOBS)"

release-rehearsal: ## Run author journeys, compare corpus measurements and smoke-install a candidate locally
	$(VPY) scripts/run_release_rehearsal.py --jobs "$(BROWSER_JOBS)" $(REHEARSAL_ARGS)

release-tools-ready:
	@$(SCRIPT_PYTHON) -c 'import sys; sys.version_info >= (3, 10) or sys.exit("Release tooling requires Python 3.10 or newer. Set PYTHON to a supported interpreter or VENV to its environment.")'

release-prepare: release-tools-ready ## Prepare a new release: bump version, draft notes, sync docs (make release-prepare VERSION=X.Y.Z)
	@test -n "$(VERSION)" || (echo "Set VERSION=X.Y.Z (e.g. make release-prepare VERSION=0.8.1)"; exit 1)
	PYTHONPATH=src $(SCRIPT_PYTHON) scripts/prepare_release.py "$(VERSION)" $(if $(RELEASE_DATE),--release-date "$(RELEASE_DATE)")

github-check: release-tools-ready ## Inspect gh CLI, attestation support, worktrees and optional RELEASE_TAG channel state
	$(SCRIPT_PYTHON) scripts/release_channels.py doctor --root . --repo mfahsold/lixity $(if $(RELEASE_TAG),--tag "$(RELEASE_TAG)",)

rc-gate: release-tools-ready ## Qualify this commit on remote main before tagging (RELEASE_TAG=vX.Y.Z)
	@test -n "$(RELEASE_TAG)" || (echo "Set RELEASE_TAG=vX.Y.Z to qualify a release candidate"; exit 1)
	$(SCRIPT_PYTHON) scripts/check_release.py --source-only --require-release-notes --tag "$(RELEASE_TAG)"
	@commit=$$(git rev-parse --verify HEAD) && \
		env -u GH_TOKEN -u GITHUB_TOKEN -u GIT_ASKPASS -u SSH_ASKPASS gh workflow run rc.yml \
		--repo mfahsold/lixity --ref main --raw-field expected_sha="$$commit"

rc-verify: release-tools-ready ## Check the hosted result and artifact availability for this commit (RELEASE_TAG=vX.Y.Z)
	@test -n "$(RELEASE_TAG)" || (echo "Set RELEASE_TAG=vX.Y.Z to check a release candidate"; exit 1)
	@commit=$$(git rev-parse --verify HEAD) && \
		$(SCRIPT_PYTHON) scripts/release_channels.py verify-rc --root . --tag "$(RELEASE_TAG)" \
		--expected-commit "$$commit" --repo mfahsold/lixity

RELEASE_VERIFY_ROOT ?= .

release-verify: release-tools-ready ## Verify a published release (RELEASE_TAG=vX.Y.Z, optionally RELEASE_VERIFY_ARGS)
	@test -n "$(RELEASE_TAG)" || (echo "Set RELEASE_TAG=vX.Y.Z to verify a published release"; exit 1)
	@commit=$$(git -C "$(RELEASE_VERIFY_ROOT)" rev-parse --verify "$(RELEASE_TAG)^{commit}") && \
		$(SCRIPT_PYTHON) scripts/release_channels.py verify-release --root "$(RELEASE_VERIFY_ROOT)" --tag "$(RELEASE_TAG)" --expected-commit "$$commit" --repo mfahsold/lixity --dist "$(or $(RELEASE_VERIFY_DIR),dist-verified)" --check-zenodo $(if $(PAGES_BASE_URL),--base-url "$(PAGES_BASE_URL)") $(RELEASE_VERIFY_ARGS)

screenshots: ## Regenerate docs/screenshots (needs headless Chromium)
	PYTHONPATH=src $(VPY) scripts/make_screenshots.py

videos: ## Regenerate public walkthrough media locally (needs Chromium, FilmCraft and FFmpeg)
	PYTHONPATH=src $(VPY) scripts/make_screenshots.py --video
	PYTHONPATH=src $(VPY) scripts/make_videos.py

videos-manifest: ## Update docs/videos/manifest.json checksums from local rendered video binaries
	$(SCRIPT_PYTHON) scripts/media_assets.py manifest

videos-fetch: ## Download and SHA-256-verify offloaded video binaries from GitHub Releases
	$(SCRIPT_PYTHON) scripts/media_assets.py fetch --verify

videos-upload: ## Upload rendered video binaries to the media-assets GitHub Release and verify URLs
	$(SCRIPT_PYTHON) scripts/media_assets.py upload

website-media: ## Refresh localized screenshots, share cards and tours from the built demos
	PYTHONPATH=src $(VPY) scripts/make_screenshots.py --locale all
	$(MAKE) share-cards
	PYTHONPATH=src $(VPY) scripts/make_videos.py --localized-tour
	$(MAKE) docs-sync

share-cards: ## Render localized link previews from the current homepage copy and screenshots
	PYTHONPATH=src $(VPY) scripts/make_screenshots.py --share-cards

video-review: ## Decode receipt-matched product tour samples into local contact sheets
	$(SCRIPT_PYTHON) scripts/review_product_tour.py

mcp-check: ## Verify the local stdio MCP handshake and read-only tools (optional MCP_CHECK_ARGS)
	PYTHONPATH=src $(VPY) scripts/check_local_mcp.py $(MCP_CHECK_ARGS)

examples: ## Regenerate the published example reports and their PDFs
	PYTHONPATH=src $(VPY) scripts/build_examples.py

brand-assets: ## Regenerate multi-size/multi-format brand icons and favicon from docs/assets/mark.svg
	$(SCRIPT_PYTHON) scripts/build_brand_assets.py

media: ## Regenerate all brand assets, screenshots, videos and published examples
	$(MAKE) brand-assets
	$(MAKE) screenshots
	$(MAKE) examples
	$(MAKE) videos
	$(MAKE) website-media

docs-generated-check: ## Check generated version pins, public pages, blog feed and metric references
	PYTHONPATH=src $(SCRIPT_PYTHON) scripts/sync_docs.py --all --check

docs-check: docs-generated-check ## Standalone documentation checks, including staged-site links and generated content
	PYTHONPATH=src "$(VPY)" -m pytest $(PYTEST_FLAGS) tests/test_pages.py tests/test_guide_markdown.py tests/test_documentation.py $(PYTEST_ARGS)

docs-sync: ## Regenerate committed public pages, blog feed, metric references and version pins
	PYTHONPATH=src $(SCRIPT_PYTHON) scripts/sync_docs.py --all

MACOS_DMG ?= 0

macos-desktop-rollout: ## Build, verify and install the local macOS desktop app (set MACOS_DMG=1 to also build DMG)
	$(SCRIPT_PYTHON) desktop/scripts/build_macos_app.py --offline $(if $(filter 1,$(MACOS_DMG)),--dmg) --update-installed

macos-desktop-verify: ## Verify the installed macOS app signature and bundled runtime
	codesign --verify --deep --strict /Applications/Lixity.app
	$(SCRIPT_PYTHON) desktop/scripts/smoke_desktop_runtime.py /Applications/Lixity.app/Contents/Resources/runtime

desktop-native-check: ## Run Rust tests, Clippy and the native WebView smoke
	cargo test --locked --manifest-path desktop/Cargo.toml --all-targets
	cargo clippy --locked --manifest-path desktop/Cargo.toml --all-targets -- -D warnings
	cargo run --locked --manifest-path desktop/Cargo.toml --features webview-smoke --example webview_smoke

pages-preview: docs-generated-check ## Serve the staged public site locally (optionally PAGES_PREVIEW_PORT=8000)
	$(SCRIPT_PYTHON) scripts/stage_pages.py --serve $(if $(PAGES_PREVIEW_PORT),"$(PAGES_PREVIEW_PORT)")

pages-deploy: docs-generated-check ## Trigger the GitHub Pages deployment workflow on main
	@git diff --quiet HEAD -- || { echo "Pages deployment requires the reviewed files to be committed." >&2; exit 1; }
	@commit=$$(git rev-parse --verify HEAD) && \
		env -u GH_TOKEN -u GITHUB_TOKEN -u GIT_ASKPASS -u SSH_ASKPASS gh workflow run pages.yml --ref main \
		--raw-field expected_sha="$$commit"

pages-verify: ## Verify that live Pages matches the checked-out commit and staged content
	@commit=$$(git rev-parse --verify HEAD) && \
		$(SCRIPT_PYTHON) scripts/release_channels.py verify-pages --root . --expected-commit "$$commit" \
		$(if $(PAGES_BASE_URL),--base-url "$(PAGES_BASE_URL)") $(if $(filter 1,$(PAGES_VERIFY_ALL)),--all-files)

clean-caches: ## Remove default checkout test, lint and coverage caches
	rm -rf -- .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage .coverage.* coverage.xml

clean: clean-caches ## Clean the checkout's Python build and default caches
	rm -rf -- build dist *.egg-info src/*.egg-info

PORT_OPTION = $(if $(strip $(LIXITY_PORT)),--port "$(LIXITY_PORT)")

run: ## Run the empty dashboard in the foreground (Ctrl+C stops it).
	"$(VPY)" -m lixity serve --no-project $(PORT_OPTION)

start: ## Start the packaged managed dashboard.
	"$(VPY)" -m lixity service start $(PORT_OPTION)

serve: start ## Compatibility alias for managed start; use run for foreground.

stop: ## Stop the managed Lixity dashboard instance.
	"$(VPY)" -m lixity service stop $(PORT_OPTION)

restart: ## Restart the managed instance with its saved startup settings.
	"$(VPY)" -m lixity service restart $(PORT_OPTION)

status: ## Inspect the managed instance without modifying manuscript data.
	"$(VPY)" -m lixity service status $(PORT_OPTION)

doctor: ## Check the checkout CLI and the managed instance on LIXITY_PORT.
	"$(VPY)" -m lixity doctor $(PORT_OPTION)
