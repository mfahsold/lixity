//! Opt-in chapter collaboration. The host never opens an author project or runs analysis.

mod live;

use http_body_util::{BodyExt, Full, Limited};
use hyper::body::{Bytes, Incoming};
use hyper::header;
use hyper::server::conn::http1;
use hyper::service::service_fn;
use hyper::{Method, Request, Response, StatusCode};
use hyper_util::rt::TokioIo;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};
use std::convert::Infallible;
use std::fs;
use std::io::{self, Read, Write};
use std::net::{Ipv4Addr, SocketAddrV4};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use std::time::Duration;

const MAX_SHARE: u64 = 4 * 1024 * 1024;
const MAX_INPUT: usize = 32 * 1024;
const MAX_STORED_PROPOSAL: u64 = 64 * 1024;
const MAX_PROPOSALS: usize = 500;
type Reply = Response<Full<Bytes>>;

#[derive(Clone, Copy, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
enum Role {
    Owner,
    Reviewer,
    Reader,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Member<R = Role> {
    id: String,
    role: R,
    token_sha256: String,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Chapter {
    number: u32,
    title: String,
    text: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Share {
    schema_version: String,
    chapters: Vec<Chapter>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    revision: String,
    passage: String,
    suggestion: String,
    anchor: Anchor,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Anchor {
    start_byte: usize,
    end_byte: usize,
}

impl Anchor {
    fn matches(&self, text: &str, passage: &str) -> bool {
        self.start_byte < self.end_byte && text.get(self.start_byte..self.end_byte) == Some(passage)
    }
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Proposal {
    id: String,
    member: String,
    chapter: u32,
    revision: String,
    passage: String,
    suggestion: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    anchor: Option<Anchor>,
}

impl Proposal {
    fn identity(&self) -> String {
        let fields = (
            &self.member,
            self.chapter,
            &self.revision,
            &self.passage,
            &self.suggestion,
        );
        let bytes = match &self.anchor {
            Some(anchor) => serde_json::to_vec(&(fields, anchor)),
            None => serde_json::to_vec(&fields),
        };
        digest(&bytes.expect("serializable proposal identity"))
    }

    fn valid(&self, share: &Share, revision: &str) -> bool {
        if self.identity() != self.id
            || !valid_digest(&self.revision)
            || self.chapter == 0
            || self.member.trim().is_empty()
            || self.passage.trim().is_empty()
            || self.suggestion.trim().is_empty()
        {
            return false;
        }
        let Some(anchor) = &self.anchor else {
            return true;
        };
        if anchor.end_byte.checked_sub(anchor.start_byte) != Some(self.passage.len()) {
            return false;
        }
        self.revision != revision
            || share.chapters.iter().any(|chapter| {
                chapter.number == self.chapter && anchor.matches(&chapter.text, &self.passage)
            })
    }
}

struct State {
    share: Share,
    revision: String,
    members: Vec<Member>,
    directory: PathBuf,
    proposals: Mutex<BTreeMap<String, Proposal>>,
}

fn digest(bytes: &[u8]) -> String {
    hex::encode(Sha256::digest(bytes))
}

fn random_token() -> io::Result<String> {
    let mut secret = [0; 32];
    getrandom::fill(&mut secret).map_err(|_| io::Error::other("system randomness unavailable"))?;
    Ok(hex::encode(secret))
}

fn valid_digest(text: &str) -> bool {
    text.len() == 64
        && text
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

fn bearer_digest(request: &Request<Incoming>) -> Option<String> {
    let token = request
        .headers()
        .get(header::AUTHORIZATION)?
        .to_str()
        .ok()?
        .strip_prefix("Bearer ")?;
    valid_digest(token).then(|| digest(token.as_bytes()))
}

fn read_json<T: serde::de::DeserializeOwned>(path: &Path, limit: u64) -> io::Result<T> {
    let mut bytes = Vec::new();
    fs::File::open(path)?
        .take(limit + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 > limit {
        return Err(io::Error::other("review data exceeds the size limit"));
    }
    serde_json::from_slice(&bytes).map_err(|_| io::Error::other("invalid review data"))
}

impl State {
    fn open(share_path: &Path, members_path: &Path, directory: PathBuf) -> io::Result<Self> {
        let share: Share = read_json(share_path, MAX_SHARE)?;
        let members: Vec<Member> = read_json(members_path, MAX_SHARE)?;
        if share.schema_version != "lixity-collaboration-share/1"
            || share.chapters.is_empty()
            || share.chapters[0].number == 0
            || share
                .chapters
                .windows(2)
                .any(|pair| pair[0].number >= pair[1].number)
        {
            return Err(io::Error::other(
                "expected an ordered, nonempty chapter selection",
            ));
        }
        let mut ids = BTreeSet::new();
        let mut keys = BTreeSet::new();
        if !members.iter().any(|member| member.role == Role::Owner)
            || members.iter().any(|member| {
                member.id.trim().is_empty()
                    || member.id.len() > 100
                    || !ids.insert(&member.id)
                    || !valid_digest(&member.token_sha256)
                    || !keys.insert(&member.token_sha256)
            })
        {
            return Err(io::Error::other("invalid review membership"));
        }
        let revision = digest(&serde_json::to_vec(&share)?);
        let mut proposals = BTreeMap::new();
        for entry in fs::read_dir(&directory)? {
            let item = entry?;
            let name = item.file_name();
            let Some(name) = name.to_str() else { continue };
            let Some(id) = name.strip_suffix(".json").filter(|id| valid_digest(id)) else {
                continue;
            };
            if !item.file_type()?.is_file() || proposals.len() >= MAX_PROPOSALS {
                return Err(io::Error::other("invalid proposal inventory"));
            }
            let proposal: Proposal = read_json(&item.path(), MAX_STORED_PROPOSAL)?;
            if proposal.id != id || !proposal.valid(&share, &revision) {
                return Err(io::Error::other("proposal identity mismatch"));
            }
            proposals.insert(proposal.id.clone(), proposal);
        }
        Ok(Self {
            share,
            revision,
            members,
            directory,
            proposals: Mutex::new(proposals),
        })
    }

    fn authenticate(&self, request: &Request<Incoming>) -> Option<&Member> {
        let key = bearer_digest(request)?;
        self.members
            .iter()
            .find(|member| member.token_sha256 == key)
    }

    fn submit(&self, member: &Member, chapter: &Chapter, input: Input) -> Reply {
        if input.revision != self.revision {
            return error(
                StatusCode::CONFLICT,
                "The review copy changed; keep your draft and reload",
            );
        }
        if input.passage.trim().is_empty()
            || input.suggestion.trim().is_empty()
            || !input.anchor.matches(&chapter.text, &input.passage)
        {
            return error(
                StatusCode::BAD_REQUEST,
                "Select an exact passage and supply a suggestion",
            );
        }
        let mut proposal = Proposal {
            id: String::new(),
            member: member.id.clone(),
            chapter: chapter.number,
            revision: input.revision,
            passage: input.passage,
            suggestion: input.suggestion,
            anchor: Some(input.anchor),
        };
        proposal.id = proposal.identity();
        let mut proposals = self.proposals.lock().expect("proposal lock");
        // A retry after a lost response must return the original proposal.
        if let Some(existing) = proposals.get(&proposal.id) {
            return json(StatusCode::OK, existing);
        }
        if proposals.len() >= MAX_PROPOSALS {
            return error(StatusCode::INSUFFICIENT_STORAGE, "The review inbox is full");
        }
        let saved = (|| -> io::Result<()> {
            let mut file = tempfile::NamedTempFile::new_in(&self.directory)?;
            serde_json::to_writer(&mut file, &proposal)?;
            file.flush()?;
            file.as_file().sync_all()?;
            file.persist_noclobber(self.directory.join(format!("{}.json", proposal.id)))?;
            Ok(())
        })();
        if saved.is_err() {
            return error(
                StatusCode::INTERNAL_SERVER_ERROR,
                "The proposal could not be stored",
            );
        }
        let reply = json(StatusCode::CREATED, &proposal);
        proposals.insert(proposal.id.clone(), proposal);
        reply
    }
}

fn reply(status: StatusCode, content_type: &str, body: impl Into<Bytes>) -> Reply {
    Response::builder()
        .status(status)
        .header(header::CONTENT_TYPE, content_type)
        .header(header::CACHE_CONTROL, "no-store")
        .header(header::X_CONTENT_TYPE_OPTIONS, "nosniff")
        .header(header::REFERRER_POLICY, "no-referrer")
        .header(header::CONTENT_SECURITY_POLICY, "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'")
        .body(Full::new(body.into()))
        .expect("static response headers")
}

fn json(status: StatusCode, value: &impl Serialize) -> Reply {
    reply(
        status,
        "application/json",
        serde_json::to_vec(value).expect("serializable response"),
    )
}

fn error(status: StatusCode, message: &str) -> Reply {
    json(status, &serde_json::json!({ "error": message }))
}

async fn route(state: &State, request: Request<Incoming>) -> Reply {
    let path = request.uri().path();
    if request.method() == Method::GET {
        match path {
            "/review.css" => {
                return reply(
                    StatusCode::OK,
                    "text/css; charset=utf-8",
                    include_str!("review.css"),
                )
            }
            "/" => {
                return reply(
                    StatusCode::OK,
                    "text/html; charset=utf-8",
                    include_str!("review.html"),
                )
            }
            "/review.js" => {
                return reply(
                    StatusCode::OK,
                    "text/javascript; charset=utf-8",
                    include_str!("review.js"),
                )
            }
            _ => {}
        }
    }
    let Some(member) = state.authenticate(&request) else {
        return error(
            StatusCode::UNAUTHORIZED,
            "A valid invitation token is required",
        );
    };
    if request.method() == Method::GET && path == "/api/share" {
        let chapters: Vec<_> = state
            .share
            .chapters
            .iter()
            .map(|chapter| serde_json::json!({"number": chapter.number, "title": chapter.title}))
            .collect();
        return json(
            StatusCode::OK,
            &serde_json::json!({
                "revision": state.revision, "chapters": chapters,
                "can_propose": member.role == Role::Reviewer, "can_review": member.role == Role::Owner,
            }),
        );
    }
    if request.method() == Method::GET && path == "/api/proposals" {
        if member.role != Role::Owner {
            return error(StatusCode::FORBIDDEN, "Only the owner can read the inbox");
        }
        let proposals = state.proposals.lock().expect("proposal lock");
        return json(StatusCode::OK, &proposals.values().collect::<Vec<_>>());
    }
    let chapter_path = path.strip_prefix("/api/chapters/").unwrap_or("");
    let (number, proposal) = chapter_path
        .strip_suffix("/proposals")
        .map_or((chapter_path, false), |number| (number, true));
    let chapter = number.parse::<u32>().ok().and_then(|number| {
        state
            .share
            .chapters
            .iter()
            .find(|chapter| chapter.number == number)
    });
    let Some(chapter) = chapter else {
        return error(StatusCode::NOT_FOUND, "Chapter not shared");
    };
    if request.method() == Method::GET && !proposal {
        return json(StatusCode::OK, chapter);
    }
    if request.method() != Method::POST || !proposal {
        return error(StatusCode::METHOD_NOT_ALLOWED, "Method unavailable");
    }
    if member.role != Role::Reviewer {
        return error(StatusCode::FORBIDDEN, "This role cannot submit a proposal");
    }
    let data = match json_body(request, MAX_INPUT).await {
        Ok(bytes) => bytes,
        Err(reply) => return reply,
    };
    match serde_json::from_slice(&data) {
        Ok(input) => state.submit(member, chapter, input),
        Err(_) => error(StatusCode::BAD_REQUEST, "Invalid proposal"),
    }
}

async fn json_body(request: Request<Incoming>, limit: usize) -> Result<Bytes, Reply> {
    if request
        .headers()
        .get(header::CONTENT_TYPE)
        .and_then(|value| value.to_str().ok())
        != Some("application/json")
    {
        return Err(error(
            StatusCode::UNSUPPORTED_MEDIA_TYPE,
            "Expected application/json",
        ));
    }
    let Ok(data) = Limited::new(request.into_body(), limit).collect().await else {
        return Err(error(
            StatusCode::PAYLOAD_TOO_LARGE,
            "Request is too large or incomplete",
        ));
    };
    Ok(data.to_bytes())
}

enum Service {
    Review(State),
    Live(live::Service),
}

async fn serve(state: Arc<Service>, port: u16) -> io::Result<()> {
    let listener =
        tokio::net::TcpListener::bind(SocketAddrV4::new(Ipv4Addr::LOCALHOST, port)).await?;
    println!("{}", listener.local_addr()?);
    let limit = Arc::new(tokio::sync::Semaphore::new(32));
    loop {
        let (stream, _) = listener.accept().await?;
        let Ok(permit) = Arc::clone(&limit).try_acquire_owned() else {
            continue;
        };
        let state = Arc::clone(&state);
        tokio::spawn(async move {
            let _permit = permit;
            let service = service_fn(|request| async {
                let response = match state.as_ref() {
                    Service::Review(review) => route(review, request).await,
                    Service::Live(live) => live.route(request).await,
                };
                Ok::<_, Infallible>(response)
            });
            let connection = http1::Builder::new()
                .keep_alive(false)
                .serve_connection(TokioIo::new(stream), service);
            let _completed = tokio::time::timeout(Duration::from_secs(10), connection).await;
        });
    }
}

fn run(service: Service, port: &str) -> io::Result<()> {
    let port = port
        .parse()
        .map_err(|_| io::Error::other("invalid loopback port"))?;
    tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?
        .block_on(serve(Arc::new(service), port))
}

fn main() -> io::Result<()> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    match args.as_slice() {
        [cmd] if cmd == "token" => {
            let token = random_token()?;
            println!("{}", serde_json::json!({"token_sha256": digest(token.as_bytes()), "token": token}));
            Ok(())
        }
        [cmd, share, members, directory, port] if cmd == "serve" => {
            let state = State::open(Path::new(share), Path::new(members), PathBuf::from(directory))?;
            run(Service::Review(state), port)
        }
        [cmd, directory] if cmd == "init-live" => {
            let token = live::Service::initialize(Path::new(directory))?;
            println!("{}", serde_json::json!({"token": token}));
            Ok(())
        }
        [cmd, directory, port] if cmd == "live" => {
            run(Service::Live(live::Service::open(Path::new(directory))?), port)
        }
        _ => Err(io::Error::other(
            "usage: lixity-collaboration init-live DIRECTORY | live DIRECTORY PORT | token | serve SHARE.json MEMBERS.json INBOX_DIRECTORY PORT",
        )),
    }
}
