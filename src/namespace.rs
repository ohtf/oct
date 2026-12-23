// SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
// SPDX-License-Identifier: Apache-2.0
//! One creation record per concept. Each locale provides one or more descriptions.

use std::collections::{BTreeMap, BTreeSet};
use std::fs;
use std::path::{Path, PathBuf};

use anyhow::{Context, Result, ensure};
use serde::Serialize;
use unicode_normalization::UnicodeNormalization;

use crate::assignments::{self, require_plain, valid_id};
use crate::provenance::Record;

#[derive(Debug, Serialize, PartialEq)]
pub struct Concept {
    pub identifier: String,
    pub created: String,
    pub descriptions: BTreeMap<String, Vec<String>>,
    #[serde(flatten)]
    pub record: Record,
}

#[derive(Debug, Serialize)]
pub struct Snapshot {
    pub schema: u8,
    pub status: &'static str,
    pub concepts: Vec<Concept>,
}

/// A deliberately small, canonical BCP 47 subset: language, optional script and region.
pub fn valid_language(language: &str) -> bool {
    let mut parts = language.split('-');
    let lang = parts.next().unwrap_or("");
    if !(2..=3).contains(&lang.len()) || !lang.bytes().all(|b| b.is_ascii_lowercase()) {
        return false;
    }
    let mut region = parts.next();
    if let Some(script) = region.filter(|s| s.len() == 4) {
        if !script.as_bytes()[0].is_ascii_uppercase()
            || !script[1..].bytes().all(|b| b.is_ascii_lowercase())
        {
            return false;
        }
        region = parts.next();
    }
    region.is_none_or(|s| {
        (s.len() == 2 && s.bytes().all(|b| b.is_ascii_uppercase()))
            || (s.len() == 3 && s.bytes().all(|b| b.is_ascii_digit()))
    }) && parts.next().is_none()
}

pub(crate) fn entries(directory: &Path) -> Result<Vec<PathBuf>> {
    require_plain(directory)?;
    let mut paths = fs::read_dir(directory)
        .with_context(|| format!("cannot read directory {}", directory.display()))?
        .map(|entry| entry.map(|e| e.path()))
        .collect::<std::io::Result<Vec<_>>>()?;
    paths.sort();
    for path in &paths {
        require_plain(path)?;
    }
    Ok(paths)
}

/// Check the layout before interpreting any files, even when drafts are incomplete.
/// An unknown profile marker must also stop the allocator and provenance templates.
pub(crate) fn directories(root: &Path) -> Result<Vec<(String, PathBuf)>> {
    let mut result = Vec::new();
    for path in entries(root)? {
        let name = path
            .file_name()
            .and_then(|s| s.to_str())
            .context("invalid path encoding")?;
        if matches!(name, "terms" | ".mint.lock") && path.is_file() {
            continue;
        }
        ensure!(
            path.is_dir() && (name == "provenance" || valid_language(name)),
            "invalid locale or unsupported namespace entry: {name}"
        );
        result.push((name.to_owned(), path));
    }
    Ok(result)
}

fn file_id(path: &Path, extension: &str) -> Result<String> {
    let id = path.file_stem().and_then(|s| s.to_str()).unwrap_or("");
    ensure!(
        path.is_file() && path.extension().is_some_and(|s| s == extension) && valid_id(id),
        "invalid {extension} file: {}",
        path.display()
    );
    Ok(id.to_owned())
}

pub(crate) fn read_text(path: &Path) -> Result<String> {
    require_plain(path)?;
    ensure!(
        path.is_file(),
        "expected a regular file: {}",
        path.display()
    );
    fs::read_to_string(path).with_context(|| format!("cannot read {} as UTF-8", path.display()))
}

fn printable(c: char) -> bool {
    // Unicode 17.0 General_Category=Cf, except joiners used in written words.
    // Also reject line separators, the reserved U+2065 and unused tag characters.
    !c.is_control()
        && !matches!(
            c, '\u{ad}' | '\u{600}'..='\u{605}' | '\u{61c}' | '\u{6dd}' | '\u{70f}' |
            '\u{890}'..='\u{891}' | '\u{8e2}' | '\u{180e}' | '\u{200b}' | '\u{200e}' | '\u{200f}' |
            '\u{2028}'..='\u{202e}' | '\u{2060}'..='\u{206f}' | '\u{feff}' | '\u{fff9}'..='\u{fffb}' |
            '\u{110bd}' | '\u{110cd}' | '\u{13430}'..='\u{1343f}' | '\u{1bca0}'..='\u{1bca3}' |
            '\u{1d173}'..='\u{1d17a}' | '\u{e0000}'..='\u{e00ff}' | '\u{e01f0}'..='\u{e0fff}'
        )
}

