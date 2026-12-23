// SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
// SPDX-License-Identifier: Apache-2.0
//! Evidence about source and wording. Structural checks cannot verify authorship.

use std::collections::{BTreeMap, BTreeSet};
use std::fmt::Write;
use std::path::Path;

use anyhow::{Context, Result, ensure};
use schemars::JsonSchema;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use time::{Date, OffsetDateTime, macros::format_description};

use crate::{assignments, namespace};

/// The provisional record for a single concept. Checks across files require `oct validate`.
#[derive(Debug, Deserialize, Serialize, JsonSchema, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Record {
    pub active: bool,
    pub origin: Origin,
    #[schemars(length(min = 1))]
    pub credits: Vec<Credit>,
}

#[derive(Debug, Deserialize, Serialize, JsonSchema, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Credit {
    #[schemars(regex(pattern = r"^[a-z]{2,3}(-[A-Z][a-z]{3})?(-[A-Z]{2}|-[0-9]{3})?$"))]
    pub language: String,
    #[schemars(range(min = 1))]
    pub position: usize,
    #[schemars(regex(pattern = r"^[0-9a-f]{64}$"))]
    pub sha256: String,
    /// Omission means the concept's origin also covers this description.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub origin: Option<Origin>,
}

#[derive(Debug, Deserialize, Serialize, JsonSchema, PartialEq)]
#[serde(tag = "kind", rename_all = "lowercase", deny_unknown_fields)]
pub enum Origin {
    Crowdsourced {
        #[schemars(length(min = 1))]
        contributor: String,
        #[schemars(regex(pattern = "^https://"))]
        evidence: String,
    },
    Adopted(Box<Source>),
}

/// Each licence still requires a human check of exclusions and field-level rights.
#[derive(Debug, Deserialize, Serialize, JsonSchema, PartialEq)]
pub enum Licence {
    #[serde(rename = "CC0-1.0")]
    Cc0,
    #[serde(rename = "CC-BY-4.0")]
    CcBy,
    #[serde(rename = "OGL-UK-3.0")]
    OglUk,
}

#[derive(Debug, Deserialize, Serialize, JsonSchema, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Source {
    #[schemars(length(min = 1))]
    pub source: String,
    #[schemars(length(min = 1))]
    pub source_id: String,
    #[schemars(length(min = 1))]
    pub release: String,
    #[schemars(regex(pattern = "^https://"))]
    pub url: String,
    #[schemars(regex(pattern = r"^[0-9a-f]{64}$"))]
    pub sha256: String,
    #[schemars(length(min = 1))]
    pub field: String,
    pub licence: Licence,
    #[schemars(regex(pattern = "^https://"))]
    pub licence_url: String,
    #[schemars(length(min = 1))]
    pub attribution: String,
    #[schemars(regex(pattern = r"^\d{4}-\d{2}-\d{2}$"))]
    pub retrieved: String,
    #[schemars(length(min = 1))]
    pub transformation: String,
    #[schemars(regex(pattern = "^https://"))]
    pub human_authorship_evidence: String,
}

fn text(field: &str, value: &str) -> Result<()> {
    ensure!(namespace::valid_text(value), "missing or invalid {field}");
    Ok(())
}

