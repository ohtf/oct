// SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
// SPDX-License-Identifier: Apache-2.0
use std::fmt::Write;
use std::path::{Path, PathBuf};

use anyhow::{Context, Result, ensure};
use clap::{Args, CommandFactory, Parser, Subcommand, ValueEnum, ValueHint};
use serde::Serialize;
use serde_json::json;

use crate::{
    assignments, completions, lookup,
    namespace::{Snapshot, folded, valid_language},
    provenance,
};

#[derive(Clone, Copy, Default, ValueEnum)]
pub enum Format {
    #[default]
    Text,
    Json,
}

impl Format {
    pub(crate) fn render(
        self,
        result: &impl Serialize,
        text: impl FnOnce() -> String,
    ) -> Result<String> {
        match self {
            Self::Json => Ok(serde_json::to_string(result)?),
            Self::Text => Ok(text()),
        }
    }
}

pub(crate) fn path(value: &str) -> Result<PathBuf, String> {
    if value == "~" || value.starts_with("~/") {
        let mut home = std::env::home_dir().ok_or("cannot determine home directory")?;
        if let Some(rest) = value.strip_prefix("~/") {
            home.push(rest.trim_start_matches('/'));
        }
        Ok(home)
    } else if value.is_empty() {
        Err("provide a path".into())
    } else {
        Ok(PathBuf::from(value))
    }
}

fn locale(value: &str) -> Result<String, String> {
    valid_language(value)
        .then(|| value.to_owned())
        .ok_or_else(|| "expected a language tag such as en, en-GB or zh-Hant-TW".into())
}

#[derive(Parser)]
#[command(
    name = "oct",
    version,
    about = "Inspect and validate Open Clinical Terminology (research only)"
)]
pub struct Cli {
    /// Namespace directory containing the creation log, provenance and locales.
    #[arg(long, global = true, env = "OCT_TERMS", value_parser = path, value_hint = ValueHint::DirPath)]
    pub terms: Option<PathBuf>,
    /// Output format.
    #[arg(long, global = true, value_enum, default_value = "text")]
    pub format: Format,
    /// Preview local writes without making changes.
    #[arg(short = 'n', long, global = true)]
    dry_run: bool,
    #[command(subcommand)]
    command: Option<Command>,
}

#[derive(Args)]
struct Data {
    /// Check that this previous creation log is an unchanged prefix.
    #[arg(long, value_parser = path, value_hint = ValueHint::FilePath)]
    baseline_log: Option<PathBuf>,
}

#[derive(Args)]
struct Language {
    /// Exact language tag. No implicit translation fallback.
    #[arg(short = 'l', long = "lang", visible_alias = "language", default_value = "en-GB", value_parser = locale)]
    language: String,
}

#[derive(Args)]
struct Drafts {
    #[command(flatten)]
    language: Language,
    /// Use a custom directory instead of the locale directory.
    #[arg(short = 'd', long, value_parser = path, value_hint = ValueHint::DirPath)]
    directory: Option<PathBuf>,
}

impl Drafts {
    fn directory(&self, root: &Path) -> PathBuf {
        self.directory
            .clone()
            .unwrap_or_else(|| root.join(&self.language.language))
    }
}

