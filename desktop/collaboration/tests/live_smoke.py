"""Run two synthetic Lixity clients against a real, disposable live service."""
# ruff: noqa: S101
import http.client
import json
import socket
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path


@contextmanager
def host(binary: Path, directory: Path):
    with subprocess.Popen(  # noqa: S603
        [binary, "live", directory, "0"], stdout=subprocess.PIPE, text=True,
    ) as child:
        try:
            assert child.stdout is not None
            address, port = child.stdout.readline().strip().split(":")
            assert address == "127.0.0.1"
            yield int(port)
        finally:
            child.terminate()
            child.wait(timeout=5)


def request(port, token, action, **data):
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    body = json.dumps({"action": action, **data}).encode()
    with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=5)) as connection:
        connection.request("POST", "/api/live/v1", body=body, headers=headers)
        with connection.getresponse() as response:
            assert response.headers["Cache-Control"] == "no-store"
            return response.status, json.load(response)


def rejected_startup(binary: Path, *args):
    failed = subprocess.run(  # noqa: S603
        [binary, *args], capture_output=True, timeout=5, check=False,
    )
    assert failed.returncode != 0 and not failed.stdout


def grant_for(member_id, token):
    stored = sha256(token.encode()).hexdigest()
    return sha256(f"lixity-live-grant/1\0{stored}\0{member_id}".encode()).hexdigest()


def revoke_during_upload(port, owner, editor, room, grant):
    """Wait for authorization to pass before sending the delayed editor body."""
    data = json.dumps({
        "action": "write", "room": room, "number": 1, "revision": 2, "text": "Late change",
    }).encode()
    headers = (
        "POST /api/live/v1 HTTP/1.1\r\nHost: 127.0.0.1\r\nExpect: 100-continue\r\n"
        f"Authorization: Bearer {editor}\r\nContent-Type: application/json\r\nContent-Length: {len(data)}\r\n\r\n"
    )
    with socket.create_connection(("127.0.0.1", port), timeout=5) as conn, conn.makefile("rb") as response:
        conn.sendall(headers.encode())
        assert response.readline().startswith(b"HTTP/1.1 100 ")
        assert response.readline() == b"\r\n"
        entry = {"id": "Lea", "grant": grant}
        assert request(port, owner, "revoke", room=room, **entry) == (200, entry)
        conn.sendall(data)
        assert response.readline().startswith(b"HTTP/1.1 401 ")


