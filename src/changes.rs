// SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
// SPDX-License-Identifier: Apache-2.0
//! Find changes requiring human review, even when the assignment log is unchanged.

use std::collections::{BTreeMap, BTreeSet};
use std::path::Path;

use anyhow::{Context, Result, ensure};
use serde::Serialize;

use crate::assignments;
use crate::namespace::{Concept, Snapshot, folded};
use crate::provenance::{Credit, Origin, hash};

#[derive(Debug, Serialize)]
pub struct Report {
    pub schema: u8,
    pub status: &'static str,
    pub verification: &'static str,
    pub previous: Revision,
    pub current: Revision,
    pub changes: Vec<Change>,
}

#[derive(Debug, Serialize)]
pub struct Revision {
    pub concepts: usize,
    pub log_sha256: String,
    pub build_sha256: String,
}

impl Revision {
    fn new(snapshot: &Snapshot, log: &str) -> Result<Self> {
        // Match the bytes of `oct build --format json` redirected to a file.
        let mut bytes = serde_json::to_vec(snapshot)?;
        bytes.push(b'\n');
        Ok(Self {
            concepts: snapshot.concepts.len(),
            log_sha256: hash(log.as_bytes()),
            build_sha256: hash(&bytes),
        })
    }
}

#[derive(Debug, Serialize)]
pub struct Change {
    pub identifier: String,
    pub active_before: Option<bool>,
    pub active_after: bool,
    pub origin_changed: bool,
    pub credit_sequence_changed: bool,
    pub descriptions: Vec<DescriptionChange>,
}

#[derive(Debug, Serialize)]
pub struct DescriptionChange {
    pub language: String,
    pub position: usize,
    pub wording: Wording,
    pub origin_changed: bool,
    pub previous_identifiers: Vec<String>,
}

#[derive(Debug, Serialize, PartialEq)]
#[serde(rename_all = "lowercase")]
pub enum Wording {
    Added,
    Removed,
    Replaced,
    Unchanged,
}

// Match credits by position, independent of the order of the JSON array. Compare
// the exact description and both the override and the origin it resolves to.
struct Line<'a> {
    text: &'a str,
    source: &'a Origin,
    inherited: bool,
}

fn key(credit: &Credit) -> (&str, usize) {
    (&credit.language, credit.position)
}

fn lines(concept: &Concept) -> BTreeMap<(&str, usize), Line<'_>> {
    concept
        .record
        .credits
        .iter()
        .map(|credit| {
            let (lang, n) = key(credit);
            let line = Line {
                text: &concept.descriptions[lang][n - 1],
                source: credit.origin.as_ref().unwrap_or(&concept.record.origin),
                inherited: credit.origin.is_none(),
            };
            ((lang, n), line)
        })
        .collect()
}

type PriorUse<'a> = BTreeMap<(&'a str, String), Vec<&'a str>>;

fn compare_concept(
    previous: Option<&Concept>,
    current: &Concept,
    prior_use: &PriorUse<'_>,
) -> Option<Change> {
    if previous == Some(current) {
        return None;
    }
    let before = previous.map(lines).unwrap_or_default();
    let after = lines(current);
    let active_before = previous.map(|c| c.record.active);
    let active_after = current.record.active;
    let origin_changed = previous.is_none_or(|c| c.record.origin != current.record.origin);
    let credit_sequence_changed = previous.is_none_or(|c| {
        !c.record
            .credits
            .iter()
            .map(key)
            .eq(current.record.credits.iter().map(key))
    });
    let mut descriptions = Vec::new();
    let positions: BTreeSet<_> = before.keys().chain(after.keys()).copied().collect();
    for (language, position) in positions {
        let a = before.get(&(language, position));
        let b = after.get(&(language, position));
        let wording = match (a, b) {
            (None, _) => Wording::Added,
            (_, None) => Wording::Removed,
            (Some(a), Some(b)) if a.text != b.text => Wording::Replaced,
            _ => Wording::Unchanged,
        };
        let changed = a.map(|l| (l.source, l.inherited)) != b.map(|l| (l.source, l.inherited));
        let mut previous_identifiers = Vec::new();
        if active_after
            && (active_before != Some(true) || wording != Wording::Unchanged)
            && let Some(line) = b
            && let Some(ids) = prior_use.get(&(language, folded(line.text)))
        {
            previous_identifiers.extend(
                ids.iter()
                    .filter(|&&id| id != current.identifier)
                    .map(|&id| id.to_owned()),
            );
        }
        if wording != Wording::Unchanged || changed || !previous_identifiers.is_empty() {
            descriptions.push(DescriptionChange {
                language: language.to_owned(),
                position,
                wording,
                origin_changed: changed,
                previous_identifiers,
            });
        }
    }
    Some(Change {
        identifier: current.identifier.clone(),
        active_before,
        active_after,
        origin_changed,
        credit_sequence_changed,
        descriptions,
    })
}

/// Validate two frozen namespaces and return only identifiers, positions and change flags.
/// This cannot determine whether the clinical meaning or the right to use the text changed.
pub fn compare(root: &Path, previous: &Path) -> Result<Report> {
    ensure!(
        root.canonicalize()? != previous.canonicalize()?,
        "use a separate previous namespace"
    );
    let (old, old_log) = Snapshot::load_with_log(previous, None).context("previous namespace")?;
    let (new, new_log) = Snapshot::load_with_log(root, None).context("current namespace")?;
    assignments::preserves(&new_log, &old_log)?;

    let mut prior_use = PriorUse::new();
    let mut assigned = BTreeMap::new();
    for concept in &old.concepts {
        assigned.insert(concept.identifier.as_str(), concept);
        for (language, texts) in &concept.descriptions {
            for text in texts {
                prior_use
                    .entry((language, folded(text)))
                    .or_default()
                    .push(&concept.identifier);
            }
        }
    }
    let changes = new
        .concepts
        .iter()
        .filter_map(|concept| {
            let prior = assigned.get(concept.identifier.as_str()).copied();
            compare_concept(prior, concept, &prior_use)
        })
        .collect();
    Ok(Report {
        schema: 1,
        status: "research-only",
        verification: "structural-only",
        previous: Revision::new(&old, &old_log)?,
        current: Revision::new(&new, &new_log)?,
        changes,
    })
}