#[derive(Subcommand)]
enum Command {
    /// Validate and emit a deterministic research snapshot on stdout.
    Build(Data),
    /// Compare with a previous namespace and list changes for human review.
    Changes {
        /// Separate directory containing a complete, validated copy of the earlier namespace.
        #[arg(value_parser = path, value_hint = ValueHint::DirPath)]
        previous: PathBuf,
    },
    /// Compose a local draft .codelist without validating clinical content or releases.
    Codelist {
        #[arg(value_parser = path, value_hint = ValueHint::FilePath)]
        file: PathBuf,
    },
    /// Generate or install shell completions.
    Completions(completions::Options),
    /// Find active concepts by identifier or description in a validated namespace.
    Find {
        #[command(flatten)]
        language: Language,
        /// Include historical inactive concepts.
        #[arg(long)]
        include_inactive: bool,
        query: String,
    },
    /// List active concept identifiers lacking a translation.
    Missing {
        #[arg(short = 'l', long = "lang", visible_alias = "language", value_parser = locale)]
        language: String,
    },
    /// Permanently reserve an identifier and create an empty draft.
    New {
        #[command(flatten)]
        drafts: Drafts,
        #[command(flatten)]
        data: Data,
    },
    /// Print a blank provenance record, optionally with the draft's description hashes.
    Provenance {
        /// Identifier in the creation log. Does not change any files.
        identifier: Option<String>,
        /// Use the adopted source fields instead of a contributor reference.
        #[arg(long)]
        adopted: bool,
        /// Print the JSON Schema for both kinds of record.
        #[arg(long, visible_alias = "print-schema", conflicts_with_all = ["identifier", "adopted"])]
        schema: bool,
    },
    /// Resolve one exact identifier, including inactive concepts and all languages.
    Resolve { identifier: String },
    /// Search draft files recursively without validating the namespace.
    Search {
        #[command(flatten)]
        drafts: Drafts,
        query: String,
    },
    /// Rank drafts by TF-IDF wording similarity.
    Similar {
        #[command(flatten)]
        drafts: Drafts,
        #[arg(short = 't', long, default_value_t = 0.2)]
        threshold: f64,
        query: String,
    },
    /// Check log consistency, UTF-8, duplicate wording, orphans and provenance.
    Validate(Data),
    /// Report the tool version.
    Version,
}

/// Use exactly the binary's parser without terminating the embedding process.
pub fn run_json(args: Vec<String>) -> Result<String> {
    let mut cli = Cli::try_parse_from(std::iter::once("oct".to_owned()).chain(args))?;
    cli.format = Format::Json;
    cli.run()
}

