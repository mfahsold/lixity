"""Read-only installation diagnostics, without opening a manuscript project."""

from __future__ import annotations

import logging
import sys
from importlib import metadata
from pathlib import Path
from typing import Any

from . import __version__
from .build_identity import package_sha256
from .env import (
    INVALID_SERVICE_PORT,
    InvalidServicePort,
    debug_enabled,
    json_logging_enabled,
    slow_request_ms,
    speech_log_level_name,
    valid_service_port,
)
from .log import resolve_level
from .service import service_log_summary, service_status
from .status import DEFAULT_PORT

DOCTOR_SCHEMA = "lixity-doctor/1"


def _service_issue(observed: dict[str, Any], installed_digest: str | None) -> dict[str, str] | None:
    if not observed["ok"]:
        return {"code": "service-inspection-unavailable", "severity": "error"}
    if observed["state"] == "busy":
        code = "service-port-busy"
    elif observed.get("running") is not True:
        return None
    elif (version := observed.get("running_version")) is None:
        code = "service-version-unavailable"
    elif version != __version__:
        code = "service-version-mismatch"
    elif not installed_digest or not (running_digest := observed.get("running_package_sha256")):
        code = "service-build-unavailable"
    elif running_digest != installed_digest:
        code = "service-build-mismatch"
    else:
        return None
    return {"code": code, "severity": "warning"}


def doctor(*, port: int = DEFAULT_PORT, project: str | None = None) -> dict[str, Any]:
    """Compare the imported package, distribution metadata and owned service.

    Project inspection requires an explicit root. A stopped service is a valid state.
    """
    from .api import about

    if not valid_service_port(port):
        raise InvalidServicePort(INVALID_SERVICE_PORT)
    issues: list[dict[str, str]] = []
    distribution_version = None
    try:
        value = metadata.distribution("lixity").version
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Package metadata has no version")
        distribution_version = value
    except (metadata.PackageNotFoundError, OSError, ValueError, KeyError, TypeError):
        issues.append({"code": "distribution-metadata-unavailable", "severity": "error"})
    if distribution_version is not None and distribution_version != __version__:
        issues.append({"code": "distribution-version-mismatch", "severity": "warning"})

    observed = service_status(port, include_package=True)
    installed_digest = package_sha256()
    if issue := _service_issue(observed, installed_digest):
        issues.append(issue)

    project_fields = {}
    if project is not None:
        from .manuscript_editing import recovery_store_summary
        from .project_structure import inspect_project

        try:
            inspection = inspect_project(project)
            project_fields["project"] = inspection
            project_fields["recovery"] = recovery_store_summary(
                Path(inspection["root"]) / ".lixity" / "editing" / "recovery.sqlite3"
            )
            from .research.catalogue import index_status
            from .research.repository import Repository

            repository = Repository(inspection["root"])
            if repository.data.exists():
                project_fields["research"] = {"archive_audit": "not_run", "search_index": index_status(repository)}
            if inspection["has_errors"]:
                issues.append({"code": "project-findings", "severity": "error"})
        except (ValueError, RuntimeError, OSError):
            issues.append({"code": "project-unavailable", "severity": "error"})

    installed = about()
    commands = {command["name"]: command for command in installed["commands"]}
    log_summary = service_log_summary(port)
    return {
        "schema_version": DOCTOR_SCHEMA, "ok": not issues,
        "installation": {
            "cli_version": __version__, "distribution_version": distribution_version,
            "package_sha256": installed_digest,
            "module_path": str(Path(__file__).with_name("__init__.py").resolve()),
            "interpreter": str(Path(sys.executable).absolute()),
        },
        "service": observed,
        "logging": {
            "level": logging.getLevelName(resolve_level()),
            "json_format": json_logging_enabled(),
            "debug": debug_enabled(),
            "speech_level": speech_log_level_name() or None,
            "slow_request_ms": slow_request_ms(),
            "service_log_bytes": log_summary["log_bytes"],
            "service_log_backups": log_summary["log_backups"],
        },
        **project_fields,
        "schemas": {
            "analysis": installed["meta"]["schema_version"],
            "style": commands["style"]["schema_version"],
            "project_structure": commands["project"]["schema_version"],
            "research_records": commands["research"]["record_schema_versions"],
            "research_manifests": commands["research"]["manifest_schema_versions"],
            "reading_website": commands["export-site"]["schema_version"],
            "reading_website_data": commands["export-site"]["data_schema_version"],
            "service": observed["schema_version"],
        },
        "issues": issues,
    }