def main(binary: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="lixity-live-") as work:
        directory = Path(work) / "room"
        snapshot = directory / "live.json"
        owner = json.loads(subprocess.check_output([binary, "init-live", directory], timeout=5))["token"]  # noqa: S603
        rejected_startup(binary, "init-live", directory)
        chapters = [
            {"number": 1, "title": "Arrival", "text": "The lantern is lit. 🏮\n\nIt flickers."},
            {"number": 3, "title": "Return", "text": "The harbour is quiet."},
        ]
        with host(binary, directory) as port:
            rejected_startup(binary, "live", directory, "0")
            assert request(port, "0" * 64, "status")[0] == 401
            status, state = request(port, owner, "status")
            assert status == 200 and state["chapters"] == [] and state["role"] == "owner"
            assert state["members"] == [{"id": "owner", "role": "owner", "grant": grant_for("owner", owner)}]
            room = state["room"]

            def call(token, action, **data):
                return request(port, token, action, room=room, **data)

            assert request(port, owner, "publish", chapters=chapters)[0] == 400
            assert request(port, owner, "publish", room="0" * 64, chapters=chapters)[0] == 409
            assert call(owner, "publish", chapters=chapters[::-1])[0] == 400
            assert call(owner, "publish", chapters=[{**chapters[0], "extra": "private"}])[0] == 400
            invalid_texts = ("Mixed\r\nlines", "Bare\rreturn", "NUL\0", "\ud800")
            for text in invalid_texts:
                assert call(owner, "publish", chapters=[{**chapters[0], "text": text}])[0] == 400
            assert call(owner, "invite", id="second", role="owner")[0] == 403
            assert call(owner, "revoke", id="owner", grant=grant_for("owner", owner))[0] == 403
            assert call(owner, "invite", id=" ", role="reader")[0] == 400
            lea = call(owner, "invite", id="Lea", role="editor")[1]
            ben = call(owner, "invite", id="Ben", role="reader")[1]
            editor = lea.pop("token")
            reader = ben.pop("token")
            assert lea == {"id": "Lea", "role": "editor", "grant": grant_for("Lea", editor)}
            assert ben == {"id": "Ben", "role": "reader", "grant": grant_for("Ben", reader)}
            assert call(owner, "invite", id="Lea", role="reader")[0] == 409
            assert call(editor, "publish", chapters=chapters)[0] == 403
            assert call(editor, "revoke", id="Ben", grant=ben["grant"])[0] == 403
            assert call(owner, "revoke", id="Lea")[0] == 400
            assert call(owner, "revoke", id="Lea", grant="A" * 64)[0] == 400
            assert call(owner, "revoke", id="Lea", grant=ben["grant"])[0] == 409
            assert request(port, lea["grant"], "status")[0] == 401
            assert call(editor, "invite", id="new", role="reader")[0] == 403
            status, published = call(owner, "publish", chapters=chapters)
            assert status == 200 and published["room"] == room
            assert published["chapters"] == [{"number": 1, "title": "Arrival"}, {"number": 3, "title": "Return"}]
            assert published["members"] == [*state["members"], lea, ben]
            assert call(owner, "publish", chapters=chapters)[0] == 409
            assert request(port, editor, "status") == (
                200, {"role": "editor", "room": room, "chapters": published["chapters"]},
            )
            assert call(reader, "read", number=2)[0] == 404
            assert call(editor, "read", number=1, original=True)[0] == 403
            assert call(editor, "write", number=2, revision=1, text="Private")[0] == 404
            assert call(reader, "write", number=1, revision=1, text="Private")[0] == 403
            for text in invalid_texts:
                assert call(editor, "write", number=1, revision=1, text=text)[0] == 400
            assert call(reader, "read", number=1, revision=1) == (200, {"number": 1, "revision": 1})

            # Both participants have read revision 1. Exactly one save can commit against it.
            with ThreadPoolExecutor(2) as pool:
                writes = [
                    pool.submit(call, token, "write", number=1, revision=1, text=text)
                    for token, text in [(owner, "É. A shot."), (editor, "É. A bang.")]
                ]
                results = [write.result() for write in writes]
            assert sorted(status for status, _ in results) == [200, 409]
            accepted = next(body for status, body in results if status == 200)
            assert accepted["revision"] == 2 and accepted["text"] in ("É. A shot.", "É. A bang.")
            assert call(reader, "read", number=1, revision=1) == (200, accepted)
            assert call(owner, "read", number=1, original=True) == (200, {**accepted, "original": chapters[0]["text"]})
            assert call(editor, "write", number=1, revision=2, text=accepted["text"]) == (200, accepted)
            assert call(editor, "write", number=3, revision=1, text="x" * (4 * 1024 * 1024))[0] == 413

            # Interpose a directory at the atomic rename destination, then restore and retry.
            backup = directory / "backup"
            snapshot.rename(backup)
            snapshot.mkdir()
            change = {"number": 3, "revision": 1, "text": "Quiet again."}
            assert call(editor, "write", **change)[0] == 500
            assert call(owner, "read", number=3)[1]["text"] == chapters[1]["text"]
            snapshot.rmdir()
            backup.rename(snapshot)
            assert call(editor, "write", **change) == (200, {**change, "revision": 2})
            revoke_during_upload(port, owner, editor, room, lea["grant"])
            assert call(editor, "read", number=1)[0] == 401
            replacement = call(owner, "invite", id="Lea", role="reader")[1]
            replacement_token = replacement.pop("token")
            assert replacement["grant"] == grant_for("Lea", replacement_token) != lea["grant"]
            before = snapshot.read_bytes()
            assert call(owner, "revoke", id="Lea", grant=lea["grant"])[0] == 409
            assert snapshot.read_bytes() == before
            assert call(replacement_token, "read", number=1) == (200, accepted)

        assert all(token not in snapshot.read_text(encoding="utf-8") for token in (owner, editor, reader, replacement_token))
        with host(binary, directory) as port:
            restarted = request(port, owner, "status")[1]
            assert restarted["room"] == room and restarted["members"] == [*state["members"], ben, replacement]
            entry = {"id": "Lea", "grant": replacement["grant"]}
            assert call(owner, "revoke", **entry) == (200, entry)
            assert call(replacement_token, "read", number=1)[0] == 401
            assert call(reader, "read", number=1) == (200, accepted)
            assert call(owner, "read", number=3, original=True) == (
                200, {**change, "revision": 2, "original": chapters[1]["text"]},
            )
            assert call(editor, "read", number=1)[0] == 401
            assert call(owner, "write", number=1, revision=1, text="Late draft")[0] == 409

        invalid = json.loads(snapshot.read_bytes())
        invalid["chapters"][0]["revision"] = 0
        snapshot.write_text(json.dumps(invalid), encoding="utf-8")
        rejected_startup(binary, "live", directory, "0")
    print("Live room roles, concurrent saves, storage failure, revocation and restart passed.")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
