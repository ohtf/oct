// SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
// SPDX-License-Identifier: Apache-2.0
use std::fs;
use std::process::Command;

use anyhow::Result;
use clap::{CommandFactory, ValueHint};
use oct::cli::Cli;
use serde_json::Value;

fn oct() -> Command {
    let mut cmd = Command::new(env!("CARGO_BIN_EXE_oct"));
    cmd.env_remove("OCT_TERMS");
    cmd
}

#[test]
fn command_tree_contracts() {
    fn check(mut cmd: clap::Command) {
        cmd.build();
        for arg in cmd.get_arguments() {
            if arg.get_value_parser().type_id() == clap::builder::ValueParser::path_buf().type_id()
            {
                assert!(
                    matches!(
                        arg.get_value_hint(),
                        ValueHint::DirPath | ValueHint::FilePath
                    ),
                    "missing path hint on {} {}",
                    cmd.get_name(),
                    arg.get_id()
                );
            }
        }
        for sub in cmd.get_subcommands().filter(|c| c.get_name() != "help") {
            assert!(sub.get_about().is_some(), "describe {}", sub.get_name());
            assert!(
                sub.get_arguments().any(|a| a.get_id() == "format"),
                "{} lacks --format",
                sub.get_name()
            );
            check(sub.clone());
        }
    }
    Cli::command().debug_assert();
    check(Cli::command());
}

#[test]
fn help_and_version_need_no_namespace() -> Result<()> {
    let root = tempfile::tempdir()?;
    for flag in ["-v", "-V", "--version", "-version", "version"] {
        let response = oct().current_dir(root.path()).arg(flag).output()?;
        assert!(response.status.success());
        assert_eq!(
            String::from_utf8(response.stdout)?.trim(),
            concat!("oct ", env!("CARGO_PKG_VERSION"))
        );
    }
    let help = oct().current_dir(root.path()).output()?;
    assert!(help.status.success());
    assert!(String::from_utf8(help.stdout)?.contains("validate"));
    assert_eq!(fs::read_dir(root.path())?.count(), 0);
    Ok(())
}

#[test]
fn dry_run_and_invalid_locale_cannot_write() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let response = oct()
        .current_dir(dir.path())
        .args(["new", "--dry-run", "--format=json"])
        .output()?;
    assert!(response.status.success());
    let output: Value = serde_json::from_slice(&response.stdout)?;
    assert_eq!(output["dry_run"], true);
    assert!(output.get("identifier").is_none());
    assert!(
        !oct()
            .current_dir(dir.path())
            .args(["new", "--lang", "../other"])
            .output()?
            .status
            .success()
    );
    assert_eq!(fs::read_dir(dir.path())?.count(), 0);
    Ok(())
}

#[test]
fn check_baseline_again_when_reserving_after_a_preview() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let baseline = dir.path().join("prior");
    let root = dir.path().join("namespace");
    let log = root.join("terms");
    let original = "2025-01-01T00:00:00Z aaaaaa\n2025-01-02T00:00:00Z bbbbbb\n";
    fs::write(&baseline, original)?;
    let mut reserve = oct();
    reserve
        .args(["--format=json", "--terms"])
        .arg(&root)
        .args(["new", "--baseline-log"])
        .arg(&baseline);
    assert!(!reserve.output()?.status.success());
    assert!(!root.exists());
    fs::create_dir(&root)?;
    fs::write(&log, original)?;
    let preview = oct()
        .arg("--terms")
        .arg(&root)
        .args(["new", "--dry-run", "--baseline-log"])
        .arg(&baseline)
        .output()?;
    assert!(preview.status.success());
    assert_eq!(fs::read_dir(&root)?.count(), 1);
    let truncated = original.lines().next().unwrap();
    fs::write(&log, truncated)?;
    let rejected = reserve.output()?;
    assert!(!rejected.status.success());
    assert!(rejected.stdout.is_empty());
    assert!(String::from_utf8(rejected.stderr)?.contains("previous assignments"));
    assert!(!root.join("en-GB").exists());
    assert_eq!(fs::read_to_string(&log)?, truncated);
    fs::write(&log, original)?;
    let accepted = reserve.output()?;
    assert!(accepted.status.success());
    let current = fs::read_to_string(log)?;
    assert!(current.starts_with(original));
    assert_eq!(current.lines().count(), 3);
    assert_eq!(fs::read_to_string(baseline)?, original);
    Ok(())
}

