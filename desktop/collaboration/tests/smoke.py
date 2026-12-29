"""Exercise the actual optional Rust process with a synthetic Lixity project."""
# ruff: noqa: S101
import http.client
import json
import subprocess
import sys
import tempfile
from contextlib import closing
from hashlib import sha256
from pathlib import Path

from lixity.collaboration import prepare_share


def main(binary: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="lixity-collaboration-") as work:
        root = Path(work)
        manuscript = root / "book.md"
        original = (
            "# The harbour\n\n## Arrival\n\nÉ. The red lantern is lit. The red lantern is lit.\n\n"
            "## Private\n\nThe withheld witness enters.\n\n## Return\n\n"
            "<!-- Private working note. -->\n\nThe harbour is quiet.\n"
        )
        manuscript.write_text(original, encoding="utf-8")
        (root / "lixity.toml").write_text('manuscript = "book.md"\n', encoding="utf-8")
        share = root / "share.json"
        share.write_text(json.dumps(prepare_share(root, [3, 1])), encoding="utf-8")
        assert "Private working note." not in share.read_text(encoding="utf-8")
        assert "The withheld witness enters." not in share.read_text(encoding="utf-8")
        members, secrets = [], {}
        for role in ("owner", "reviewer", "reader"):
            data = json.loads(subprocess.check_output([binary, "token"], timeout=5))  # noqa: S603
            secrets[role] = data["token"]
            members.append({"id": role, "role": role, "token_sha256": data["token_sha256"]})
        config = root / "members.json"
        config.write_text(json.dumps(members), encoding="utf-8")
        inbox = root / "inbox"
        inbox.mkdir()
        legacy = {"member": "reviewer", "chapter": 3, "revision": "0" * 64,
                  "passage": "An earlier passage.", "suggestion": "An earlier suggestion."}
        legacy["id"] = sha256(json.dumps(list(legacy.values()), separators=(",", ":")).encode()).hexdigest()
        (inbox / f"{legacy['id']}.json").write_text(json.dumps(legacy), encoding="utf-8")
        original_proposal = None
        edited = original.replace("The harbour is quiet.", "The harbour is silent.")
        for phase in ("first", "restart", "new_revision"):
            if phase == "new_revision":
                manuscript.write_text(edited, encoding="utf-8")
                share.write_text(json.dumps(prepare_share(root, [3, 1])), encoding="utf-8")
            with subprocess.Popen(  # noqa: S603
                [binary, "serve", share, config, inbox, "0"], stdout=subprocess.PIPE, text=True,
            ) as child:
                try:
                    assert child.stdout is not None
                    host, port = child.stdout.readline().strip().split(":")
                    assert host == "127.0.0.1"

                    def call(route, role=None, payload=None, *, target_port=int(port)):
                        headers = {"Authorization": f"Bearer {secrets[role]}"} if role else {}
                        if payload is not None:
                            headers["Content-Type"] = "application/json"
                        with closing(http.client.HTTPConnection("127.0.0.1", target_port, timeout=5)) as conn:
                            conn.request("GET" if payload is None else "POST", route,
                                         body=json.dumps(payload) if payload is not None else None, headers=headers)
                            with conn.getresponse() as response:
                                assert response.headers["Cache-Control"] == "no-store"
                                return response.status, json.load(response)

                    assert call("/api/share")[0] == 401
                    status, metadata = call("/api/share", "reviewer")
                    assert status == 200 and [row["number"] for row in metadata["chapters"]] == [1, 3]
                    assert call("/api/chapters/2", "reviewer")[0] == 404
                    if phase == "new_revision":
                        assert original_proposal is not None
                        assert call("/api/chapters/3", "reader")[1]["text"] == "The harbour is silent."
                        assert metadata["revision"] != original_proposal["revision"]
                        assert call("/api/chapters/3/proposals", "reviewer", {
                            key: original_proposal[key] for key in ("revision", "passage", "suggestion", "anchor")
                        })[0] == 409
                        assert call("/api/proposals", "owner") == (
                            200, sorted([legacy, original_proposal], key=lambda row: row["id"]))
                        assert manuscript.read_text(encoding="utf-8") == edited
                        continue
                    assert call("/api/chapters/3", "reader")[1]["text"] == "The harbour is quiet."
                    route = "/api/chapters/3/proposals"
                    payload = {"revision": metadata["revision"], "passage": "The harbour is quiet.",
                               "suggestion": "The harbour has fallen quiet.",
                               "anchor": {"start_byte": 0, "end_byte": len(b"The harbour is quiet.")}}
                    assert call(route, "reader", payload)[0] == 403
                    assert call(route, "reviewer", {**payload, "revision": "stale"})[0] == 409
                    assert call(route, "reviewer", {**payload, "anchor": {"start_byte": 1, "end_byte": 21}})[0] == 400
                    assert call("/api/chapters/1/proposals", "reviewer", {
                        **payload, "passage": "É", "anchor": {"start_byte": 1, "end_byte": 2},
                    })[0] == 400
                    assert call("/api/proposals", "reviewer")[0] == 403
                    status, proposal = call(route, "reviewer", payload)
                    if phase == "restart":
                        assert (status, proposal) == (200, original_proposal)
                    else:
                        assert status == 201
                        original_proposal = proposal
                    assert call("/api/proposals", "owner") == (
                        200, sorted([legacy, original_proposal], key=lambda row: row["id"]))
                    assert manuscript.read_text(encoding="utf-8") == original
                finally:
                    child.terminate()
                    child.wait(timeout=5)
        path = inbox / f"{legacy['id']}.json"
        path.write_text(json.dumps({**legacy, "suggestion": "Tampered inbox entry."}), encoding="utf-8")
        failed = subprocess.run(  # noqa: S603
            [binary, "serve", share, config, inbox, "0"], capture_output=True, timeout=5, check=False,
        )
        assert failed.returncode != 0 and b"proposal identity mismatch" in failed.stderr
    print("Selected chapters, roles, proposals, stale revisions and restart passed.")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
