# Collaboration pilot architecture and review

## Live room for Desktop clients

```mermaid
flowchart LR
    A["Author · CodeMirror draft"] <--> P["Author runtime · validate project and project selected text"]
    P <-->|"Versioned HTTP · personal credential"| R["Rust host · permissions and chapter revisions"]
    R <-->|"Versioned HTTP · personal credential"| Q["Editor runtime · local measurements"]
    Q <--> E["Editor · CodeMirror draft"]
    R <--> S["Private live.json · current and original text, token digests"]
    P --> C["Check original body, title, chapter and revision"]
    C --> D["Author compares, adopts a draft and saves locally"]
```

Each Desktop app uses the normal Tauri session and its own loopback runtime.
The [local HTTP contract](../../docs/AGENT_HTTP.md#live-editing) carries the
project selection, service address and credential separately from the remote
payload. The bridge sends one JSON POST to `/api/live/v1` with a Bearer token.
It drops local routing fields and converts a publish selection to ordered
`chapters` containing only `number`, `title` and projected `text`. Other
actions carry the documented action fields. The remote reply is the inner
`live` object. The bridge validates shape, field types, chapter identity,
revision and write receipt before handing it to the UI. HTTPS connects to a
checked public address with certificate verification for the configured host.

The room owner publishes once, issues and revokes personal codes. Readers
can list and read chapters. Editors can also write. A name labels a bearer
credential. It provides no independent identity proof. Every member sees
the whole selection. Revocation prevents subsequent reads and writes.
Copies already retrieved can remain on a participant's device.

```mermaid
sequenceDiagram
    participant A as Author app
    participant R as Rust room
    participant E as Editor app
    A->>R: Publish selected reading text and invite editor
    E->>R: Authenticate and open shared chapter
    R-->>E: Revision 1 and text
    A->>R: Write against revision 1
    R-->>A: Persisted revision 2
    E->>R: Write against revision 1
    R-->>E: HTTP 409
    E->>R: Read latest revision
    R-->>E: Revision 2 and text
    alt Independent paragraphs
        E->>E: Merge into local buffer
    else Overlapping or structural changes
        E->>E: Pause and show both versions for a decision
    end
    E->>R: Write reconciled draft against revision 2
    R-->>E: Persisted revision 3
    A->>R: Read changes since revision 2
    R-->>A: Revision 3 and text
```

Clients poll the open chapter about every 1.2 seconds. An unchanged read
returns the number and revision. Writes contain the chapter text after a
typing pause. A missing receipt triggers a read before any further write.
If multiple revisions have arrived and the sent text cannot be verified,
the editor pauses for review. This preserves a local undo even when the
first change reached the host and a peer has since edited another paragraph.
Disjoint edits can merge by paragraph position when the paragraph count is
stable. Drafts remain in memory during disconnection. Download a draft before
discarding it. Closing the document or losing the application process can
lose unsynchronized work. Remote changes stay outside the local undo stack.

One process holds the room lock. Rust authenticates again after reading the
bounded request, checks role, room and revision under the same lock, then
stages and atomically replaces the whole snapshot. On Unix it also syncs
the directory. A failed directory sync leaves the outcome unconfirmed.
Plan for whole-snapshot writes on flash media. The pilot allows up to 100
members and 4,096 chapters within the aggregate 4 MiB selection. Original
and current text are stored in plaintext. Keep backups private.

## Review-file trust boundaries

The service is an opt-in companion process. The author device owns the
manuscript, local configuration, recovery journal, research and linguistic
pipeline. The operator transfers a reviewed projection of selected reading
text. The service and its browser client never need a path to the manuscript.
The projection uses the same canonical chapter splitter as the reading export.
Review the exported text as well as the chapter numbers: selected prose can
contain embargoed plot details, private wording or Markdown link destinations.

```mermaid
flowchart LR
    subgraph Local["Author device"]
        Project["Manuscript + edition settings"]
        Projection["Python: select reader chapters"]
        Editor["Lixity: write, analyse and compare drafts"]
        Project --> Projection
        Project <--> Editor
    end
    subgraph Pilot["Pilot host · loopback only"]
        Share["share.json · selected text"]
        Members["members.json · roles and token digests"]
        Service["Rust review process"]
        Inbox["Private proposal directory"]
        Share --> Service
        Members --> Service
        Service <--> Inbox
    end
    Projection -->|"Operator reviews and transfers share"| Share
    Readers["Reader, reviewer and owner browsers"] <-->|"HTTP on loopback · Bearer token for data"| Service
    Readers -->|"Owner compares and applies manually"| Editor
```

One running instance serves **one share and one audience**. It has no project
switcher, account database, per-person chapter grants, or connection to the
desktop lifecycle. Every configured member can read every chapter in that
share. The separation between audiences is the instance, its membership file,
and its inbox. Two concurrent reviews with different chapter scopes require
separate instances, ports, share files, tokens and inboxes. Keep the inbox with
the same logical project across revisions. Earlier entries can contain text
that was removed from the current share, so only retain them in that project's
owner inbox.

| Action | Reader | Reviewer | Owner |
| --- | --- | --- | --- |
| List and open currently shared chapters | Yes | Yes | Yes |
| Send a proposal for a passage in the current share | No | Yes | No |
| Read the inbox, including proposals for earlier revisions | No | No | Yes |

The operator publishes revisions, changes membership and archives proposals
on the host filesystem. The author applies changes in local Lixity.

## Review-file flow and failure paths

```mermaid
sequenceDiagram
    actor Author
    actor Reviewer
    participant UI as Review browser
    participant Service as Rust pilot
    participant Inbox as Proposal files
    Author->>Service: Operator starts a reviewed share and membership
    Reviewer->>UI: Enters their invitation token
    UI->>Service: GET share, then selected chapter
    Service-->>UI: Shared chapter and current revision
    Reviewer->>UI: Copies exact passage and writes a suggestion
    UI->>Service: POST chapter, revision, UTF-8 range, passage and suggestion
    alt Current revision, reviewer and matching passage
        Service->>Inbox: Write then publish proposal file
        Service-->>UI: 201 created or 200 for a recorded retry
    else Share revision changed
        Service-->>UI: 409 conflict
        UI-->>Reviewer: Keep fields, offer draft file or current chapter
        Reviewer->>UI: Load and confirm passage against current chapter
        UI-->>Reviewer: Enable explicit send
    else Request rejected or write failed
        Service-->>UI: Error response
        UI-->>Reviewer: Keep fields in the current tab
    end
    Author->>Service: Open or refresh owner inbox
    Service-->>Author: Proposal with revision and quoted text
    Author->>Author: Compare with current local text before applying
```

- **Send and retry.** The server checks the token, role, chapter, share revision
  and that the exact passage equals the submitted UTF-8 byte range. The start
  is inclusive and the end exclusive, relative to the projected chapter text.
  The range participates in the proposal identity. It returns a receipt after the proposal file is
  persisted. If the response is lost, the same payload and member ID on the
  same active revision return the previously recorded proposal. If the share
  has since changed, look in the owner inbox before re-submitting.
- **Stale share.** Load the current shared chapter in the same tab, compare
  the passage and confirm it before sending again. The form stays intact, and
  a chapter removed from the share cannot receive the proposal. **Save draft
  copy** saves the form's current revision, chapter, passage and suggestion
  without the invitation token. This file is a manual backup.
- **Passage identity.** For repeated wording, choose an occurrence using the
  text before and after each match. Very short passages with more than 100
  matches require a longer excerpt. A range identifies the occurrence in one
  immutable share revision, without claiming a position in the local source.
  Earlier inbox records without ranges stay readable and are marked
  unanchored. The inbox validates stored proposal identities at start.
- **Publish and revoke.** The process reads its configuration at startup.
  A new share with the same membership is visible to the same people after
  restart. When scope or audience changes, review both files together and
  remove grants before bringing the instance back up. Revocation prevents
  future reads. It cannot retrieve prose a recipient already copied.
- **Capacity and recovery.** The process admits up to 32 simultaneous
  connections and gives a connection ten seconds. Proposal requests are capped
  at 32 KiB and the inbox at 500 entries. A new distinct proposal to a full
  inbox receives 507. The host operator must stop the service before archiving
  or restoring the inbox. File writes use a staged file and no-clobber
  publication. Process-restart retention was tested. Power-loss durability and
  restore from a separate backup remain unqualified.

## Review-file configuration

| Input | Meaning | Operational boundary |
| --- | --- | --- |
| `share.json` | `lixity-collaboration-share/1`, ordered nonempty chapter list, positive chapter numbers, title and reading text | One snapshot, up to 4 MiB. The service hashes the projection to identify its revision. There is no source path or automatic sync. |
| `members.json` | Unique member IDs, unique SHA-256 token digests and an owner role | Keep the file private. The server stores digests and clients hold the original bearer tokens. There is no expiry, in-app token management or identity-provider binding. |
| Inbox directory | Existing writable directory for proposal JSON | Use one service per inbox with a dedicated OS account on a shared host. There is no automatic backup, retention or archival action. Back up the membership policy and snapshots needed to interpret retained proposals alongside the inbox. |
| Port | IPv4 loopback listener. Port 0 selects a free port for tests. | The HTTP listener has no TLS and no Cloudflare integration. The launch command exposes no LAN bind option. |
| Browser | Same-origin UI. Token held in JavaScript memory and sent in the Authorization header. | Reload requires re-entry. Tokens should not go in URLs, screenshots or shell history. Reader text and suggestions display as text. |

## Proposed Pi deployment · gated on qualification

```mermaid
flowchart LR
    Guest["Invited browser"] -->|"HTTPS"| Access["Cloudflare Access · allowed accounts"]
    Access -->|"Named Tunnel"| Tunnel["cloudflared on Pi · Protect with Access"]
    Tunnel -->|"127.0.0.1 only"| Review["Separate review process · Lixity roles"]
    Review --> Storage["Private reviewed share and inbox"]
```

This design adds an edge login and signed assertion validation at the tunnel,
while retaining the pilot's application tokens. For a later single-sign-in
design, validate the Access assertion with an established JWT library and bind
the verified identity to Lixity roles. The current service ignores Access
identity headers. A named Tunnel alone is transport, so configure **Protect
with Access** with the correct application audience and team, and test that
there is no alternate ingress. Review all traffic for caching and logging
of manuscript text. See [Cloudflare origin parameters](https://developers.cloudflare.com/tunnel/reference/origin-parameters/#access-settings)
and [Access assertion validation](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/validating-json/).

| Gate | Evidence before invited use |
| --- | --- |
| Origin and identity isolation | Pi build and restart on its actual OS, login from a separate network, rejection of an uninvited account, revoked membership, wrong Access audience and anonymous requests. The origin remains reachable only locally. No plaintext application token in proxy logs. |
| Publication and draft integrity | Stage and preview the exact projection, test audience changes and omitted-chapter direct access, preserve an unsent proposal through a stale-revision recovery flow. |
| Lifecycle and restore | Stop, back up, restore on a fresh instance, reopen previously accepted proposals against their original share. Check permissions, failure during storage writes, capacity recovery and coherent restart. |
| Owner handoff | Test repeated passages, chapter reorder and a local edit made while a proposal was in flight. An apply action must present the exact target and require author confirmation against the current local revision. |

Keep author project directories off the host. A browser proposal still
requires manual application. The live room supports comparison of an
entire verbatim chapter against its original projection.

## Evidence available today

The process smoke checks authentication, omission, roles, stale requests,
idempotent retry, an updated share and reopening the inbox after restart with
a synthetic manuscript. The live process checks cover concurrent writes,
restart, revocation during upload and storage failure. The browser journey
uses two authenticated Desktop runtimes and separate synthetic projects.
It exercises disconnection, a lost write receipt, conflict resolution,
revocation and the author's local draft comparison. Qualify external access
separately for the intended host and identity provider.
