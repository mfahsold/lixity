"""Bounded desktop client for a single, explicitly chosen collaboration origin."""

from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl
from contextlib import closing
from functools import lru_cache
from time import monotonic
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from pydantic import AfterValidator, Field, TypeAdapter

from ._json import dumps_bytes
from .collaboration import MAX_SHARE_BYTES, CollaborationSettings
from .research.models import StrictModel
from .site_contracts import Digest


def _member_id(value: str) -> str:
    if value.strip() != value or len(value.encode("utf-8")) > 100:
        raise ValueError("Invalid participant name")
    return value


ChapterNumber = Annotated[int, Field(gt=0, le=2**32 - 1)]
# CodeMirror and the local editor store use LF. Also require valid UTF-8 before
# sending any credentials, even when the JSON decoder accepted a lone surrogate.
ChapterText = Annotated[str, Field(pattern=r"^[^\r\x00]*$")]
Revision = Annotated[int, Field(gt=0, le=2**53 - 1)]
MemberId = Annotated[
    str, Field(pattern=r"^[^\x00-\x1f\x7f-\x9f]+$", max_length=100), AfterValidator(_member_id),
]
GuestRole = Literal["editor", "reader"]
Role = Literal["owner", "editor", "reader"]
MAX_REQUEST = MAX_SHARE_BYTES + 1024
MAX_RESPONSE = 2 * MAX_SHARE_BYTES + 1024


class _Connection(StrictModel):
    # These fields belong to the desktop bridge, never to the remote JSON body.
    project_token: Digest = Field(exclude=True)
    origin: str = Field(min_length=1, max_length=512, exclude=True)
    token: Digest = Field(exclude=True, repr=False)


class _Status(_Connection):
    action: Literal["status"]


class _Bound(_Connection):
    room: Digest


class Publish(_Bound):
    action: Literal["publish"]
    chapter_numbers: list[ChapterNumber] = Field(min_length=1, max_length=4096, exclude=True)
    expected_source_sha256: Digest = Field(exclude=True)


class _Invite(_Bound):
    action: Literal["invite"]
    id: MemberId
    role: GuestRole


class _Revoke(_Bound):
    action: Literal["revoke"]
    id: MemberId
    grant: Digest


class _Read(_Bound):
    action: Literal["read"]
    number: ChapterNumber
    revision: Revision | None = None
    original: bool = False


class _Write(_Bound):
    action: Literal["write"]
    number: ChapterNumber
    revision: Revision
    text: ChapterText


LiveRequest = Annotated[_Status | Publish | _Invite | _Revoke | _Read | _Write, Field(discriminator="action")]
LIVE_REQUEST: TypeAdapter[LiveRequest] = TypeAdapter(LiveRequest)


class _Chapter(StrictModel):
    number: ChapterNumber
    title: str


class _Grant(StrictModel):
    id: MemberId
    grant: Digest


class _Member(_Grant):
    role: Role


class _Room(StrictModel):
    room: Digest
    role: Role
    chapters: list[_Chapter] = Field(max_length=4096)
    members: list[_Member] | None = Field(default=None, max_length=100)

    def check_membership(self) -> None:
        if self.role != "owner":
            if self.members is not None:
                raise ValueError("Unexpected membership list")
            return
        if not self.members or self.members[0].role != "owner" or self.members[0].id != "owner":
            raise ValueError("Missing owner")
        if (len({member.id for member in self.members}) != len(self.members)
                or len({member.grant for member in self.members}) != len(self.members)
                or any(member.role == "owner" for member in self.members[1:])):
            raise ValueError("Ambiguous room membership")


class _Invitation(_Member):
    token: Digest = Field(repr=False)


class _Snapshot(StrictModel):
    number: ChapterNumber
    revision: Revision
    text: ChapterText | None = None
    original: ChapterText | None = None


