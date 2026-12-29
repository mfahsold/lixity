//! One private, revisioned set of chapters per service directory.

use super::{
    bearer_digest, digest, error, json, json_body, random_token, read_json, valid_digest, Chapter,
    Member, Reply, MAX_SHARE,
};
use hyper::{body::Incoming, Method, Request, StatusCode};
use serde::{Deserialize, Serialize};
use serde_json::json;
use std::collections::BTreeSet;
use std::fs::{self, File};
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use tokio::sync::Mutex;

const SCHEMA: &str = "lixity-live-room/1";
const MAX_MEMBERS: usize = 100;
const MAX_CHAPTERS: usize = 4096;
const MAX_REVISION: u64 = (1 << 53) - 1;
const MAX_SNAPSHOT: u64 = 2 * MAX_SHARE + 1024 * 1024;
const MAX_REQUEST: usize = MAX_SHARE as usize + 1024;

#[derive(Clone, Copy, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
enum Role {
    Owner,
    Editor,
    Reader,
}

impl Member<Role> {
    // Identify this grant across restarts without exposing the stored credential digest.
    fn grant(&self) -> String {
        digest(format!("lixity-live-grant/1\0{}\0{}", self.token_sha256, self.id).as_bytes())
    }
}

#[derive(Deserialize)]
#[serde(tag = "action", rename_all = "snake_case", deny_unknown_fields)]
enum Command {
    Status {},
    Publish {
        room: String,
        chapters: Vec<Chapter>,
    },
    Invite {
        room: String,
        id: String,
        role: Role,
    },
    Revoke {
        room: String,
        id: String,
        grant: String,
    },
    Read {
        room: String,
        number: u32,
        revision: Option<u64>,
        #[serde(default)]
        original: bool,
    },
    Write {
        room: String,
        number: u32,
        revision: u64,
        text: String,
    },
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct SharedChapter {
    current: Chapter,
    original: String,
    revision: u64,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Room {
    schema_version: String,
    room: String,
    members: Vec<Member<Role>>,
    chapters: Vec<SharedChapter>,
}

fn valid_id(id: &str) -> bool {
    !id.is_empty() && id.len() <= 100 && id.trim() == id && !id.chars().any(char::is_control)
}

// Match the Lixity editor buffer. CodeMirror would silently normalize CR on receipt.
fn valid_text(text: &str) -> bool {
    !text.contains(['\r', '\0'])
}

fn unauthorized() -> Reply {
    error(
        StatusCode::UNAUTHORIZED,
        "A valid invitation token is required",
    )
}

fn forbidden() -> Reply {
    error(
        StatusCode::FORBIDDEN,
        "This role cannot perform the requested action",
    )
}

fn missing_chapter() -> Reply {
    error(StatusCode::NOT_FOUND, "Chapter not shared")
}

fn storage_error() -> Reply {
    error(
        StatusCode::INTERNAL_SERVER_ERROR,
        "Check the room before retrying",
    )
}

impl Room {
    fn validate(&self) -> io::Result<()> {
        let mut ids = BTreeSet::new();
        let mut keys = BTreeSet::new();
        if self.schema_version != SCHEMA
            || !valid_digest(&self.room)
            || self.members.is_empty()
            || self.members.len() > MAX_MEMBERS
            || self.members.iter().enumerate().any(|(index, member)| {
                (index == 0) != (member.role == Role::Owner)
                    || (index == 0 && member.id != "owner")
                    || !valid_id(&member.id)
                    || !ids.insert(&member.id)
                    || !valid_digest(&member.token_sha256)
                    || !keys.insert(&member.token_sha256)
            })
        {
            return Err(io::Error::other("invalid live membership or identity"));
        }
        let mut last_number = 0;
        for chapter in &self.chapters {
            if chapter.current.number <= last_number
                || !(1..=MAX_REVISION).contains(&chapter.revision)
                || !valid_text(&chapter.current.text)
                || !valid_text(&chapter.original)
                || (chapter.revision == 1 && chapter.current.text != chapter.original)
            {
                return Err(io::Error::other("invalid shared chapter or revision"));
            }
            last_number = chapter.current.number;
        }
        if self.chapters.len() > MAX_CHAPTERS || !self.fits(true) || !self.fits(false) {
            return Err(io::Error::other("shared chapters exceed the size limit"));
        }
        Ok(())
    }

    fn fits(&self, original: bool) -> bool {
        #[derive(Serialize)]
        struct Projection<'a> {
            number: u32,
            title: &'a str,
            text: &'a str,
        }
        let chapters: Vec<_> = self
            .chapters
            .iter()
            .map(|chapter| Projection {
                number: chapter.current.number,
                title: &chapter.current.title,
                text: if original {
                    &chapter.original
                } else {
                    &chapter.current.text
                },
            })
            .collect();
        serde_json::to_vec(&chapters).is_ok_and(|bytes| bytes.len() as u64 <= MAX_SHARE)
    }

    fn authenticate(&self, key: &str) -> Option<Role> {
        self.members
            .iter()
            .find(|member| member.token_sha256 == key)
            .map(|member| member.role)
    }

    fn status(&self, role: Role) -> Reply {
        let chapters: Vec<_> = self
            .chapters
            .iter()
            .map(|chapter| json!({"number":chapter.current.number, "title":chapter.current.title}))
            .collect();
        let mut result = json!({"room":self.room, "role":role, "chapters":chapters});
        if role == Role::Owner {
            result["members"] = self
                .members
                .iter()
                .map(|member| json!({"id":member.id, "role":member.role, "grant":member.grant()}))
                .collect();
        }
        json(StatusCode::OK, &result)
    }

    fn read(&self, number: u32, revision: Option<u64>, original: bool) -> Reply {
        let Some(chapter) = self
            .chapters
            .iter()
            .find(|chapter| chapter.current.number == number)
        else {
            return missing_chapter();
        };
        let mut result = json!({"number":number,"revision":chapter.revision});
        if revision != Some(chapter.revision) || original {
            result["text"] = json!(chapter.current.text);
        }
        if original {
            result["original"] = json!(chapter.original);
        }
        json(StatusCode::OK, &result)
    }
}

struct Store {
    directory: PathBuf,
    // Snapshot replacement changes its inode. Lock a stable sibling for the lifetime of the host.
    _lock: File,
    room: Room,
}

fn lock_directory(directory: &Path) -> io::Result<File> {
    let lock = File::options()
        .create(true)
        .truncate(false)
        .write(true)
        .open(directory.join(".live.lock"))?;
    lock.try_lock()
        .map_err(|_| io::Error::other("could not lock live room"))?;
    Ok(lock)
}

fn staged_snapshot(directory: &Path, room: &Room) -> io::Result<tempfile::NamedTempFile> {
    let bytes = serde_json::to_vec(room)?;
    if bytes.len() as u64 > MAX_SNAPSHOT {
        return Err(io::Error::other("room snapshot exceeds the size limit"));
    }
    let mut snapshot = tempfile::NamedTempFile::new_in(directory)?;
    snapshot.write_all(&bytes)?;
    snapshot.as_file().sync_all()?;
    Ok(snapshot)
}

#[cfg(unix)]
fn sync_directory(directory: &Path) -> io::Result<()> {
    File::open(directory)?.sync_all()
}

impl Store {
    fn commit(&mut self, next: Room, receipt: Reply) -> Reply {
        let saved = staged_snapshot(&self.directory, &next)
            .and_then(|file| Ok(file.persist(self.directory.join("live.json"))?));
        if saved.is_err() {
            return storage_error();
        }
        // The rename is visible even if the directory sync fails. Keep memory aligned with disk.
        self.room = next;
        #[cfg(unix)]
        if sync_directory(&self.directory).is_err() {
            return storage_error();
        }
        receipt
    }