impl Cli {
    pub fn run(&self) -> Result<String> {
        let Some(command) = &self.command else {
            let help = Self::command().render_help().to_string();
            return self.format.render(&json!({"help": help}), || help);
        };
        let root = self.terms.as_deref().unwrap_or_else(|| Path::new("terms"));
        match command {
            Command::Validate(data) => {
                let snapshot = Snapshot::load(root, data.baseline_log.as_deref())?;
                let count = snapshot.concepts.len();
                let active = snapshot.concepts.iter().filter(|c| c.record.active).count();
                let noun = if count == 1 { "concept" } else { "concepts" };
                self.format.render(
                    &json!({"valid":true, "concepts":count, "active":active}),
                    || format!("Valid namespace: {count} {noun} ({active} active)"),
                )
            }
            Command::Build(data) => {
                let snapshot = Snapshot::load(root, data.baseline_log.as_deref())?;
                self.format.render(&snapshot, || {
                    let mut out =
                        String::from("identifier\tactive\tlanguage\tposition\tdescription");
                    for concept in &snapshot.concepts {
                        for (language, lines) in &concept.descriptions {
                            for (i, line) in lines.iter().enumerate() {
                                write!(
                                    out,
                                    "\n{}\t{}\t{language}\t{}\t{line}",
                                    concept.identifier,
                                    concept.record.active,
                                    i + 1
                                )
                                .unwrap();
                            }
                        }
                    }
                    out
                })
            }
            Command::Changes { previous } => {
                let report = crate::changes::compare(root, previous)?;
                match self.format {
                    Format::Text => Ok(serde_json::to_string_pretty(&report)?),
                    Format::Json => Ok(serde_json::to_string(&report)?),
                }
            }
            Command::Codelist { file } => {
                let list = crate::codelist::resolve(file)?;
                match self.format {
                    Format::Text => Ok(serde_json::to_string_pretty(&list)?),
                    Format::Json => Ok(serde_json::to_string(&list)?),
                }
            }
            Command::Find {
                language,
                include_inactive,
                query,
            } => {
                let snapshot = Snapshot::load(root, None)?;
                let hits = snapshot.find(&language.language, query, *include_inactive)?;
                self.format.render(&hits, || {
                    hits.iter()
                        .map(|h| {
                            let status = if h.active { "" } else { " [inactive]" };
                            let matched = if h.preferred == h.matched {
                                String::new()
                            } else {
                                format!(" (matched: {})", h.matched)
                            };
                            format!("{}{} # {}{}", h.identifier, status, h.preferred, matched)
                        })
                        .collect::<Vec<_>>()
                        .join("\n")
                })
            }
            Command::Missing { language } => {
                let snapshot = Snapshot::load(root, None)?;
                let missing = snapshot.missing(language);
                self.format.render(&missing, || missing.join("\n"))
            }
            Command::New { drafts, data } => {
                let target = drafts.directory(root);
                let baseline = data.baseline_log.as_deref();
                if self.dry_run {
                    assignments::preview(root, &target, baseline)?;
                    return self.format.render(
                        &json!({"dry_run":true, "directory":target, "creation_log":root.join("terms")}),
                        || format!("Would reserve one identifier in {} and create a draft in {}",
                            root.join("terms").display(), target.display())
                    );
                }
                ensure!(
                    self.terms.is_some() || root.join("terms").is_file(),
                    "no creation log here; select a namespace explicitly with --terms"
                );
                let path = assignments::mint_with_baseline(root, &target, baseline)?;
                let id = path
                    .file_stem()
                    .and_then(|s| s.to_str())
                    .context("invalid draft name")?;
                self.format
                    .render(&json!({"path":path, "identifier":id}), || {
                        format!(
                            "Created new concept file: {}\nConcept ID: {id}",
                            path.display()
                        )
                    })
            }
            Command::Provenance {
                identifier,
                adopted,
                schema,
            } => {
                let value = if *schema {
                    serde_json::to_value(schemars::schema_for!(provenance::Record))?
                } else {
                    provenance::template(root, identifier.as_deref(), *adopted)?
                };
                match self.format {
                    Format::Text => Ok(serde_json::to_string_pretty(&value)?),
                    Format::Json => Ok(serde_json::to_string(&value)?),
                }
            }
            Command::Resolve { identifier } => {
                let snapshot = Snapshot::load(root, None)?;
                let concept = snapshot.resolve(identifier)?;
                match self.format {
                    Format::Text => Ok(serde_json::to_string_pretty(concept)?),
                    Format::Json => Ok(serde_json::to_string(concept)?),
                }
            }
            Command::Search { drafts, query } => {
                let hits = lookup::search(&drafts.directory(root), query)?;
                self.format.render(&hits, || {
                    if hits.is_empty() {
                        return "No matches found.".into();
                    }
                    let needle = folded(query);
                    hits.iter()
                        .map(|hit| {
                            if folded(&hit.identifier).contains(&needle) {
                                format!("Found by filename: {}", hit.identifier)
                            } else {
                                format!("{}.oct # {}", hit.identifier, hit.text)
                            }
                        })
                        .collect::<Vec<_>>()
                        .join("\n")
                })
            }
            Command::Similar {
                drafts,
                threshold,
                query,
            } => {
                let hits = lookup::similar(&drafts.directory(root), query, *threshold)?;
                self.format.render(&hits, || {
                    if hits.is_empty() {
                        return "No similar concepts found above the threshold.".into();
                    }
                    hits.iter()
                        .map(|hit| {
                            format!(
                                "[{:.3}] {}",
                                hit.score,
                                hit.path.file_name().unwrap().to_string_lossy()
                            )
                        })
                        .collect::<Vec<_>>()
                        .join("\n")
                })
            }
            Command::Completions(options) => options.run(self.format, self.dry_run),
            Command::Version => {
                let version = env!("CARGO_PKG_VERSION");
                self.format
                    .render(&json!({"name":"oct","version":version}), || {
                        format!("oct {version}")
                    })
            }
        }
    }
}