/// Keep joiners and combining marks within text, but never accept them as the entire value.
pub(crate) fn valid_text(text: &str) -> bool {
    text.trim() == text
        && text.chars().all(printable)
        && text.chars().any(|c| {
            !c.is_whitespace()
                && !unicode_normalization::char::is_combining_mark(c)
                && !matches!(
                    c,
                    '\u{200c}'
                        | '\u{200d}'
                        | '\u{115f}'
                        | '\u{1160}'
                        | '\u{2800}'
                        | '\u{3164}'
                        | '\u{ffa0}'
                )
        })
}

pub(crate) fn descriptions(path: &Path) -> Result<Vec<String>> {
    let text = read_text(path)?;
    let mut values = Vec::new();
    for (index, line) in text.lines().enumerate() {
        ensure!(
            valid_text(line),
            "invalid description in {} at line {}",
            path.display(),
            index + 1
        );
        values.push(line.to_owned());
    }
    ensure!(
        !values.is_empty(),
        "empty description file: {}",
        path.display()
    );
    Ok(values)
}

pub fn folded(text: &str) -> String {
    text.nfc()
        .collect::<String>()
        .to_lowercase()
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ")
}

impl Snapshot {
    /// Read all inputs before exposing any output. A failed validation yields no partial build.
    pub fn load(root: &Path, baseline: Option<&Path>) -> Result<Self> {
        Self::load_with_log(root, baseline).map(|(snapshot, _)| snapshot)
    }

    /// Keep the exact log used to build the snapshot when comparing two frozen directories.
    pub(crate) fn load_with_log(root: &Path, baseline: Option<&Path>) -> Result<(Self, String)> {
        require_plain(root)?;
        let log = read_text(&root.join("terms"))?;
        let assigned = assignments::checked_history(&log, baseline)?;
        ensure!(!assigned.is_empty(), "empty creation log");
        let mut files = BTreeMap::<String, BTreeMap<String, Vec<String>>>::new();
        let mut records = BTreeMap::<String, Record>::new();
        for (name, path) in directories(root)? {
            match name.as_str() {
                "provenance" => {
                    for file in entries(&path)? {
                        let id = file_id(&file, "json")?;
                        ensure!(assigned.contains_key(&id), "orphan provenance for {id}");
                        let record = serde_json::from_str(&read_text(&file)?)
                            .with_context(|| format!("invalid provenance in {}", file.display()))?;
                        records.insert(id, record);
                    }
                }
                language => {
                    for file in entries(&path)? {
                        let id = file_id(&file, "oct")?;
                        ensure!(assigned.contains_key(&id), "orphan description for {id}");
                        files
                            .entry(id)
                            .or_default()
                            .insert(language.to_owned(), descriptions(&file)?);
                    }
                }
            }
        }
        let mut concepts = Vec::with_capacity(assigned.len());
        let mut seen = BTreeMap::new();
        for (identifier, created) in assigned {
            let descriptions = files
                .remove(&identifier)
                .with_context(|| format!("missing descriptions for {identifier}"))?;
            let record = records
                .remove(&identifier)
                .with_context(|| format!("missing provenance for {identifier}"))?;
            record
                .validate(&descriptions)
                .with_context(|| format!("invalid provenance for {identifier}"))?;
            for (language, lines) in &descriptions {
                let mut local = BTreeSet::new();
                for line in lines {
                    let key = folded(line);
                    ensure!(
                        !key.is_empty() && local.insert(key.clone()),
                        "duplicate description for {identifier} ({language})"
                    );
                    if record.active
                        && let Some(other) =
                            seen.insert((language.clone(), key), identifier.clone())
                    {
                        anyhow::bail!(
                            "duplicate active description in {language}: {other} and {identifier}; review both meanings"
                        );
                    }
                }
            }
            concepts.push(Concept {
                identifier,
                created,
                descriptions,
                record,
            });
        }
        let snapshot = Self {
            schema: 1,
            status: "research-only",
            concepts,
        };
        Ok((snapshot, log))
    }
}
