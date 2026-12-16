"""Small regression checks for silent failures at application boundaries."""

import ast
import re
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "lixity"
# Cover conventional catch blocks and Promise rejection callbacks. Behavioural
# tests still have to exercise the effect of a nonempty handler.
EMPTY_HANDLER = re.compile(
    r"\bcatch\s*(?:\(\s*(?:async\s+)?(?:function\s*\([^)]*\)|(?:\([^)]*\)|\w+)\s*=>)"
    r"|(?:\([^)]*\))?)\s*\{\s*\}"
)


def test_user_actions_do_not_drop_rejections():
    for name in ("command-palette", "component-layer", "dashboard", "desktop-bridge",
                 "manuscript-editor", "optional-bundles", "speech-jobs", "speech-dialog-studio"):
        source = (PACKAGE / "ui" / "assets" / f"{name}.js").read_text(encoding="utf-8")
        for match in EMPTY_HANDLER.finditer(source):
            line = source.count("\n", 0, match.start()) + 1
            raise AssertionError(f"{name}.js:{line} empty handler. Verify failure and cancellation separately.")


def test_detector_recognizes_block_and_promise_handlers():
    for sample in ("catch {}", "catch (err) {\n}", ".catch(function () {})",
                   ".catch(() => {})", ".catch(async error => { })"):
        assert EMPTY_HANDLER.search(sample)
    assert not EMPTY_HANDLER.search(".catch(reportFailure)")
    assert not EMPTY_HANDLER.search("catch (error) { throw error; }")


def test_broad_python_suppression_has_a_reviewed_owner():
    # The speech child closes its pipe to report failure without sharing
    # source data. Only its explicit Exception handler has this contract.
    reviewed = {("speech_lifecycle.py", "_child", "Exception")}
    findings = []
    for path in PACKAGE.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
        for node in parents:
            if isinstance(node, ast.ExceptHandler) and len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                if node.type and ast.unparse(node.type) not in {"Exception", "BaseException"}:
                    continue
                kind = ast.unparse(node.type) if node.type else "bare"
            elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name | ast.Attribute)
                  and (node.func.id if isinstance(node.func, ast.Name) else node.func.attr) == "suppress"
                  and any(isinstance(arg, ast.Name) and arg.id in {"Exception", "BaseException"} for arg in node.args)):
                kind = "suppress"
            else:
                continue
            owner = parents[node]
            while not isinstance(owner, ast.FunctionDef | ast.AsyncFunctionDef | ast.Module):
                owner = parents[owner]
            key = (path.relative_to(PACKAGE).as_posix(), getattr(owner, "name", ""), kind)
            if key in reviewed:
                reviewed.remove(key)
            else:
                findings.append((key, node.lineno))
    assert not findings


def test_worker_cleanup_failure_releases_socket_without_source_data(monkeypatch, caplog):
    from http.server import BaseHTTPRequestHandler

    from lixity import speech_providers
    from lixity.log import get_logger
    from lixity.server.runtime import _LoopbackHTTPServer

    def fail():
        raise RuntimeError("PRIVATE_PATH")

    monkeypatch.setattr(speech_providers, "close_zonos_worker", fail)
    server = _LoopbackHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler, bind_and_activate=False)
    logger = get_logger("server")
    logger.addHandler(caplog.handler)
    try:
        server.server_close()
    finally:
        logger.removeHandler(caplog.handler)
    assert server.socket.fileno() == -1
    assert "Speech worker shutdown could not be confirmed" in caplog.text
    assert "PRIVATE_PATH" not in caplog.text