def _validate_reply(request: LiveRequest, body: bytes) -> StrictModel:
    """Reject malformed receipts, including those for a different operation."""
    if isinstance(request, (_Status, Publish)):
        room = _Room.model_validate_json(body)
        if isinstance(request, Publish) and (
            room.room != request.room or room.role != "owner"
            or [item.number for item in room.chapters] != sorted(request.chapter_numbers)
        ):
            raise ValueError("Unexpected room")
        numbers = [item.number for item in room.chapters]
        if numbers != sorted(set(numbers)):
            raise ValueError("Unexpected chapter order")
        room.check_membership()
        return room
    if isinstance(request, _Invite):
        invitation = _Invitation.model_validate_json(body)
        if invitation.id != request.id or invitation.role != request.role or invitation.token == request.token:
            raise ValueError("Unexpected invitation")
        return invitation
    if isinstance(request, _Revoke):
        revoked = _Grant.model_validate_json(body)
        if revoked.id != request.id or revoked.grant != request.grant:
            raise ValueError("Unexpected revocation")
        return revoked
    snapshot = _Snapshot.model_validate_json(body)
    if snapshot.number != request.number:
        raise ValueError("Unexpected chapter")
    if isinstance(request, _Write):
        if snapshot.text != request.text or snapshot.revision not in (request.revision, request.revision + 1):
            raise ValueError("Unexpected write receipt")
    elif request.revision is not None and snapshot.revision < request.revision:
        raise ValueError("Unexpected revision rollback")
    elif (snapshot.revision != request.revision or request.original) != (snapshot.text is not None):
        raise ValueError("Unexpected read receipt")
    if (snapshot.original is not None) != (isinstance(request, _Read) and request.original):
        raise ValueError("Unexpected original text")
    return snapshot


@lru_cache(maxsize=1)
def _tls_context() -> ssl.SSLContext:
    return ssl.create_default_context()


class _PublicHTTPSConnection(http.client.HTTPConnection):
    """Pin the connection to the checked address, verifying TLS against the original name."""

    default_port = 443

    def connect(self) -> None:
        addresses = socket.getaddrinfo(self.host, self.port, type=socket.SOCK_STREAM)
        for *_, address in addresses:
            ip = ipaddress.ip_address(address[0])
            if not ip.is_global or ip.is_multicast or ip.is_reserved:
                raise ValueError("Collaboration requires a public address")
        deadline = monotonic() + 8
        for family, kind, proto, _, address in addresses:
            with socket.socket(family, kind, proto) as stream:
                stream.settimeout(max(0.1, deadline - monotonic()))
                try:
                    stream.connect(address)
                except OSError:
                    # A host may advertise IPv6 on an IPv4-only link. Only fall
                    # back before TLS or any request bytes have been sent.
                    if monotonic() >= deadline:
                        raise
                    continue
                self.sock = _tls_context().wrap_socket(stream, server_hostname=self.host)
                return
        raise OSError("Collaboration address unavailable")


def _connection(origin: str) -> http.client.HTTPConnection:
    url = urlsplit(CollaborationSettings.public_origin(origin))
    host = url.hostname
    if not host or url.port == 0:
        raise ValueError("Missing collaboration endpoint")
    authority = f"[{host}]" if ":" in host else host
    if url.port is not None:
        authority += f":{url.port}"
    if authority != url.netloc.lower() or "%" in host or not host.isascii():
        raise ValueError("Invalid collaboration endpoint")
    if url.scheme == "http":
        return http.client.HTTPConnection(host, url.port or 80, timeout=8)
    return _PublicHTTPSConnection(host, url.port or 443, timeout=8)


class LiveServiceError(Exception):
    """Carry a safe status only. The remote body and headers can contain private text."""

    def __init__(self, status: int) -> None:
        super().__init__(status)
        self.status = status


def exchange(request: LiveRequest, chapters: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Send one scoped action directly, without environment proxies, redirects or retries."""
    fields = request.model_dump(exclude_defaults=True)
    if isinstance(request, Publish):
        fields["chapters"] = chapters
    body = dumps_bytes(fields)
    if len(body) > MAX_REQUEST:
        raise LiveServiceError(413)
    with closing(_connection(request.origin)) as client:
        client.request("POST", "/api/live/v1", body, {
            "Authorization": f"Bearer {request.token}", "Content-Type": "application/json",
        })
        response = client.getresponse()
        if response.status not in (200, 201):
            raise LiveServiceError(response.status if 400 <= response.status <= 599 else 502)
        if response.headers.get_content_type() != "application/json":
            raise LiveServiceError(502)
        content = response.read(MAX_RESPONSE + 1)
        if len(content) > MAX_RESPONSE or response.length not in (0, None):
            raise LiveServiceError(502)
    result = _validate_reply(request, content)
    return result.model_dump(exclude_none=True)
