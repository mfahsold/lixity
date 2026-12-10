"""Render the local confidentiality agreement form."""

from collections.abc import Mapping

from .components import esc, form_field, label, status_banner


def render_nda_draft(labels: Mapping[str, str], endpoint: str, project_name: str) -> str:
    """Render a collapsed, capability-gated project action."""
    def L(key: str) -> str:
        return esc(label(labels, key))

    parts = [
        '<details class="nda controls" id="nda-draft">'
        f'<summary>{L("nda_draft_title")}</summary>'
    ]
    parts.append(f'<p class="ctl-note">{L("nda_draft_hint")}</p>')
    parts.append(
        f'<form id="nda-draft-form" class="ctl-group" autocomplete="off" '
        f'method="post" action="{esc(endpoint)}">'
        '<div class="settings-grid">'
    )
    for field, label_key, input_type in (
        ("name", "nda_draft_name", "text"),
        ("address", "nda_draft_address", "textarea"),
        ("project_name", "nda_draft_project", "text"),
        ("date", "nda_draft_date", "date"),
        ("place", "nda_draft_place", "text"),
    ):
        field_id = "nda-" + field.replace("_", "-")
        if input_type == "textarea":
            control_html = (
                f'<textarea class="ctl" id="{field_id}" name="{field}" rows="2" data-help="{L("nda_draft_hint")}"></textarea>'
            )
        else:
            value_attr = (
                f' value="{esc(project_name)}"' if field == "project_name" else ""
            )
            control_html = (
                f'<input class="ctl" type="{input_type}" id="{field_id}" '
                f'name="{field}"{value_attr} data-help="{L("nda_draft_hint")}" required/>'
            )
        parts.append(form_field(field_id, L(label_key), control_html, label_class=""))
    parts.append('</div><div class="row">')
    parts.append(
        f'<button type="submit" class="ctl primary" id="nda-preview-btn" '
        f'title="{L("nda_draft_preview")}" data-help="{L("nda_draft_preview_help")}" disabled>{L("nda_draft_preview")}</button>'
    )
    parts.append(
        f'<button type="button" class="ctl" id="nda-pdf-btn" '
        f'title="{L("nda_draft_pdf")}" data-help="{L("nda_draft_pdf_help")}" disabled>{L("nda_draft_pdf")}</button>'
    )
    parts.append(
        f'<button type="button" class="ctl" id="nda-text-btn" '
        f'title="{L("nda_draft_text")}" data-help="{L("nda_draft_text_help")}" disabled>{L("nda_draft_text")}</button>'
    )
    parts.append('</div>' + status_banner("nda-draft-status", tag="div") + '</form>')
    parts.append(
        f'<noscript><p class="ctl-note">{L("nda_draft_javascript")}</p></noscript>'
    )
    parts.append(
        f'<div id="nda-preview-wrap" hidden><h3 class="section-heading" id="nda-preview-title">{L("nda_draft_preview")}</h3>'
        '<div id="nda-draft-preview" class="research-dossier-body-source" '
        'tabindex="0" role="region" aria-labelledby="nda-preview-title"></div></div></details>'
    )
    return "".join(parts)
