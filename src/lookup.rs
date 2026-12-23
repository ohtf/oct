// SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
// SPDX-License-Identifier: Apache-2.0
//! Separate validated lookup from searches over unsaved drafts.

use std::collections::BTreeMap;
use std::fs;
use std::path::{Path, PathBuf};

use anyhow::{Context, Result, ensure};
use serde::Serialize;

use crate::namespace::{Snapshot, entries, folded};

#[derive(Debug, Serialize)]
pub struct Hit<'a> {
    pub identifier: &'a str,
    pub language: &'a str,
    pub preferred: &'a str,
    pub matched: &'a str,
    pub active: bool,
}

impl Snapshot {
    /// Resolve by exact identity even if inactive or missing a particular language.
    pub fn resolve(&self, identifier: &str) -> Result<&crate::namespace::Concept> {
        ensure!(
            crate::assignments::valid_id(identifier),
            "invalid concept identifier"
        );
        let index = self
            .concepts
            .binary_search_by(|concept| concept.identifier.as_str().cmp(identifier))
            .ok()
            .context("unknown concept identifier")?;
        Ok(&self.concepts[index])
    }

    pub fn find<'a>(
        &'a self,
        language: &'a str,
        query: &str,
        inactive: bool,
    ) -> Result<Vec<Hit<'a>>> {
        let needle = folded(query);
        ensure!(!needle.is_empty(), "provide a non-empty query");
        let mut hits = Vec::new();
        for concept in &self.concepts {
            if !inactive && !concept.record.active {
                continue;
            }
            if let Some(lines) = concept.descriptions.get(language)
                && let Some(matched) = lines.iter().find(|line| {
                    concept.identifier.contains(&needle) || folded(line).contains(&needle)
                })
            {
                hits.push(Hit {
                    identifier: &concept.identifier,
                    language,
                    preferred: &lines[0],
                    matched,
                    active: concept.record.active,
                });
            }
        }
        Ok(hits)
    }

    pub fn missing(&self, language: &str) -> Vec<&str> {
        self.concepts
            .iter()
            .filter(|c| c.record.active && !c.descriptions.contains_key(language))
            .map(|c| c.identifier.as_str())
            .collect()
    }
}

#[derive(Debug, Serialize)]
pub struct Draft {
    pub path: PathBuf,
    pub identifier: String,
    pub text: String,
}

fn drafts(root: &Path, recursive: bool) -> Result<Vec<Draft>> {
    let mut results = Vec::new();
    let mut pending = vec![root.to_owned()];
    while let Some(dir) = pending.pop() {
        for path in entries(&dir)? {
            if recursive && path.is_dir() {
                pending.push(path);
            } else if path.is_file() && path.extension().is_some_and(|ext| ext == "oct") {
                let text = fs::read_to_string(&path)
                    .with_context(|| format!("cannot read {} as UTF-8", path.display()))?;
                let identifier = path
                    .file_stem()
                    .and_then(|s| s.to_str())
                    .context("invalid path encoding")?
                    .to_owned();
                results.push(Draft {
                    path,
                    identifier,
                    text: text.trim().to_owned(),
                });
            }
        }
    }
    results.sort_by(|a, b| a.path.cmp(&b.path));
    Ok(results)
}

pub fn search(root: &Path, query: &str) -> Result<Vec<Draft>> {
    let needle = folded(query);
    ensure!(!needle.is_empty(), "provide a non-empty query");
    Ok(drafts(root, true)?
        .into_iter()
        .filter(|d| folded(&d.identifier).contains(&needle) || folded(&d.text).contains(&needle))
        .collect())
}

type Vector = BTreeMap<String, f64>;

fn frequencies(text: &str) -> Vector {
    let mut terms = Vector::new();
    for word in text
        .to_lowercase()
        .split(|ch: char| !ch.is_alphanumeric() && ch != '_')
    {
        if word.chars().count() >= 2 {
            *terms.entry(word.to_owned()).or_insert(0.0) += 1.0;
        }
    }
    terms
}

fn normalise(mut terms: Vector, weights: &Vector) -> Vector {
    let mut squares = 0.0;
    for (word, value) in &mut terms {
        *value *= weights[word];
        squares += *value * *value;
    }
    let norm = squares.sqrt();
    for value in terms.values_mut() {
        *value /= norm;
    }
    terms
}

#[derive(Debug, Serialize)]
pub struct Similarity {
    pub path: PathBuf,
    pub score: f64,
}

/// The legacy CLI fits smoothed IDF to the query and corpus together.
pub fn similar(root: &Path, query: &str, threshold: f64) -> Result<Vec<Similarity>> {
    ensure!(
        (0.0..=1.0).contains(&threshold),
        "threshold must be between 0 and 1"
    );
    let query = frequencies(query);
    ensure!(
        !query.is_empty(),
        "provide a word of at least two characters"
    );
    let files = drafts(root, false)?;
    let corpus: Vec<_> = files.iter().map(|d| frequencies(&d.text)).collect();
    let mut weights = Vector::new();
    for document in std::iter::once(&query).chain(corpus.iter()) {
        for word in document.keys() {
            *weights.entry(word.clone()).or_default() += 1.0;
        }
    }
    for value in weights.values_mut() {
        *value = ((files.len() as f64 + 2.0) / (*value + 1.0)).ln() + 1.0;
    }
    let query = normalise(query, &weights);
    let mut matches = Vec::new();
    for (file, terms) in files.into_iter().zip(corpus) {
        let score = normalise(terms, &weights)
            .iter()
            .filter_map(|(word, value)| query.get(word).map(|weight| value * weight))
            .sum::<f64>()
            .min(1.0);
        if score >= threshold {
            matches.push(Similarity {
                path: file.path,
                score,
            });
        }
    }
    matches.sort_by(|a, b| b.score.total_cmp(&a.score));
    Ok(matches)
}