#[test]
fn stop_old_writers_during_a_profile_migration() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let root = dir.path().join("namespace");
    let log = root.join("terms");
    let marker = root.join("profile.json");
    let target = dir.path().join("external");
    let prior = "2025-01-01T00:00:00Z 000001\n";
    fs::create_dir(&root)?;
    fs::write(&log, prior)?;
    let attempt = |dry_run| {
        let mut command = oct();
        command
            .arg("--terms")
            .arg(&root)
            .args(["new", "--directory"])
            .arg(&target);
        if dry_run {
            command.arg("--dry-run");
        }
        command.output()
    };
    assert!(attempt(true)?.status.success());
    fs::write(&marker, "{\"schema\":2}\n")?;
    for history in [
        prior.to_owned(),
        format!("{prior}2026-01-01T00:00:00Z 0000010\n"),
    ] {
        fs::write(&log, &history)?;
        for dry_run in [true, false] {
            let output = attempt(dry_run)?;
            assert!(!output.status.success());
            assert!(output.stdout.is_empty());
            assert_eq!(fs::read_to_string(&log)?, history);
            assert!(!target.exists());
        }
        if history == prior {
            fs::remove_file(&marker)?;
            assert!(attempt(true)?.status.success());
        }
    }
    Ok(())
}

#[test]
fn generated_completions_and_installation() -> Result<()> {
    for shell in ["bash", "zsh", "fish", "powershell", "elvish"] {
        let result = oct().args(["completions", shell]).output()?;
        assert!(result.status.success());
        assert!(
            String::from_utf8(result.stdout)?.contains("validate"),
            "{shell}"
        );
    }
    let dir = tempfile::tempdir()?;
    let mut install = oct();
    install
        .args(["completions", "install", "--shell", "zsh", "--dir"])
        .arg(dir.path());
    let output = install.output()?;
    assert!(output.status.success());
    assert!(dir.path().join("_oct").exists());
    assert!(!install.output()?.status.success());
    Ok(())
}

#[test]
fn tilde_and_explicit_paths_override_environment() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let root = dir.path().join("namespace");
    let response = oct()
        .current_dir(dir.path())
        .env("HOME", dir.path())
        .env("OCT_TERMS", "unused")
        .args([
            "--terms=~/namespace",
            "new",
            "--format=json",
            "--lang",
            "ja-JP",
        ])
        .output()?;
    assert!(
        response.status.success(),
        "{}",
        String::from_utf8_lossy(&response.stderr)
    );
    let value: Value = serde_json::from_slice(&response.stdout)?;
    let id = value["identifier"].as_str().unwrap();
    assert!(root.join(format!("ja-JP/{id}.oct")).exists());
    assert!(fs::read_to_string(root.join("terms"))?.contains(id));
    assert!(!dir.path().join("unused").exists());
    Ok(())
}

#[test]
fn provenance_schema_contains_both_origins() -> Result<()> {
    let output = oct().args(["provenance", "--schema"]).output()?;
    assert!(output.status.success());
    let schema: Value = serde_json::from_slice(&output.stdout)?;
    assert_eq!(schema["additionalProperties"], false);
    let variants = schema["$defs"]["Origin"]["oneOf"].as_array().unwrap();
    for (kind, field) in [
        ("adopted", "human_authorship_evidence"),
        ("crowdsourced", "evidence"),
    ] {
        let variant = variants
            .iter()
            .find(|v| v["properties"]["kind"]["const"] == kind)
            .unwrap();
        assert!(
            variant["required"]
                .as_array()
                .unwrap()
                .iter()
                .any(|s| s == field)
        );
    }
    Ok(())
}

#[test]
fn similarity_matches_legacy_sklearn_scores() -> Result<()> {
    let root = tempfile::tempdir()?;
    for (i, text) in ["Alpha", "Alpha Beta", "Alpha Alpha Beta", "Gamma", ""]
        .iter()
        .enumerate()
    {
        fs::write(root.path().join(format!("{i}.oct")), text)?;
    }
    fs::write(root.path().join("outside.txt"), "Alpha Beta")?;
    let output = oct()
        .args(["similar", "Alpha Beta", "--format=json", "--directory"])
        .arg(root.path())
        .output()?;
    assert!(output.status.success());
    let hits: Vec<Value> = serde_json::from_slice(&output.stdout)?;
    assert_eq!(hits.len(), 3);
    // scikit-learn 1.10.0: TfidfVectorizer followed by cosine_similarity.
    for (hit, (name, score)) in hits.iter().zip([
        ("1.oct", 1.0),
        ("2.oct", 0.9447023327893049),
        ("0.oct", 0.6506955769621281),
    ]) {
        assert!(hit["path"].as_str().unwrap().ends_with(name));
        assert!((hit["score"].as_f64().unwrap() - score).abs() < 1e-12);
    }
    Ok(())
}
