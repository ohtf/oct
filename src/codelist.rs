// SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
// SPDX-License-Identifier: Apache-2.0
//! Offline membership composition for the portable profile in spec/codelists.md.
//! This has no authority to validate a clinical display, status or licence.

use std::collections::{BTreeMap, BTreeSet};
use std::fs::File;
use std::io::Read;
use std::path::Path;

use anyhow::{Context, Result, bail, ensure};
use noyalib::policy::{DenyAnchors, DenyTags};
use serde::{Deserialize, Serialize};
use time::{Date, macros::format_description};

use crate::{assignments, provenance};

const MAX_FILE: usize = 4 * 1024 * 1024;
const MAX_HEADER: usize = 64 * 1024;
const MAX_TOTAL: usize = 16 * 1024 * 1024;
const MAX_FILES: usize = 64;
const MAX_DEPTH: usize = 16;
const MAX_VISITS: usize = 4096;
const MAX_ROWS: usize = 1_000_000;

#[derive(Debug, Deserialize, Serialize)]
#[serde(untagged, deny_unknown_fields)]
enum Terminology {
    Classic(String),
    Qualified {
        profile: u8,
        releases: BTreeMap<String, String>,
    },
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Author {
    name: String,
    orcid: Option<String>,
    affiliation: Option<String>,
    role: Option<String>,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Warning {
    code: String,
    severity: String,
    message: String,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Header {
    id: String,
    version: u32,
    title: String,
    description: String,
    terminology: Terminology,
    snomed_release: Option<String>,
    status: String,
    created: String,
    updated: String,
    licence: String,
    copyright: String,
    appropriate_use: String,
    misuse: String,
    #[serde(default)]
    includes: Vec<String>,
    #[serde(default)]
    authors: Vec<Author>,
    organisation: Option<String>,
    methodology: Option<String>,
    population: Option<String>,
    #[serde(default)]
    care_setting: Vec<String>,
    #[serde(default)]
    tags: Vec<String>,
    #[serde(default)]
    warnings: Vec<Warning>,
    opencodelists_id: Option<String>,
    opencodelists_url: Option<String>,
    canonical_url: Option<String>,
}

fn slug(text: &str) -> bool {
    text.len() <= 64
        && text.split('-').all(|part| {
            !part.is_empty()
                && part
                    .bytes()
                    .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit())
        })
}

fn include_id(name: &str) -> &str {
    name.strip_suffix(".codelist").unwrap_or(name)
}

impl Header {
    fn validate(&self, id: &str) -> Result<()> {
        ensure!(
            self.id == id && self.version > 0,
            "expected id {id} and a positive revision"
        );
        ensure!(self.status == "draft", "only draft codelists are supported");
        let format = format_description!("[year]-[month]-[day]");
        ensure!(
            Date::parse(&self.created, format)? <= Date::parse(&self.updated, format)?,
            "reversed dates"
        );
        let required = [
            &self.title,
            &self.description,
            &self.licence,
            &self.copyright,
            &self.appropriate_use,
            &self.misuse,
        ];
        let optional = [
            &self.organisation,
            &self.methodology,
            &self.population,
            &self.opencodelists_id,
            &self.opencodelists_url,
            &self.canonical_url,
        ];
        let mut fields = required
            .into_iter()
            .chain(optional.into_iter().flatten())
            .chain(&self.care_setting)
            .chain(&self.tags)
            .chain(self.authors.iter().flat_map(|a| {
                [
                    Some(&a.name),
                    a.orcid.as_ref(),
                    a.affiliation.as_ref(),
                    a.role.as_ref(),
                ]
                .into_iter()
                .flatten()
            }))
            .chain(
                self.warnings
                    .iter()
                    .flat_map(|w| [&w.code, &w.severity, &w.message]),
            );
        ensure!(
            fields.all(|s| !s.trim().is_empty()),
            "empty codelist metadata"
        );
        match &self.terminology {
            Terminology::Classic(name) => ensure!(
                name == "SNOMED CT"
                    && self
                        .snomed_release
                        .as_ref()
                        .is_some_and(|s| !s.trim().is_empty()),
                "classic lists require SNOMED CT and snomed_release"
            ),
            Terminology::Qualified { profile, releases } => ensure!(
                *profile == 2
                    && self.snomed_release.is_none()
                    && !releases.is_empty()
                    && releases
                        .iter()
                        .all(|(name, value)| slug(name) && !value.trim().is_empty()),
                "expected qualified profile 2 with named releases"
            ),
        }
        let mut unique = BTreeSet::new();
        for id in self.includes.iter().map(|s| include_id(s)) {
            ensure!(
                slug(id) && unique.insert(id),
                "invalid or repeated local include"
            );
        }
        Ok(())
    }

    fn accepts(&self, child: &Self) -> bool {
        match (&self.terminology, &child.terminology) {
            (Terminology::Classic(_), Terminology::Classic(_)) => {
                self.snomed_release == child.snomed_release
            }
            (Terminology::Classic(_), Terminology::Qualified { .. }) => false,
            (Terminology::Qualified { releases, .. }, Terminology::Classic(_)) => {
                releases.get("sct") == child.snomed_release.as_ref()
            }
            (
                Terminology::Qualified { releases, .. },
                Terminology::Qualified {
                    releases: other, ..
                },
            ) => other
                .iter()
                .all(|(namespace, value)| releases.get(namespace) == Some(value)),
        }
    }

    fn reference(&self, token: &str) -> Result<String> {
        let (namespace, identifier) = match &self.terminology {
            Terminology::Classic(_) => ("sct", token),
            Terminology::Qualified { releases, .. } => {
                let (key, id) = token
                    .split_once(':')
                    .context("expected namespace:identifier")?;
                ensure!(releases.contains_key(key), "undeclared namespace");
                (key, id)
            }
        };
        let valid = match namespace {
            "oct" => assignments::valid_id(identifier),
            "sct" => {
                (6..=18).contains(&identifier.len())
                    && identifier.bytes().all(|c| c.is_ascii_digit())
            }
            _ => {
                identifier.len() <= 128
                    && identifier.starts_with(|c: char| c.is_ascii_alphanumeric())
                    && identifier
                        .bytes()
                        .all(|c| c.is_ascii_alphanumeric() || b".-_".contains(&c))
            }
        };
        ensure!(valid, "invalid {namespace} identifier");
        Ok(format!("{namespace}:{identifier}"))
    }
}

#[derive(Debug, Clone, Serialize)]
pub struct Member {
    pub reference: String,
    pub display: String,
    pub source: String,
    pub line: usize,
}

#[derive(Debug, Serialize)]
struct Source {
    sha256: String,
    metadata: Header,
    excluded: Vec<Member>,
    pending: Vec<Member>,
    #[serde(skip)]
    direct: Vec<Member>,
}

fn parse(id: &str, text: &str) -> Result<Source> {
    let mut lines = text.split_inclusive('\n');
    ensure!(
        matches!(lines.next(), Some("---\n" | "---\r\n")),
        "expected opening ---"
    );
    let mut header = String::new();
    let mut number = 1;
    loop {
        let line = lines.next().context("expected closing ---")?;
        number += 1;
        if matches!(line, "---\n" | "---\r\n" | "---") {
            break;
        }
        ensure!(header.len() + line.len() <= MAX_HEADER, "header too large");
        header.push_str(line);
    }
    let config = noyalib::ParserConfig::serde_yaml_compat()
        .plain_scalar_strings(true)
        .duplicate_key_policy(noyalib::DuplicateKeyPolicy::Error)
        .max_depth(16)
        .max_document_length(MAX_HEADER)
        .with_policy(DenyAnchors)
        .with_policy(DenyTags);
    let metadata: Header =
        noyalib::from_str_with_config(&header, &config).context("invalid YAML header")?;
    metadata.validate(id)?;
    let mut source = Source {
        metadata,
        sha256: provenance::hash(text.as_bytes()),
        direct: Vec::new(),
        excluded: Vec::new(),
        pending: Vec::new(),
    };
    let mut seen = BTreeSet::new();
    for raw in lines {
        number += 1;
        let line = raw.trim();
        if line.is_empty()
            || line == "# concepts"
            || line.starts_with("# -- ")
            || (matches!(source.metadata.terminology, Terminology::Classic(_))
                && line.starts_with("# Resolved snapshot of "))
        {
            continue;
        }
        let (row, destination) = if let Some(row) = line.strip_prefix("# ? ") {
            (row, &mut source.pending)
        } else if let Some(row) = line.strip_prefix("# ") {
            (row, &mut source.excluded)
        } else {
            (line, &mut source.direct)
        };
        let (token, rest) = row
            .trim_start()
            .split_once(char::is_whitespace)
            .with_context(|| format!("missing display on line {number}"))?;
        let reference = source
            .metadata
            .reference(token)
            .with_context(|| format!("line {number}"))?;
        let rest = rest.trim();
        let display = rest.split_once(" #").map_or(rest, |(s, _)| s).trim();
        ensure!(
            !display.is_empty()
                && !display.starts_with('#')
                && display.chars().all(crate::namespace::printable),
            "invalid display on line {number}"
        );
        ensure!(
            seen.insert(reference.clone()),
            "duplicate reference on line {number}"
        );
        destination.push(Member {
            reference,
            display: display.to_owned(),
            source: id.to_owned(),
            line: number,
        });
    }
    Ok(source)
}

#[derive(Debug, Serialize)]
pub struct Composition {
    status: &'static str,
    verification: &'static str,
    pub root: String,
    pub members: Vec<Member>,
    sources: BTreeMap<String, Source>,
}

/// Read each input once, with no registry, filesystem search or network fallback.
pub fn resolve(path: &Path) -> Result<Composition> {
    let root = path
        .file_name()
        .and_then(|s| s.to_str())
        .and_then(|s| s.strip_suffix(".codelist"))
        .filter(|s| slug(s))
        .context("expected <slug>.codelist")?;
    let mut sources = BTreeMap::new();
    let mut pending = vec![root.to_owned()];
    let mut total = 0;
    while let Some(id) = pending.pop() {
        if sources.contains_key(&id) {
            continue;
        }
        ensure!(sources.len() < MAX_FILES, "too many codelists");
        let file = path.with_file_name(format!("{id}.codelist"));
        assignments::require_plain(&file)?;
        ensure!(file.is_file(), "missing codelist {id}");
        let mut text = String::new();
        File::open(&file)?
            .take((MAX_FILE + 1) as u64)
            .read_to_string(&mut text)?;
        total += text.len();
        ensure!(
            text.len() <= MAX_FILE && total <= MAX_TOTAL,
            "codelist size limit exceeded"
        );
        let source = parse(&id, &text).with_context(|| format!("reading {id}.codelist"))?;
        pending.extend(
            source
                .metadata
                .includes
                .iter()
                .map(|name| include_id(name).to_owned()),
        );
        sources.insert(id, source);
    }
    let mut traversal = Traversal::default();
    let members = traversal
        .expand(&sources[root], &sources)?
        .into_iter()
        .cloned()
        .collect();
    Ok(Composition {
        status: "research-only",
        verification: "structural-only",
        root: root.to_owned(),
        members,
        sources,
    })
}

#[derive(Default)]
struct Traversal<'a> {
    ancestors: BTreeSet<&'a str>,
    visits: usize,
    rows: usize,
}

impl<'a> Traversal<'a> {
    fn expand(
        &mut self,
        current: &'a Source,
        files: &'a BTreeMap<String, Source>,
    ) -> Result<Vec<&'a Member>> {
        ensure!(
            self.ancestors.insert(&current.metadata.id),
            "include cycle at {}",
            current.metadata.id
        );
        self.visits += 1;
        ensure!(
            self.ancestors.len() <= MAX_DEPTH && self.visits <= MAX_VISITS,
            "codelist traversal limit exceeded"
        );
        self.rows += current.direct.len() + current.pending.len() + current.excluded.len();
        ensure!(self.rows <= MAX_ROWS, "codelist row limit exceeded");
        let mut positions = BTreeMap::new();
        let mut ordered = Vec::new();
        for name in &current.metadata.includes {
            let child = &files[include_id(name)];
            if !current.metadata.accepts(&child.metadata) {
                bail!("incompatible terminology or release in {name}");
            }
            for member in self.expand(child, files)? {
                self.rows += 1;
                ensure!(self.rows <= MAX_ROWS, "codelist row limit exceeded");
                positions.entry(&member.reference).or_insert_with(|| {
                    ordered.push(member);
                    ordered.len() - 1
                });
            }
        }
        for member in &current.direct {
            if let Some(&index) = positions.get(&member.reference) {
                ordered[index] = member;
            } else {
                positions.insert(&member.reference, ordered.len());
                ordered.push(member);
            }
        }
        for member in &current.excluded {
            positions.remove(&member.reference);
        }
        ordered.retain(|member| positions.contains_key(&member.reference));
        self.ancestors.remove(current.metadata.id.as_str());
        Ok(ordered)
    }
}