    fn publish(&mut self, chapters: Vec<Chapter>) -> Reply {
        if !self.room.chapters.is_empty() {
            return error(StatusCode::CONFLICT, "Room already published");
        }
        if chapters.is_empty()
            || chapters[0].number == 0
            || chapters
                .windows(2)
                .any(|pair| pair[0].number >= pair[1].number)
        {
            return error(StatusCode::BAD_REQUEST, "Expected ordered chapter numbers");
        }
        if chapters.iter().any(|chapter| !valid_text(&chapter.text)) {
            return error(StatusCode::BAD_REQUEST, "Expected LF text without NUL");
        }
        let mut next = self.room.clone();
        next.chapters = chapters
            .into_iter()
            .map(|chapter| SharedChapter {
                original: chapter.text.clone(),
                current: chapter,
                revision: 1,
            })
            .collect();
        if next.chapters.len() > MAX_CHAPTERS || !next.fits(false) {
            return error(
                StatusCode::PAYLOAD_TOO_LARGE,
                "Too many shared chapters or bytes",
            );
        }
        let receipt = next.status(Role::Owner);
        self.commit(next, receipt)
    }

    fn invite(&mut self, id: String, role: Role) -> Reply {
        if role == Role::Owner {
            return forbidden();
        }
        if !valid_id(&id) {
            return error(StatusCode::BAD_REQUEST, "Invalid participant identifier");
        }
        if self.room.members.iter().any(|member| member.id == id) {
            return error(
                StatusCode::CONFLICT,
                "Participant identifier already in use",
            );
        }
        if self.room.members.len() >= MAX_MEMBERS {
            return error(
                StatusCode::INSUFFICIENT_STORAGE,
                "Participant limit reached",
            );
        }
        let Ok(token) = random_token() else {
            return storage_error();
        };
        let member = Member {
            id,
            role,
            token_sha256: digest(token.as_bytes()),
        };
        let receipt = json(
            StatusCode::OK,
            &json!({"id":member.id, "role":role, "token":token, "grant":member.grant()}),
        );
        let mut next = self.room.clone();
        next.members.push(member);
        self.commit(next, receipt)
    }