fn evidence(field: &str, value: &str) -> Result<()> {
    let host = value
        .strip_prefix("https://")
        .unwrap_or("")
        .split(['/', '?', '#'])
        .next()
        .unwrap_or("");
    ensure!(
        host.contains('.')
            && host.len() <= 253
            && host.split('.').all(|part| !part.is_empty()
                && part.len() <= 63
                && !part.starts_with('-')
                && !part.ends_with('-')
                && part.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-'))
            && host
                .rsplit('.')
                .next()
                .is_some_and(|last| last.bytes().any(|b| b.is_ascii_alphabetic()))
            && value.matches('#').count() <= 1
            && value.bytes().enumerate().all(|(i, b)| {
                b.is_ascii_alphanumeric()
                    || b"-._~:/?#@!$&'()*+,;=".contains(&b)
                    || (b == b'%'
                        && value
                            .as_bytes()
                            .get(i + 1..i + 3)
                            .is_some_and(|digits| digits.iter().all(u8::is_ascii_hexdigit)))
            }),
        "{field} must refer to public HTTPS evidence"
    );
    Ok(())
}

pub(crate) fn calendar_date(value: &str) -> Result<Date> {
    let date = Date::parse(value, format_description!("[year]-[month]-[day]"))?;
    ensure!(value.len() == 10 && date.year() > 0, "expected YYYY-MM-DD");
    Ok(date)
}

pub fn hash(bytes: &[u8]) -> String {
    let mut hex = String::with_capacity(64);
    for byte in Sha256::digest(bytes) {
        write!(hex, "{byte:02x}").expect("writing into a string cannot fail");
    }
    hex
}

impl Origin {
    fn validate(&self) -> Result<()> {
        match self {
            Self::Crowdsourced {
                contributor,
                evidence: link,
            } => {
                text("contributor", contributor)?;
                evidence("contribution", link)?;
            }
            Self::Adopted(s) => {
                for (field, value) in [
                    ("source", &s.source),
                    ("source_id", &s.source_id),
                    ("release", &s.release),
                    ("field", &s.field),
                    ("attribution", &s.attribution),
                    ("transformation", &s.transformation),
                ] {
                    text(field, value)?;
                }
                evidence("source URL", &s.url)?;
                evidence("licence URL", &s.licence_url)?;
                evidence("human authorship", &s.human_authorship_evidence)?;
                ensure!(
                    s.sha256.len() == 64
                        && s.sha256
                            .bytes()
                            .all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase()),
                    "expected a lower-case source SHA-256"
                );
                let retrieved = calendar_date(&s.retrieved).context("invalid retrieval date")?;
                ensure!(
                    retrieved <= OffsetDateTime::now_utc().date(),
                    "retrieval date is in the future"
                );
            }
        }
        Ok(())
    }
}

/// Print only hashes and blank fields. Never infer authorship, approval or a licence.
pub fn template(root: &Path, id: Option<&str>, adopted: bool) -> Result<Value> {
    let mut credits = Vec::new();
    if let Some(id) = id {
        ensure!(assignments::valid_id(id), "invalid concept identifier");
        assignments::require_plain(root)?;
        let log = namespace::read_text(&root.join("terms"))?;
        ensure!(
            assignments::parse(&log)?.contains_key(id),
            "unknown concept identifier"
        );
        for (language, dir) in namespace::directories(root)? {
            if language == "provenance" {
                continue;
            }
            let path = dir.join(format!("{id}.oct"));
            assignments::require_plain(&path)?;
            if path.try_exists()? {
                for (index, text) in namespace::descriptions(&path)?.iter().enumerate() {
                    credits.push(json!({"language": language, "position": index+1, "sha256": hash(text.as_bytes())}));
                }
            }
        }
        ensure!(!credits.is_empty(), "missing descriptions for {id}");
    } else {
        credits.push(json!({"language": "", "position": 1, "sha256": ""}));
    }
    let origin = if adopted {
        json!({
            "kind":"adopted", "source":"", "source_id":"", "release":"", "url":"",
            "sha256":"", "field":"", "licence":"", "licence_url":"", "attribution":"",
            "retrieved":"", "transformation":"", "human_authorship_evidence":""
        })
    } else {
        json!({"kind":"crowdsourced", "contributor":"", "evidence":""})
    };
    Ok(json!({"active":null, "origin": origin, "credits":credits}))
}

impl Record {
    pub fn validate(&self, descriptions: &BTreeMap<String, Vec<String>>) -> Result<()> {
        self.origin.validate()?;
        let mut covered = BTreeSet::new();
        for credit in &self.credits {
            let lang = &credit.language;
            let n = credit.position;
            let wording = descriptions
                .get(lang)
                .and_then(|lines| lines.get(n.checked_sub(1)?))
                .with_context(|| format!("unknown description {lang}:{n} in provenance"))?;
            ensure!(covered.insert((lang, n)), "duplicate credit for {lang}:{n}");
            ensure!(
                hash(wording.as_bytes()) == credit.sha256,
                "stale provenance for {lang}:{n}"
            );
            if let Some(origin) = &credit.origin {
                origin.validate()?;
            }
        }
        let total: usize = descriptions.values().map(Vec::len).sum();
        ensure!(total == covered.len(), "missing description provenance");
        Ok(())
    }
}
