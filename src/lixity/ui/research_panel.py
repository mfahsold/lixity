"""Reusable research manager panel (sources, search, dossiers, claims, decisions, grounding)."""

from __future__ import annotations

from collections.abc import Mapping

from ..site import docs_url
from .components import (
    checkbox_field,
    empty_aware_multiselect,
    esc,
    help_term,
    label,
    loading_state,
    panel_label,
    select_control,
    status_banner,
    tag_input_with_suggestions,
    template_preset_bar,
    ui_icon,
)
from .components import (
    form_field as shared_form_field,
)


def render_research_panel(
    labels: Mapping[str, str] | None = None,
    *,
    research_context_token: str = "",
    read_only: bool = False,
) -> str:
    """Renders the local research archive panel and its tab panes."""

    return _ResearchPanel(labels, read_only).render(research_context_token)


class _ResearchPanel:
    def __init__(self, labels: Mapping[str, str] | None, read_only: bool) -> None:
        self.labels = labels
        self.L = panel_label(labels)
        self.read_only = read_only
        self.parts: list[str] = []

    def form_field(self, identifier: str, key: str, control: str) -> str:
        return shared_form_field(identifier, self.L(key), control, extra_class="research-form-field")

    @staticmethod
    def pane(key: str) -> str:
        visibility = "" if key == "dossiers" else ' style="display:none;"'
        utility = key in ("search", "review", "grounding")
        return (
            f'<div class="{"research-tool-pane" if utility else "research-tab-pane"}" id="rtab-{key}" '
            f'role="{"region" if utility else "tabpanel"}" '
            f'{"data-requires-live " if key in ("search", "grounding") else ""}'
            f'aria-labelledby="{"research-tool-title" if utility else "research-tab-" + key}" tabindex="0"{visibility}>'
        )

    def render(self, research_context_token: str) -> str:
        parts = self.parts
        self._navigation(research_context_token)
        self._initialization()
        self._sources()
        self._local_import()
        self._search()
        self._dossier_editor()
        self._dossier_drafts()
        self._dossier_collection()
        self._claim_navigation()
        self._claim_editor()
        self._evidence()
        self._relations()
        self._timeline(bool(research_context_token))
        self._decisions()
        self._review()
        self._terms()
        self._term_variants()
        self._grounding()
        self._setup()
        parts.append(status_banner("research-status-bar", tag="div"))
        parts.append("</section>")

        return "".join(parts)

    def _navigation(self, research_context_token: str) -> None:
        parts = self.parts
        L = self.L
        read_only = self.read_only
        parts.append(
            f'<section class="panel controls" id="research-manager" data-research-token="{esc(research_context_token)}">'
        )
        parts.append(f'<h2 id="research-panel-title">{L("research_panel")}</h2>')
        parts.append('<div class="row row-between m-0">')
        parts.append(
            f'<p class="ctl-note m-0" id="research-hint">{L("site_research_hint" if read_only else "research_hint")}</p>'
        )
        parts.append(
            f'<span class="ctl-status loading fw-medium" id="r-active-root">{L("research_loading")}</span>'
        )
        parts.append("</div>")

        parts.append(
            f'<button type="button" class="ctl" id="research-revision-batch-review" data-requires-write hidden>{L("research_revision_batch_review")}</button>'
        )
        parts.append('<div class="row research-tools-entry" id="research-tools-entry">')
        for tool, key, help_key, icon in (
            ("search", "research_tools_search", "research_tools_search_help", "search"),
            ("review", "research_tools_review", "research_tools_review_help", "check-circle"),
        ):
            parts.append(
                f'<button type="button" class="ctl" id="research-tab-{tool}" data-rtab="{tool}" '
                f'{"data-requires-live " if tool == "search" else ""}'
                f'title="{L(key)}" data-help="{L(help_key)}" '
                f'aria-controls="rtab-{tool}" aria-expanded="false">{ui_icon(icon, size=15)}<span>{L(key)}</span></button>'
            )
        parts.append('</div>')
        parts.append(
            '<section id="research-tool-host" class="research-tool-host" aria-labelledby="research-tool-title" hidden>'
            '<div class="row row-between research-tool-heading">'
            '<h3 id="research-tool-title" class="section-heading" tabindex="-1"></h3>'
            f'<button type="button" class="ctl" id="research-tool-close" title="{L("research_tools_close")}" '
            f'data-help="{L("research_tools_close_help")}" aria-keyshortcuts="Escape">'
            f'{ui_icon("arrow-left", size=15)}<span data-research-tool-close-label>{L("research_tools_close")}</span></button>'
            '</div></section>'
        )
        parts.append('<div class="research-navigation" id="research-navigation">')
        parts.append(
            f'<button type="button" class="ctl research-navigation-control" '
            f'id="research-navigation-previous" aria-controls="research-tabs" '
            f'aria-label="{L("research_navigation_previous")}" title="{L("research_navigation_previous")}" '
            f'data-help="{L("research_navigation_previous")}" hidden>&lsaquo;</button>'
        )
        parts.append(
            '<div class="row research-tabs" id="research-tabs" role="tablist" aria-labelledby="research-panel-title">'
        )
        primary_keys = ("dossiers", "claims", "timeline", "decisions", "sources")
        tab_groups = {key: "corpus" if key == "sources" else "knowledge" for key in primary_keys}
        for key in primary_keys:
            selected = key == "dossiers"
            parts.append(
                f'<button type="button" class="ctl{" active" if selected else ""}" '
                f'id="research-tab-{key}" data-rtab="{key}" data-tab-group="{tab_groups[key]}" role="tab" '
                f'{"data-requires-live " if key in ("search", "grounding") else ""}aria-controls="rtab-{key}" aria-selected="{str(selected).lower()}" '
                f'data-help="{L("research_tab_" + key + "_help")}" title="{L("research_tab_" + key)}" '
                f'tabindex="{0 if selected else -1}">{L("research_tab_" + key)}</button>'
            )
        parts.append("</div>")
        parts.append(
            f'<button type="button" class="ctl research-navigation-control" '
            f'id="research-navigation-next" aria-controls="research-tabs" '
            f'aria-label="{L("research_navigation_next")}" title="{L("research_navigation_next")}" '
            f'data-help="{L("research_navigation_next")}" hidden>&rsaquo;</button></div>'
        )

    def _initialization(self) -> None:
        parts = self.parts
        L = self.L
        labels = self.labels
        form_field = self.form_field
        parts.append(
            '<div id="research-init-box" data-requires-write class="ctl-group" style="display:none;">'
        )
        parts.append(
            f'<span class="ctl-label">{help_term(labels, "research_init", L("research_not_initialized"))}</span>'
        )
        parts.append(f'<p class="ctl-note">{L("research_init_note")}</p>')
        parts.append('<div class="row">')
        parts.append(form_field("r-init-title", "research_project_title",
                                f'<input class="ctl" id="r-init-title" placeholder="{L("research_project_title")}"/>'))
        parts.append(
            f'<button class="ctl primary" id="r-init-btn">{L("research_init_action")}</button>'
        )
        parts.append("</div>")
        parts.append("</div>")

    def _sources(self) -> None:
        parts = self.parts
        L = self.L
        pane = self.pane
        read_only = self.read_only
        parts.append(pane("sources"))
        parts.append(f'<h3 class="section-heading">{L("research_tab_sources")}</h3>')
        parts.append('<button type="button" class="ctl mb-2" id="research-source-add" '
                     f'aria-controls="r-local-import" data-requires-write>{L("research_tools_source_add")}</button>')
        parts.append(
            f'<p class="ctl-note">{L("site_research_hint" if read_only else "research_captures_hint")}</p>'
        )
        parts.append('<details class="settings-advanced" id="zotero-box" data-requires-write>')
        parts.append(f'<summary>{L("research_capture_zotero")}</summary><div class="ctl-group">')
        parts.append(f'<p class="ctl-note" id="r-zotero-intro">{L("zotero_intro")}</p>')
        parts.append('<div class="row">')
        parts.append(f'<label for="r-zotero-library">{L("zotero_library")}</label>')
        parts.append('<input class="ctl" id="r-zotero-library" value="users/0" placeholder="users/0"/>')
        parts.append(
            f'<button type="button" class="ctl" id="r-zotero-collections">{L("zotero_collections")}</button>'
        )
        parts.append(
            f'<select class="ctl" id="r-zotero-collection" aria-label="{L("zotero_all")}"><option value="">{L("zotero_all")}</option></select>'
        )
        parts.append('</div><div class="row">')
        parts.append(
            f'<input class="ctl grow" type="search" id="r-zotero-query" aria-label="{L("research_search_query")}" '
            f'aria-describedby="r-zotero-intro" placeholder="{L("research_search_query")}"/>'
        )
        parts.append(
            f'<button type="button" class="ctl primary" id="r-zotero-browse">{L("zotero_browse")}</button>'
        )
        parts.append("</div>")
        parts.append(
            checkbox_field(
                '<input type="checkbox" id="r-zotero-retention"/>', L("research_retention_zotero")
            )
        )
        parts.append('<div id="r-zotero-results" aria-live="polite"></div></div></details>')

    def _local_import(self) -> None:
        parts = self.parts
        L = self.L
        labels = self.labels
        form_field = self.form_field
        parts.append('<details class="settings-advanced" id="r-local-import" data-requires-write>')
        parts.append(f"<summary>{L('research_import_alternative')}</summary>")

        parts.append('<div class="ctl-group">')
        parts.append('<div class="row mb-2">')
        parts.append(form_field("r-ingest-file", "research_source_file",
                                '<input class="ctl" type="file" id="r-ingest-file" accept=".txt,.md,.text,.pdf"/>'))
        parts.append(f'<button type="button" class="ctl" id="r-ingest-file-clear" hidden disabled>{L("research_clear_file")}</button>')
        parts.append("</div>")
        parts.append('<details class="research-details" id="r-ingest-options">')
        parts.append(f'<summary>{L("optional_details")}</summary><div class="row">')
        parts.append(form_field("r-ingest-title", "research_source_title",
                                f'<input class="ctl field-narrow" id="r-ingest-title" placeholder="{L("research_source_title")}"/>'))
        parts.append(
            form_field(
                "r-ingest-tags",
                "research_tags",
                tag_input_with_suggestions(
                    "r-ingest-tags",
                    L("research_tags_example"),
                    "r-ingest-tag-suggestions",
                ),
            )
        )
        parts.append("</div>")
        parts.append(f'<label for="r-ingest-origin-url">{L("ctx_origin_url")}</label>')
        parts.append(
            '<input class="ctl full-width my-1" type="url" id="r-ingest-origin-url" maxlength="2000" aria-describedby="r-ingest-origin-help" placeholder="https://example.org/source"/>'
        )
        parts.append(
            f'<p class="ctl-note" id="r-ingest-origin-help">{L("research_origin_url_help")}</p>'
        )
        parts.append("</details>")
        parts.append('<div class="row mb-2" id="r-ocr-diagnostic-box" style="display:none;"></div>')
        parts.append('<div class="row mb-2">')
        parts.append(form_field("r-ingest-text", "research_source_text",
                                f'<textarea class="ctl full-width" id="r-ingest-text" placeholder="{L("research_source_text")}" rows="3"></textarea>'))
        parts.append("</div>")
        parts.append('<div class="row">')
        parts.append(
            checkbox_field(
                f'<input type="checkbox" id="r-ingest-retention" data-help="{L("help_research_ingest")}"/>',
                f"<span>{L('research_retention')}</span>",
            )
        )
        parts.append(
            f'<button class="ctl primary" id="r-ingest-btn">{L("research_ingest_action")}</button>'
        )
        parts.append("</div>")
        parts.append("</div>")
        parts.append("</details>")
        parts.append(
            f'<input class="ctl full-width mb-2" type="search" id="r-filter-sources" '
            f'aria-label="{L("research_filter_sources")}" placeholder="{L("research_filter_sources")}" '
            f'data-help="{L("research_filter_sources_help")}" title="{L("research_filter_sources")}" aria-keyshortcuts="Escape"/>'
        )
        parts.append('<p class="ctl-note" id="r-filter-sources-status" aria-live="polite" hidden></p>')
        parts.append('<div class="research-tags mb-2" id="r-filter-sources-tags" hidden></div>')
        parts.append(
            f'<div id="research-sources-list">{loading_state(label(labels, "research_loading"))}</div>'
        )
        parts.append('<div class="row mt-2" id="research-sources-more" hidden></div>')
        parts.append("</div>")

    def _search(self) -> None:
        parts = self.parts
        L = self.L
        pane = self.pane
        parts.append(pane("search"))
        parts.append(f'<form class="ctl-group" id="research-search-form" role="search" '
                     f'aria-label="{L("research_tools_search")}">')
        parts.append(
            f'<label class="ctl-label" for="r-search-query" data-help="{L("help_research_search")}">'
            f'{L("research_search_heading")}</label>'
            f'<span class="sr-only" id="research-search-scope-help">{L("research_search_query_help")}</span>'
        )
        parts.append('<div class="row">')
        parts.append(
            f'<input class="ctl" type="search" id="r-search-query" aria-describedby="research-search-scope-help" '
            f'placeholder="{L("research_search_query")}" '
            f'data-help="{L("research_search_query_help")}" aria-keyshortcuts="Enter"/>'
        )
        parts.append(
            f'<select class="ctl" id="r-search-scope" aria-label="{L("research_search_scope")}" '
            f'title="{L("research_search_scope")}" data-help="{L("research_search_scope_help")}">'
        )
        for scope, scope_label in (
            ("all", "research_search_all"),
            ("sources", "research_tab_sources"),
            ("dossiers", "research_tab_dossiers"),
            ("claims", "research_tab_claims"),
            ("decisions", "research_tab_decisions"),
        ):
            parts.append(f'<option value="{scope}">{L(scope_label)}</option>')
        parts.append("</select>")
        parts.append(
            f'<button type="submit" class="ctl primary" id="r-search-btn" '
            f'title="{L("research_search_action")}" data-help="{L("research_search_action_help")}" '
            f'aria-controls="research-search-results" aria-keyshortcuts="Enter">'
            f'{ui_icon("search", size=15)}<span>{L("research_search_action")}</span></button>'
        )
        parts.append("</div>")
        parts.append("</form>")
        parts.append(f'<p class="ctl-note">{L("research_search_hint")}</p>')
        parts.append(status_banner("research-search-status", css_class="sr-only"))
        parts.append('<div id="research-search-results"></div>')
        parts.append("</div>")

    def _dossier_editor(self) -> None:
        parts = self.parts
        L = self.L
        labels = self.labels
        form_field = self.form_field
        pane = self.pane
        parts.append(pane("dossiers"))
        parts.append('<details class="research-composer" id="r-dos-composer" data-requires-write '
                     'data-research-nav-section data-research-nav-label="research_nav_new_dossier" '
                     'data-research-nav-icon="pen-line" data-research-nav-help="help_research_dossier">')
        parts.append(
            f'<summary data-help="{L("help_research_dossier")}">{L("research_dossier_heading")}</summary><div class="ctl-group research-composer-body">'
        )
        parts.append(
            template_preset_bar(
                "r-dos-templates",
                L("research_dossier_templates"),
                "r-dos-body",
                [
                    (label(labels, "research_tpl_character"), label(labels, "research_tpl_character_tag"), label(labels, "research_tpl_character_body")),
                    (label(labels, "research_tpl_place"), label(labels, "research_tpl_place_tag"), label(labels, "research_tpl_place_body")),
                    (label(labels, "research_tpl_object"), label(labels, "research_tpl_object_tag"), label(labels, "research_tpl_object_body")),
                    (label(labels, "research_tpl_scene"), label(labels, "research_tpl_scene_tag"), label(labels, "research_tpl_scene_body")),
                    (label(labels, "research_tpl_fact"), label(labels, "research_tpl_fact_tag"), label(labels, "research_tpl_fact_body")),
                ],
                tag_input_id="r-dos-tags",
            )
        )
        parts.append('<div class="row mb-2">')
        parts.append(
            form_field(
                "r-dos-title",
                "research_dossier_title",
                f'<input class="ctl" id="r-dos-title" placeholder="{L("research_dossier_title")}"/>',
            )
        )
        parts.append("</div>")
        parts.append('<details class="research-details" id="r-dos-options">')
        parts.append(f'<summary>{L("optional_details")}</summary><div class="row">')
        parts.append(
            form_field(
                "r-dos-tags",
                "research_tags",
                tag_input_with_suggestions(
                    "r-dos-tags",
                    L("research_tags"),
                    "r-dos-tag-suggestions",
                ),
            )
        )
        parts.append(
            form_field(
                "r-dos-eids",
                "research_passages",
                empty_aware_multiselect(
                    "r-dos-eids",
                    "r-dos-eids-empty",
                    L("research_passages_empty_hint"),
                    help_text=L("help_research_passage"),
                ),
            )
        )
        parts.append("</div></details>")
        parts.append('<div class="row mb-2">')
        parts.append(
            form_field(
                "r-dos-body",
                "research_dossier_body",
                f'<textarea class="ctl" id="r-dos-body" placeholder="{L("research_dossier_body")}" rows="4"></textarea>',
            )
        )
        parts.append("</div>")
        parts.append('<div id="r-dos-geography-host"></div>')
        parts.append('<div class="row">')
        parts.append(
            f'<button type="button" class="ctl primary" id="r-dos-create-btn">{L("research_dossier_action")}</button>'
        )
        parts.append(
            f'<button type="button" class="ctl" id="r-dos-discard-btn">{L("research_dossier_draft_revision_discard")}</button>'
        )
        parts.append(
            f'<button type="button" class="ctl" data-close-disclosure="r-dos-composer">{L("disclosure_collapse")}</button>'
        )
        parts.append("</div>")
        parts.append("</div>")
        parts.append("</details>")

    def _dossier_drafts(self) -> None:
        parts = self.parts
        L = self.L
        form_field = self.form_field
        read_only = self.read_only
        parts.append('<details class="research-composer" id="r-dos-drafts-box" data-requires-write data-requires-live '
                     'data-research-nav-section data-research-nav-label="research_nav_draft_dossier" '
                     'data-research-nav-icon="sparkles" data-research-nav-help="research_dossier_draft_help">')
        parts.append(
            f'<summary>{L("research_dossier_draft_heading")}</summary><div class="ctl-group research-composer-body">'
        )
        draft_guide = docs_url("guides/research-pdf.html#dossiers-and-decisions")
        parts.append(
            f'<p class="ctl-note ctl-guidance" id="r-manuscript-drafts-help">{L("research_dossier_draft_help")} '
            f'<a href="{draft_guide}" target="_blank" rel="noopener">'
            f'{L("research_dossier_draft_guide")}</a></p>'
        )
        parts.append(f'<div class="chip-row" role="group" aria-label="{L("research_dossier_draft_heading")}">')
        parts.append(
            f'<button type="button" class="ctl ctl-choice primary" aria-pressed="false" '
            f'aria-describedby="r-manuscript-drafts-help" id="r-manuscript-dossier-btn">{L("research_dossier_draft_load")}</button>'
            f'<button type="button" class="ctl ctl-choice" aria-pressed="false" '
            f'aria-describedby="r-manuscript-drafts-help" data-draft-load-existing>{L("research_dossier_draft_load_existing")}</button>'
        )
        parts.append("</div>")
        parts.append(status_banner("r-manuscript-drafts-status", hidden=True))
        parts.append('<div id="r-manuscript-drafts"></div>')
        if not read_only:
            parts.append(
                f'<details id="r-passage-suggestions" class="research-composer">'
                f'<summary>{L("research_passage_suggestions")}</summary>'
                f'<p class="ctl-note">{L("research_passage_suggestions_help")}</p>'
                '<form id="r-passage-suggestions-form" class="research-composer-body">'
                '<div class="row wrap gap-2">'
            )
            parts.extend(
                form_field(
                    f"r-passage-{field}", f"research_passage_{field}",
                    f'<input class="ctl" id="r-passage-{field}" type="number" min="1" step="1"'
                    f'{" required" if field == "start" else ""}>',
                )
                for field in ("start", "end")
            )
            parts.append(form_field(
                "r-passage-kind", "research_passage_kind",
                '<select class="ctl" id="r-passage-kind">' + "".join(
                    f'<option value="{kind}">{L("research_passage_kind_" + kind)}</option>'
                    for kind in ("location", "character", "relocation")
                ) + '</select>',
            ))
            parts.append(form_field(
                "r-passage-model", "research_passage_model",
                '<input class="ctl" id="r-passage-model" type="text" maxlength="160" required autocomplete="off">',
            ))
            parts.append(
                f'</div><div class="row wrap gap-2">'
                f'<button type="button" class="ctl" id="r-passage-from-reader">{L("research_passage_from_reader")}</button>'
                f'<button class="ctl" id="r-passage-run" type="submit">{L("research_passage_run")}</button>'
                '</div></form>'
            )
            parts.append(status_banner("r-passage-status", hidden=True))
            parts.append('<div id="r-passage-results" class="research-composer-body"></div></details>')

        parts.append("</div>")
        parts.append("</details>")

    def _dossier_collection(self) -> None:
        parts = self.parts
        L = self.L
        labels = self.labels
        form_field = self.form_field
        parts.append('<div class="row mb-2" id="r-dos-collection-bar" hidden>')
        parts.append(
            form_field(
                "r-dos-collection-select",
                "research_dossier_collection",
                select_control(
                    "r-dos-collection-select",
                    f'<option value="all">{L("research_dossier_collection_all")}</option>',
                    help_text=label(labels, "research_filter_collection_help"),
                    attributes={"title": label(labels, "research_dossier_collection")},
                ),
            )
        )
        parts.append('<span class="ctl-note" id="r-dos-collection-note" hidden></span>')
        parts.append("</div>")
        parts.append(
            '<details class="research-details mb-2" id="r-dos-collection-manage" data-requires-write '
            'data-research-nav-section data-research-nav-label="research_nav_collections" '
            'data-research-nav-icon="layout-grid" data-research-nav-help="research_dossier_collection_help">'
        )
        parts.append(
            f'<summary>{L("research_dossier_collection_manage")}</summary><div class="ctl-group research-composer-body research-collection-editor">'
        )
        parts.append('<div class="row row-between">')
        parts.append(
            f'<h3 id="r-dos-col-heading">{L("research_dossier_collection_new")}</h3>'
            f'<button type="button" class="ctl" id="r-dos-col-new-btn">{L("research_dossier_collection_new")}</button>'
        )
        parts.append('</div>')
        parts.append(f'<p class="ctl-note">{L("research_dossier_collection_help")}</p>')
        parts.append(status_banner("r-dos-col-context", css_class="ctl-status err", aria_live="", hidden=True))
        parts.append(
            form_field(
                "r-dos-col-name",
                "research_dossier_collection_name",
                f'<input class="ctl" id="r-dos-col-name" maxlength="500" required readonly placeholder="{L("research_dossier_collection_name")}"/>',
            )
        )
        parts.append('<div class="row research-collection-picker">')
        parts.append(
            form_field(
                "r-dos-col-picker",
                "research_dossier_collection_choose",
                f'<select class="ctl" id="r-dos-col-picker"><option value="">{L("research_dossier_collection_choose")}</option></select>',
            )
        )
        parts.append(f'<button type="button" class="ctl" id="r-dos-col-add-btn" disabled>{L("research_dossier_collection_add")}</button></div>')
        parts.append(f'<h4 id="r-dos-col-order-label">{L("research_dossier_collection_order")}</h4>')
        parts.append(f'<p class="ctl-note" id="r-dos-col-count" aria-live="polite">{L("research_dossier_collection_selection_empty")}</p>')
        parts.append('<ol class="research-collection-members" id="r-dos-col-members" aria-labelledby="r-dos-col-order-label"></ol>')
        parts.append(
            f'<details class="research-details" id="r-dos-col-advanced"><summary>{L("research_dossier_collection_details")}</summary>'
            f'<p class="ctl-note">{L("research_dossier_collection_id_hint")}</p>'
        )
        parts.append(form_field("r-dos-col-id", "research_dossier_collection_id", '<input class="ctl" id="r-dos-col-id" readonly/>'))
        parts.append(form_field("r-dos-col-dossiers", "research_internal_reference_label", '<textarea class="ctl" id="r-dos-col-dossiers" rows="2" readonly></textarea>'))
        parts.append('</details>')
        parts.append('<div class="row">')
        parts.append(
            f'<button type="button" class="ctl primary" id="r-dos-col-save-btn" disabled>{L("research_dossier_collection_save")}</button>'
        )
        parts.append(
            f'<button type="button" class="ctl" id="r-dos-col-delete-btn" disabled>{L("research_dossier_collection_delete")}</button>'
        )
        parts.append("</div>")
        parts.append("</div></details>")
        parts.append('<section id="research-dossier-list-section" data-research-nav-section '
                     'data-research-nav-label="research_nav_dossiers" data-research-nav-icon="archive" '
                     'data-research-nav-help="research_tab_dossiers_help">')
        parts.append(f'<h3 class="section-heading">{L("research_tab_dossiers")}</h3>')
        parts.append(
            f'<input class="ctl full-width mb-2" type="search" id="r-filter-dossiers" '
            f'aria-label="{L("research_filter_dossiers")}" placeholder="{L("research_filter_dossiers")}" '
            f'data-help="{L("research_filter_dossiers_help")}" title="{L("research_filter_dossiers")}" aria-keyshortcuts="Escape"/>'
        )
        parts.append('<p class="ctl-note" id="r-filter-dossiers-status" aria-live="polite" hidden></p>')
        parts.append('<div class="research-tags mb-2" id="r-filter-dossiers-tags" hidden></div>')
        parts.append(
            f'<div id="research-dossiers-list">{loading_state(label(labels, "research_loading"))}</div>'
        )
        parts.append('<div class="row mt-2" id="research-dossiers-more" hidden></div>')
        parts.append("</section></div>")

    def _claim_navigation(self) -> None:
        parts = self.parts
        L = self.L
        pane = self.pane
        # Tab Pane: Claims & Evidence Links
        parts.append(pane("claims"))
        parts.append(f'<p class="ctl-note" id="research-claims-intro">{L("research_claims_intro")}</p>')
        parts.append('<div class="row row-between research-claim-toolbar">')
        parts.append(
            '<div class="research-views" id="r-claim-views" role="group" aria-describedby="research-claims-intro">'
        )
        parts.append(
            f'<button type="button" class="ctl active" data-claim-view="list" aria-pressed="true" '
            f'title="{L("research_claim_view_list")}" data-help="{L("research_claims_intro")}">{L("research_claim_view_list")}</button>'
        )
        parts.append(
            f'<button type="button" class="ctl" id="r-open-timeline" data-claim-view="timeline" aria-pressed="false" '
            f'title="{L("research_claim_timeline")}" data-help="{L("research_claims_intro")}">{L("research_claim_timeline")}</button>'
        )
        parts.append("</div>")
        parts.append(
            f'<button type="button" class="ctl" id="r-claim-matrix-btn" '
            f'title="{L("research_export_matrix")}" data-help="{L("research_export_matrix")}">{L("research_export_matrix")}</button>'
        )
        parts.append("</div>")
        parts.append('<p class="ctl-note" id="r-timeline-callout" hidden></p>')
        parts.append('<div id="rtab-claims-list">')

    def _claim_editor(self) -> None:
        parts = self.parts
        L = self.L
        form_field = self.form_field
        parts.append('<div class="research-section-card">')
        parts.append('<details class="research-composer" id="r-claim-composer" data-requires-write>')
        parts.append(
            f'<summary data-help="{L("help_research_claim")}">{L("research_claim_heading")}</summary><div class="ctl-group research-composer-body">'
        )
        parts.append('    <div class="row mb-2">')
        parts.append(
            form_field(
                "r-claim-title",
                "research_claim_title",
                f'<input class="ctl" id="r-claim-title" placeholder="{L("research_claim_title")}"/>',
            )
        )
        parts.append(
            form_field(
                "r-claim-confidence",
                "research_confidence_field",
                f'<select class="ctl" id="r-claim-confidence" aria-label="{L("research_confidence_field")}" data-help="{L("help_research_confidence")}">'
                f'<option value="hypothetical">{L("research_confidence_hypothetical")}</option>'
                f'<option value="evidenced">{L("research_confidence_evidenced")}</option>'
                f'<option value="disputed">{L("research_confidence_disputed")}</option></select>',
            )
        )
        parts.append("    </div>")
        parts.append('    <div class="row mb-2">')
        parts.append(
            form_field(
                "r-claim-statement",
                "research_claim_statement",
                f'<textarea class="ctl" id="r-claim-statement" placeholder="{L("research_claim_statement")}" rows="3"></textarea>',
            )
        )
        parts.append("    </div>")
        parts.append('<details class="research-details" id="r-claim-options">')
        parts.append(f'<summary>{L("optional_details")}</summary><div class="row">')
        parts.append(
            form_field(
                "r-claim-tags",
                "research_tags",
                tag_input_with_suggestions(
                    "r-claim-tags",
                    L("research_tags"),
                    "r-claim-tag-suggestions",
                ),
            )
        )
        parts.append(
            form_field(
                "r-claim-dossier-select",
                "research_dossier",
                f'<select class="ctl" id="r-claim-dossier-select"><option value="">{L("research_no_dossier")}</option></select>',
            )
        )
        parts.append("</div>")
        parts.append('    <div class="row mb-2">')
        parts.append(
            form_field(
                "r-claim-time",
                "research_claim_time",
                f'<input class="ctl" id="r-claim-time" placeholder="{L("research_claim_time")}"/>'
                f'<span class="ctl-note">{L("research_claim_time_hint")}</span>',
            )
        )
        parts.append(
            form_field(
                "r-claim-place",
                "research_claim_place",
                f'<input class="ctl" id="r-claim-place" placeholder="{L("research_claim_place")}"/>',
            )
        )
        parts.append(
            form_field(
                "r-claim-actors",
                "research_claim_actors",
                f'<input class="ctl" id="r-claim-actors" placeholder="{L("research_claim_actors")}"/>',
            )
        )
        parts.append("    </div>")
        parts.append("</details>")
        parts.append('    <div class="row">')
        parts.append(
            f'      <button class="ctl primary" id="r-claim-create-btn">{L("research_claim_action")}</button>'
        )
        parts.append(
            f'<button type="button" class="ctl" data-close-disclosure="r-claim-composer">{L("disclosure_collapse")}</button>'
        )
        parts.append("    </div>")
        parts.append("  </div>")
        parts.append("</details>")

    def _evidence(self) -> None:
        parts = self.parts
        L = self.L
        labels = self.labels
        form_field = self.form_field
        parts.append('<details class="research-composer" id="r-link-composer" data-requires-write>')
        parts.append(
            f'<summary data-help="{L("help_research_evidence")}">{L("research_link_heading")}</summary><div class="ctl-group research-composer-body">'
        )
        parts.append(
            f'<button type="button" class="ctl" id="r-find-passage" '
            f'title="{L("research_find_passage")}" data-help="{L("research_find_passage_help")}">{L("research_find_passage")}</button>'
        )
        parts.append('    <div class="row mb-2">')
        parts.append(
            f'      <select class="ctl field-wide" id="r-link-claim-select" aria-label="{L("research_select_claim")}"><option value="">{L("research_select_claim")}</option></select>'
        )
        parts.append(
            '      <input type="hidden" id="r-link-passage-id"/>'
        )
        parts.append(
            f'      <select class="ctl" id="r-link-relation" aria-label="{L("research_relation_field")}" data-help="{L("help_research_relation")}">'
        )
        parts.append(f'        <option value="supports">{L("research_relation_supports")}</option>')
        parts.append(
            f'        <option value="contradicts">{L("research_relation_contradicts")}</option>'
        )
        parts.append(f'        <option value="qualifies">{L("research_relation_qualifies")}</option>')
        parts.append(
            f'        <option value="contextualizes">{L("research_relation_contextualizes")}</option>'
        )
        parts.append("      </select>")
        parts.append("    </div>")
        parts.append('    <div class="row mb-2">')
        parts.append(form_field("r-link-rationale", "research_link_rationale",
                                f'<input class="ctl grow" id="r-link-rationale" placeholder="{L("research_link_rationale")}"/>'))
        parts.append(
            f'      <button class="ctl primary" id="r-link-evidence-btn">{L("research_link_action")}</button>'
        )
        parts.append("    </div>")
        parts.append("  </div>")
        parts.append("</details>")
        parts.append("</div>")
        parts.append('  <div class="row mb-2" id="r-claims-filter-pills" role="group" hidden></div>')
        parts.append(
            f'  <div id="research-claims-list">{loading_state(label(labels, "research_loading"))}</div>'
        )
        parts.append('  <div class="row mt-2" id="research-claims-more" hidden></div>')

    def _relations(self) -> None:
        parts = self.parts
        L = self.L
        parts.append('<div class="ctl-group research-relation-section research-section-card">')
        parts.append(
            f'<h3>{L("research_relation_heading")}</h3><p class="ctl-note">{L("research_relation_hint")}</p>'
        )
        parts.append(
            f'<details class="research-composer" id="r-relation-composer" data-requires-write><summary>{L("research_relation_create")}</summary>'
        )
        parts.append('<form id="r-relation-form">')
        parts.append(self.form_field(
            "r-relation-type",
            "research_relation_type",
            f'<select class="ctl" id="r-relation-type"><option value="causes">{L("research_relation_causes")}</option>'
            f'<option value="precedes">{L("research_relation_precedes")}</option></select>',
        ))
        parts.append('<div class="research-relation-fields">')
        for role in ("from", "to"):
            parts.append(
                f'<div><label for="r-relation-{role}">{L("research_relation_" + role)}</label>'
            )
            parts.append(
                f'<select class="ctl" id="r-relation-{role}" required><option value="">{L("research_select_claim")}</option></select></div>'
            )
        parts.append("</div>")
        parts.append(f'<label for="r-relation-rationale">{L("research_link_rationale")}</label>')
        parts.append('<textarea class="ctl" id="r-relation-rationale" rows="2"></textarea>')
        parts.append(
            f'<p class="ctl-note" id="r-relation-compatibility">{L("research_relation_compatibility")}</p>'
        )
        parts.append(
            f'<p class="ctl-note" id="r-story-link-compatibility" hidden>{L("research_relation_story_compatibility")}</p>'
        )
        parts.append(
            f'<button type="submit" class="ctl primary" id="r-relation-save" disabled>{L("research_relation_save")}</button>'
        )
        parts.append('<p class="ctl-note" id="r-relation-status" role="status"></p></form></details>')
        parts.append(
            checkbox_field(
                '<input type="checkbox" id="r-relation-retracted"/>',
                L("research_relation_show_retracted"),
            )
        )
        parts.append('<div id="research-claim-relations" aria-live="polite"></div></div>')
        parts.append("</div>")
        parts.append("</div>")

    def _timeline(self, live: bool) -> None:
        parts = self.parts
        labels = self.labels
        pane = self.pane
        L = self.L
        # Tab Pane: Timeline (top-level direct access to recorded chronology).
        parts.append(pane("timeline"))
        visibility = "" if live else " hidden"
        parts.append(
            f'<div class="research-timeline-controls" data-requires-live{visibility}><label for="r-timeline-mode">{L("research_timeline_mode")}</label>'
            f'<select id="r-timeline-mode" class="ctl"><option value="calendar">{L("research_timeline_calendar")}</option>'
            f'<option value="story">{L("research_timeline_story")}</option>'
            f'<option value="reading">{L("research_timeline_reading")}</option></select>'
            f'<button type="button" class="ctl" id="r-add-story-link" hidden>{L("research_relation_add_precedes")}</button>'
            '</div>'
        )
        parts.append(
            f'<div id="research-claims-timeline" aria-live="polite">{loading_state(label(labels, "research_loading"))}</div>'
        )
        parts.append("</div>")

    def _decisions(self) -> None:
        parts = self.parts
        L = self.L
        labels = self.labels
        form_field = self.form_field
        pane = self.pane
        # Tab Pane: Decisions
        parts.append(pane("decisions"))
        parts.append(
            f'<p class="ctl-note" id="research-decisions-intro">{L("research_decisions_intro")}</p>'
        )
        parts.append('<details class="research-composer" id="r-decision-composer" data-requires-write>')
        parts.append(
            f'<summary data-help="{L("help_research_decision")}">{L("research_decision_heading")}</summary><div class="ctl-group research-composer-body">'
        )
        parts.append(
            template_preset_bar(
                "r-decision-templates",
                L("research_dossier_templates"),
                "r-decision-rationale",
                [
                    (label(labels, "research_tpl_character"), "", label(labels, "research_decision_tpl_character_body")),
                    (label(labels, "research_tpl_scene"), "", label(labels, "research_decision_tpl_scene_body")),
                    (label(labels, "research_tpl_fact"), "", label(labels, "research_decision_tpl_fact_body")),
                ],
            )
        )
        parts.append('    <div class="row mb-2">')
        parts.append(
            form_field(
                "r-decision-title",
                "research_decision_title",
                f'<input class="ctl" id="r-decision-title" placeholder="{L("research_decision_title")}"/>',
            )
        )
        parts.append("    </div>")
        parts.append('    <div class="row mb-2">')
        parts.append(
            form_field(
                "r-decision-rationale",
                "research_decision_rationale",
                f'<textarea class="ctl" id="r-decision-rationale" placeholder="{L("research_decision_rationale")}" rows="3"></textarea>',
            )
        )
        parts.append("    </div>")
        parts.append('<details class="research-details" id="r-decision-options">')
        parts.append(f'<summary>{L("optional_details")}</summary><div class="row">')
        parts.append(
            form_field(
                "r-decision-claim-select",
                "research_decision_claim",
                f'<select class="ctl" id="r-decision-claim-select"><option value="">{L("research_no_claim_linked")}</option></select>',
            )
        )
        parts.append(
            form_field(
                "r-decision-dossier-select",
                "research_dossier",
                f'<select class="ctl" id="r-decision-dossier-select"><option value="">{L("research_no_dossier")}</option></select>',
            )
        )
        parts.append("</div>")
        parts.append('    <div class="row mb-2">')
        parts.append(
            form_field(
                "r-decision-plot",
                "research_decision_plot",
                f'<input class="ctl" id="r-decision-plot" placeholder="{L("research_decision_plot")}"/>',
            )
        )
        parts.append("    </div>")
        parts.append('    <div class="row row-between">')
        parts.append(
            checkbox_field(
                '<input type="checkbox" id="r-decision-deviation"/>',
                f"<span>{help_term(labels, 'research_deviation', L('research_deviation_checkbox'))}</span>",
            )
        )
        parts.append("</div></details>")
        parts.append('<div class="row">')
        parts.append(
            f'      <button class="ctl primary" id="r-decision-create-btn">{L("research_decision_action")}</button>'
        )
        parts.append(
            f'<button type="button" class="ctl" data-close-disclosure="r-decision-composer">{L("disclosure_collapse")}</button>'
        )
        parts.append("    </div>")
        parts.append("  </div>")
        parts.append("</details>")
        parts.append('  <div class="row mb-2" id="r-decisions-filter-pills" role="group" hidden></div>')
        parts.append(
            f'  <div id="research-decisions-list">{loading_state(label(labels, "research_loading"))}</div>'
        )
        parts.append('  <div class="row mt-2" id="research-decisions-more" hidden></div>')
        parts.append("</div>")

    def _review(self) -> None:
        parts = self.parts
        L = self.L
        pane = self.pane
        parts.append(pane("review"))
        parts.append('<section id="research-editorial-review-section" data-research-nav-section '
                     'data-research-nav-label="research_nav_editorial" data-research-nav-icon="check-circle" '
                     'data-research-nav-help="research_editorial_help">')
        parts.append(f'<h3 class="section-heading">{L("research_editorial_heading")}</h3>')
        parts.append(f'<p class="ctl-note">{L("research_editorial_help")}</p>')
        parts.append(
            '<button type="button" class="ctl ctl-sm" id="r-review-refresh" aria-controls="research-editorial-review" '
            f'title="{L("research_editorial_refresh")}" data-help="{L("research_review_refresh_help")}">'
            f'{ui_icon("rotate-cw", size=15)}<span>{L("research_editorial_refresh")}</span></button>'
        )
        parts.append(f'<button type="button" class="ctl mb-2" id="research-review-all" hidden>{L("research_review_all")}</button>')
        parts.append('<div id="research-editorial-review" aria-live="polite"></div>')
        parts.append('</section>')
        parts.append('<section id="research-manuscript-review-section" data-research-nav-section '
                     'data-research-nav-label="research_nav_links" data-research-nav-icon="link" '
                     'data-research-nav-help="research_review_links_help" hidden>')
        parts.append(f'<h3 class="section-heading">{L("research_review_links_section")}</h3>')
        parts.append(f'<p class="ctl-note">{L("manuscript_link_review_help")}</p>')
        parts.append(
            '<div id="research-manuscript-review" class="manuscript-link-review-list" aria-live="polite"></div>'
        )
        parts.append("</section>")

    def _terms(self) -> None:
        parts = self.parts
        L = self.L
        form_field = self.form_field
        parts.append(
            '<details class="research-details mt-2" id="research-manuscript-terms-section" '
            'data-research-nav-section data-research-nav-label="research_nav_terms" '
            'data-research-nav-icon="tag" data-research-nav-help="manuscript_terms_help" hidden>'
        )
        parts.append(f"<summary>{L('manuscript_terms_heading')}</summary>")
        parts.append(f'<p class="ctl-note">{L("manuscript_terms_help")}</p>')
        parts.append('<details class="research-details mb-2" id="r-term-manage" data-requires-write>')
        parts.append(
            f'<summary>{L("manuscript_terms_manage")}</summary><div class="ctl-group research-composer-body">'
        )
        parts.append('<div id="r-term-chips" class="row mb-2 r-term-chips"></div>')
        parts.append('<div class="row mb-2">')
        parts.append(
            form_field(
                "r-term-name",
                "manuscript_terms_term",
                f'<input class="ctl" id="r-term-name" placeholder="{L("manuscript_terms_term")}"/>',
            )
        )
        parts.append(
            form_field(
                "r-term-aliases",
                "manuscript_terms_aliases",
                f'<input class="ctl" id="r-term-aliases" placeholder="{L("manuscript_terms_aliases")}"/>',
            )
        )
        parts.append("</div>")
        parts.append('<div class="row mb-2">')
        parts.append(
            form_field(
                "r-term-dossier",
                "manuscript_terms_dossier",
                select_control(
                    "r-term-dossier", f'<option value="">{L("research_reference_none")}</option>',
                    attributes={"disabled": "", "aria-describedby": "r-term-dossier-help"},
                )
                + f'<p class="ctl-note m-0" id="r-term-dossier-help">{L("manuscript_terms_dossier_help")}</p>'
                + status_banner("r-term-dossier-status"),
            )
        )
        parts.append("</div>")
        parts.append('<div class="row mb-2">')
        parts.append(
            checkbox_field(
                '<input type="checkbox" id="r-term-case"/>', L("manuscript_terms_case_sensitive")
            )
        )
        parts.append(
            checkbox_field(
                '<input type="checkbox" id="r-term-strict"/>', L("manuscript_terms_strict_boundaries")
            )
        )
        parts.append(
            checkbox_field(
                '<input type="checkbox" id="r-term-compounds"/>', L("manuscript_terms_match_compounds")
            )
        )
        parts.append("</div>")

    def _term_variants(self) -> None:
        parts = self.parts
        L = self.L
        parts.append(
            '<section class="ctl-group" aria-labelledby="r-term-variants-heading">'
            f'<h4 id="r-term-variants-heading" class="form-label m-0">{L("manuscript_terms_scoped")}</h4>'
            f'<p class="ctl-note">{L("manuscript_terms_scoped_help")}</p>'
            '<div class="ctl-group" id="r-term-variants"></div><div class="row">'
            f'<button type="button" class="ctl ctl-sm" id="r-term-add-variant">{L("manuscript_terms_variant_add")}</button>'
            '</div></section>'
        )
        parts.append('<div id="r-term-exclusions" class="ctl-group" hidden></div>')
        parts.append('<div class="row">')
        parts.append(
            f'<button type="button" class="ctl" id="r-term-preview-btn">{L("manuscript_terms_preview")}</button>'
        )
        parts.append(
            f'<button type="button" class="ctl primary" id="r-term-save-btn">{L("manuscript_terms_save")}</button>'
        )
        parts.append(
            f'<button type="button" class="ctl" id="r-term-delete-btn">{L("manuscript_terms_delete")}</button>'
        )
        parts.append("</div>")
        parts.append(status_banner("r-term-status"))
        parts.append('<div id="r-term-preview" class="ctl-group" hidden></div>')
        parts.append("</div></details>")
        parts.append(
            '<button type="button" class="ctl ctl-sm mb-2" id="r-terms-refresh" aria-controls="research-manuscript-terms" '
            f'title="{L("research_editorial_refresh")}" data-help="{L("research_terms_refresh_help")}">'
            f'{ui_icon("rotate-cw", size=15)}<span>{L("research_editorial_refresh")}</span></button>'
        )
        parts.append(
            '<div id="research-manuscript-terms" class="manuscript-link-review-list" aria-live="polite"></div>'
        )
        parts.append("</details>")
        parts.append("</div>")

    def _grounding(self) -> None:
        parts = self.parts
        L = self.L
        pane = self.pane
        parts.append(pane("grounding"))
        parts.append('<div class="ctl-group">')
        parts.append(f'<span class="ctl-label">{L("research_ground_heading")}</span>')
        parts.append(
            f'<p class="ctl-note" id="research-comparison-help" data-help="{L("help_research_comparison")}">{L("research_source_compare_limit")}</p>'
        )
        parts.append('<p class="ctl-note" id="research-comparison-source"></p>')
        parts.append('<p class="ctl-note" id="research-comparison-manuscript"></p>')
        parts.append(f'<details class="research-details" id="research-comparison-context-details"><summary>{L("research_source_compare_details")}</summary><p class="ctl-note" id="research-comparison-version"></p></details>')
        parts.append('<p class="ctl-note" id="research-comparison-unavailable" role="status"></p>')
        parts.append(
            f'<button type="button" class="ctl primary" id="r-ground-btn" aria-describedby="research-comparison-help" aria-keyshortcuts="Enter" '
            f'title="{L("research_ground_action")}" data-help="{L("research_ground_action_help")}">{L("research_ground_action")}</button>'
        )
        parts.append("</div>")
        parts.append('<div id="research-grounding-results"></div>')
        parts.append("</div>")

    def _setup(self) -> None:
        parts = self.parts
        L = self.L
        parts.append(
            '<details class="settings-advanced" id="research-setup-guide" data-requires-write>'
        )
        parts.append(f'<summary>{L("setup_title")}</summary><div class="ctl-group">')
        parts.append(f'<p class="ctl-note">{L("setup_intro")}</p>')
        parts.append(
            f'<button type="button" class="ctl" id="research-setup-check">{L("setup_check")}</button>'
        )
        parts.append(
            f'<p id="setup-ocr-reading" class="ctl-note" aria-live="polite">OCR: {L("setup_not_checked")}</p>'
        )
        parts.append(
            f'<p id="setup-zotero-reading" class="ctl-note" aria-live="polite">Zotero: {L("setup_not_checked")}</p>'
        )
        # The steps are grouped so a successful check can hide the guidance for the
        # component it just found working. Leaving it visible next to "reachable"
        # read as if the check had failed.
        parts.append('<div id="setup-zotero-steps">')
        parts.append(
            f'<h3 class="section-heading">Zotero</h3><p class="ctl-note">{L("setup_zotero_steps")}</p>'
        )
        parts.append(
            '<p><a class="ctl-link" href="https://www.zotero.org/support/" target="_blank" rel="noopener">Zotero</a></p>'
        )
        parts.append("</div>")
        parts.append('<div id="setup-ocr-steps">')
        parts.append(
            f'<h3 class="section-heading">OCR</h3><p class="ctl-note">{L("setup_ocr_steps")}</p>'
        )
        parts.append(
            '<p><a class="ctl-link" href="https://tesseract-ocr.github.io/tessdoc/Installation.html" target="_blank" rel="noopener">Tesseract</a> · '
            f'<a class="ctl-link" href="{docs_url("INSTALLATION.md#server-environment-and-project-access")}" target="_blank" rel="noopener">Poppler</a></p>'
        )
        parts.append("</div>")
        parts.append(f'<p class="ctl-note">{L("setup_language_example")}</p>')
        parts.append(
            '<pre class="research-dossier-body-source">LIXITY_OCR_BACKEND=tesseract\nLIXITY_OCR_LANGUAGES=deu+eng</pre>'
        )
        parts.append(f'<p class="ctl-note">{L("setup_restart")}</p>')
        parts.append(f'<p class="ctl-note">{L("setup_large_scans")}</p>')
        parts.append(
            f'<details><summary>{L("setup_advanced")}</summary><pre class="research-dossier-body-source" id="setup-diagnostics"></pre></details>'
        )
        parts.append("</div></details>")