    fn revoke(&mut self, id: String, grant: String) -> Reply {
        if !valid_digest(&grant) {
            return error(StatusCode::BAD_REQUEST, "Invalid participant grant");
        }
        let Some(index) = self.room.members.iter().position(|member| member.id == id) else {
            return error(StatusCode::NOT_FOUND, "Participant not found");
        };
        if self.room.members[index].role == Role::Owner {
            return forbidden();
        }
        if self.room.members[index].grant() != grant {
            return error(StatusCode::CONFLICT, "Participant grant changed");
        }
        let mut next = self.room.clone();
        next.members.remove(index);
        self.commit(next, json(StatusCode::OK, &json!({"id":id, "grant":grant})))
    }

    fn write(&mut self, number: u32, revision: u64, text: String) -> Reply {
        if !valid_text(&text) {
            return error(StatusCode::BAD_REQUEST, "Expected LF text without NUL");
        }
        let Some(index) = self
            .room
            .chapters
            .iter()
            .position(|chapter| chapter.current.number == number)
        else {
            return missing_chapter();
        };
        let chapter = &self.room.chapters[index];
        if chapter.revision != revision {
            return error(StatusCode::CONFLICT, "Chapter revision changed");
        }
        if chapter.current.text == text {
            return self.room.read(number, None, false);
        }
        if revision >= MAX_REVISION {
            return error(
                StatusCode::INSUFFICIENT_STORAGE,
                "Chapter revision limit reached",
            );
        }
        let mut next = self.room.clone();
        next.chapters[index].current.text = text;
        next.chapters[index].revision += 1;
        if !next.fits(false) {
            return error(
                StatusCode::PAYLOAD_TOO_LARGE,
                "Shared chapters exceed the size limit",
            );
        }
        let receipt = next.read(number, None, false);
        self.commit(next, receipt)
    }

    fn process(&mut self, key: &str, command: Command) -> Reply {
        // A revocation may have completed while the HTTP body was arriving.
        let Some(role) = self.room.authenticate(key) else {
            return unauthorized();
        };
        let room = match &command {
            Command::Status {} => return self.room.status(role),
            Command::Read { room, .. }
            | Command::Write { room, .. }
            | Command::Publish { room, .. }
            | Command::Invite { room, .. }
            | Command::Revoke { room, .. } => room,
        };
        if room != &self.room.room {
            return error(StatusCode::CONFLICT, "Room changed");
        }
        match command {
            Command::Read {
                number,
                revision,
                original,
                ..
            } if !original || role == Role::Owner => self.room.read(number, revision, original),
            Command::Write {
                number,
                revision,
                text,
                ..
            } if role != Role::Reader => self.write(number, revision, text),
            Command::Publish { chapters, .. } if role == Role::Owner => self.publish(chapters),
            Command::Invite {
                id, role: invited, ..
            } if role == Role::Owner => self.invite(id, invited),
            Command::Revoke { id, grant, .. } if role == Role::Owner => self.revoke(id, grant),
            _ => forbidden(),
        }
    }
}

pub(super) struct Service(Arc<Mutex<Store>>);

impl Service {
    pub(super) fn initialize(directory: &Path) -> io::Result<String> {
        let mut builder = fs::DirBuilder::new();
        #[cfg(unix)]
        {
            use std::os::unix::fs::DirBuilderExt;
            builder.mode(0o700);
        }
        builder.recursive(true).create(directory)?;
        let _lock = lock_directory(directory)?;
        let token = random_token()?;
        let room = Room {
            schema_version: SCHEMA.to_owned(),
            room: random_token()?,
            members: vec![Member {
                id: "owner".to_owned(),
                role: Role::Owner,
                token_sha256: digest(token.as_bytes()),
            }],
            chapters: Vec::new(),
        };
        staged_snapshot(directory, &room)?.persist_noclobber(directory.join("live.json"))?;
        #[cfg(unix)]
        sync_directory(directory)?;
        Ok(token)
    }

    pub(super) fn open(directory: &Path) -> io::Result<Self> {
        let lock = lock_directory(directory)?;
        let room: Room = read_json(&directory.join("live.json"), MAX_SNAPSHOT)?;
        room.validate()?;
        Ok(Self(Arc::new(Mutex::new(Store {
            directory: directory.to_owned(),
            _lock: lock,
            room,
        }))))
    }

    pub(super) async fn route(&self, request: Request<Incoming>) -> Reply {
        if request.uri().path() != "/api/live/v1" || request.uri().query().is_some() {
            return error(StatusCode::NOT_FOUND, "Unknown route");
        }
        if request.method() != Method::POST {
            return error(StatusCode::METHOD_NOT_ALLOWED, "Expected POST");
        }
        let Some(key) = bearer_digest(&request) else {
            return unauthorized();
        };
        if self.0.lock().await.room.authenticate(&key).is_none() {
            return unauthorized();
        }
        let data = match json_body(request, MAX_REQUEST).await {
            Ok(data) => data,
            Err(response) => return response,
        };
        let store = Arc::clone(&self.0);
        // Keep disk I/O off the single network thread and finish any started commit on disconnect.
        tokio::task::spawn_blocking(move || {
            let Ok(command) = serde_json::from_slice(&data) else {
                return error(StatusCode::BAD_REQUEST, "Invalid live request");
            };
            store.blocking_lock().process(&key, command)
        })
        .await
        .unwrap_or_else(|_| storage_error())
    }
}
