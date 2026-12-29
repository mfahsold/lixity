# Optional Lixity collaboration service

The Rust service is a separate binary with its own locked Cargo workspace.
Ordinary Lixity installs neither start nor require it. It reads one explicit
chapter projection, accepts proposals, and retains them in an owner-managed
directory. It has no manuscript, research, export, or analysis endpoints and
never opens a Lixity project. Python still owns chapter detection and analysis.

For architecture, user flows, operating limits and the external-access review,
see [Design and qualification](DESIGN.md).

## Run a loopback pilot

Use a synthetic project first. Build the binary and create a private directory
for the share, membership file and inbox. In Lixity Desktop, enable
**Collaborative review** in **Project Settings**. Select chapters in the
reading-website export dialog, choose **Chapter review file (JSON)**, check it
and save it privately. Use that file as the candidate below. The operator can
also prepare the same file from the command line.

```sh
cargo build --locked --manifest-path desktop/collaboration/Cargo.toml
umask 077
mkdir -p ./review-pilot/inbox
candidate=$(mktemp ./review-pilot/share.XXXXXX)
.venv/bin/python -m lixity.collaboration --project /path/to/synthetic-project \
  --chapter 1 --chapter 3 > "$candidate"
desktop/collaboration/target/debug/lixity-collaboration token
```

If projection succeeds, inspect the candidate and move it to
`./review-pilot/share.json` only after review. Remove a failed candidate. Use a
private directory outside the checkout for actual shared text.

Generate a different token for each participant. Give each person their own
`token` over a private channel. Store only its `token_sha256` in
`review-pilot/members.json`, with entries of this form:

```json
[
  {"id":"author","role":"owner","token_sha256":"<owner digest>"},
  {"id":"editor","role":"reviewer","token_sha256":"<reviewer digest>"},
  {"id":"test-reader","role":"reader","token_sha256":"<reader digest>"}
]
```

```sh
desktop/collaboration/target/debug/lixity-collaboration serve \
  ./review-pilot/share.json ./review-pilot/members.json ./review-pilot/inbox 8787
```

Open `http://127.0.0.1:8787/`. A reader can see the shared chapters, a reviewer
can send a proposal, and the owner can read the inbox. A proposal keeps the
exact share revision, chapter, quoted passage, UTF-8 byte range and suggested
text. Choose the intended occurrence when the same passage appears more than
once. Earlier inbox entries without a range stay readable and appear as
unanchored. Repeating an
identical request returns the original proposal. The owner reviews and applies
it manually in Lixity. Changing the share or revoking a token takes effect
after restarting the service. Review both share and membership before each
restart. All listed members can read the entire current share. Keep one
process per inbox and never reuse it for another project. Use **Save draft
copy** before reloading. Keep the downloaded JSON private. It contains the
quoted manuscript text and your suggestion.

After a share changes, use **Load current shared chapter** and confirm the
passage against the displayed revision. Loading and confirming do not submit
the proposal. Use **Send proposal** after reviewing it.

The pilot binds to loopback. A Raspberry Pi deployment and Cloudflare Access
identity integration require separate qualification before exposing a route.
Test access with synthetic content, including revoked access, restart and
backup/restore. Do not mount the author project into the service.

## Verify the boundary

```sh
PYTHONPATH=src .venv/bin/python desktop/collaboration/tests/smoke.py \
  desktop/collaboration/target/debug/lixity-collaboration
```

The smoke test checks direct access to an omitted chapter, role enforcement,
a stale proposal, persistent inbox and idempotent retry across process restart.

With the repository's Chromium tools installed, run the browser regression
for draft download and explicit resubmission after a real share restart:

```sh
node desktop/collaboration/tests/browser.cjs \
  desktop/collaboration/target/debug/lixity-collaboration
```

## Prepare a named Cloudflare Tunnel on the Pi

Use [cloudflared.example.yml](cloudflared.example.yml) for a locally managed
named tunnel. Replace the example hostname, tunnel UUID, Access team name
and application audience in a private copy. Keep the connector credentials
on the Pi, readable only by the connector. Create a self-hosted Cloudflare
Access application for that exact hostname with an Allow policy for the
invited accounts. Enable the route after the policy exists. Configure the
origin to bypass caching. Keep the sidecar on 127.0.0.1 on the same Pi.

Validate the rendered configuration with
`cloudflared tunnel --config /etc/cloudflared/lixity-review.yml ingress validate`
and check the intended hostname and a nonmatching hostname with
`cloudflared tunnel --config /etc/cloudflared/lixity-review.yml ingress rule <URL>`.
Use a synthetic share to exercise the [external access qualification](DESIGN.md#proposed-pi-deployment--gated-on-qualification)
before adding real text. After Access sign-in, participants still enter their
individual Lixity review tokens.
