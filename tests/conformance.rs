// SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
// SPDX-License-Identifier: Apache-2.0
use std::fs;
use std::path::Path;
use std::process::Command;

use anyhow::Result;
use oct::assignments;
use oct::namespace::{Snapshot, valid_language};
use serde_json::{Value, json};

fn suite() -> Value {
    serde_json::from_str(include_str!("conformance/cases.json")).unwrap()
}

#[test]
fn portable_codelist_membership() -> Result<()> {
    let directory = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/conformance/codelists");
    let expected: Value =
        serde_json::from_str(include_str!("conformance/codelists/expected.json"))?;
    for (id, rows) in expected.as_object().unwrap() {
        let output = Command::new(env!("CARGO_BIN_EXE_oct"))
            .args(["codelist", "--format=json"])
            .arg(directory.join(format!("{id}.codelist")))
            .output()?;
        assert!(
            output.status.success(),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        let value: Value = serde_json::from_slice(&output.stdout)?;
        assert_eq!(value["status"], "research-only");
        assert_eq!(value["verification"], "structural-only");
        assert_eq!(value["root"], id.as_str());
        let members: Vec<_> = value["members"]
            .as_array()
            .unwrap()
            .iter()
            .map(|m| json!([m["reference"], m["display"], m["source"], m["line"]]))
            .collect();
        assert_eq!(json!(members), *rows);
        assert_eq!(
            value["sources"]["base"]["pending"][0]["reference"],
            "sct:444444"
        );
    }
    let temp = tempfile::tempdir()?;
    let file = temp.path().join("classic.codelist");
    fs::copy(directory.join("classic.codelist"), &file)?;
    let rejected = Command::new(env!("CARGO_BIN_EXE_oct"))
        .args(["codelist", "--format=json"])
        .arg(&file)
        .output()?;
    assert!(!rejected.status.success());
    assert!(rejected.stdout.is_empty());
    assert!(String::from_utf8_lossy(&rejected.stderr).contains("missing codelist"));
    Ok(())
}

fn setup(root: &Path, files: &Value) -> Result<()> {
    for (name, contents) in files.as_object().unwrap() {
        let path = root.join(name);
        assert!(
            Path::new(name)
                .components()
                .all(|component| matches!(component, std::path::Component::Normal(_))),
            "fixture filename must stay in the temporary directory: {name}"
        );
        fs::create_dir_all(path.parent().unwrap())?;
        match contents {
            Value::Null => fs::remove_file(path)?,
            Value::String(s) => fs::write(path, s)?,
            Value::Array(_) => {
                fs::write(path, serde_json::from_value::<Vec<u8>>(contents.clone())?)?
            }
            _ => fs::write(path, serde_json::to_vec(contents)?)?,
        }
    }
    Ok(())
}

#[test]
fn portable_cases() -> Result<()> {
    let suite = suite();
    assert_eq!(suite["schema"], 1);
    for case in suite["cases"].as_array().unwrap() {
        let dir = tempfile::tempdir()?;
        setup(dir.path(), &suite["files"])?;
        if let Some(replace) = case.get("replace") {
            setup(dir.path(), replace)?;
        }
        let output = Command::new(env!("CARGO_BIN_EXE_oct"))
            .arg("--terms")
            .arg(dir.path())
            .arg("--format=json")
            .args(serde_json::from_value::<Vec<String>>(case["args"].clone())?)
            .output()?;
        let name = &case["name"];
        let error = String::from_utf8(output.stderr)?;
        if let Some(expected) = case["error"].as_str() {
            assert!(!output.status.success(), "{name} should have failed");
            assert!(output.stdout.is_empty(), "{name} emitted partial output");
            assert!(
                error.contains(expected),
                "{name}: expected {expected} in {error}"
            );
        } else {
            assert!(output.status.success(), "{name}: {error}");
            assert!(error.is_empty(), "{name}: {error}");
            assert_eq!(
                serde_json::from_slice::<Value>(&output.stdout)?,
                case["expected"],
                "{name}"
            );
        }
    }
    Ok(())
}

#[test]
fn portable_revision_cases() -> Result<()> {
    let cases: Vec<Value> = serde_json::from_str(include_str!("conformance/revisions.json"))?;
    let dir = tempfile::tempdir()?;
    let prior = dir.path().join("previous");
    let files = &suite()["files"];
    setup(&prior, files)?;
    for case in cases {
        let current = tempfile::tempdir()?;
        setup(current.path(), files)?;
        setup(current.path(), &case["replace"])?;
        let output = Command::new(env!("CARGO_BIN_EXE_oct"))
            .arg("--terms")
            .arg(current.path())
            .args(["changes", "--format=json"])
            .arg(&prior)
            .output()?;
        let name = &case["name"];
        let error = String::from_utf8(output.stderr)?;
        if let Some(expected) = case["error"].as_str() {
            assert!(!output.status.success(), "{name}");
            assert!(output.stdout.is_empty(), "{name}");
            assert!(error.contains(expected), "{name}: {error}");
        } else {
            assert!(output.status.success(), "{name}: {error}");
            let report: Value = serde_json::from_slice(&output.stdout)?;
            assert_eq!(report["verification"], "structural-only");
            assert_eq!(report["changes"], case["expected"], "{name}");
            for (label, path) in [("previous", prior.as_path()), ("current", current.path())] {
                let snapshot = Command::new(env!("CARGO_BIN_EXE_oct"))
                    .arg("--terms")
                    .arg(path)
                    .args(["build", "--format=json"])
                    .output()?;
                assert!(snapshot.status.success());
                assert_eq!(
                    report[label]["build_sha256"],
                    oct::provenance::hash(&snapshot.stdout)
                );
            }
        }
    }
    Ok(())
}

#[test]
fn snapshot_preserves_inactive_concepts_and_credits_in_identifier_order() -> Result<()> {
    let dir = tempfile::tempdir()?;
    setup(dir.path(), &suite()["files"])?;
    let load = || -> Result<_> { Ok(serde_json::to_value(Snapshot::load(dir.path(), None)?)?) };
    let snapshot = load()?;
    assert_eq!(load()?, snapshot);
    assert_eq!(snapshot["status"], "research-only");
    let concepts = &snapshot["concepts"];
    assert_eq!(concepts[0]["identifier"], "aaaaaa");
    assert_eq!(
        concepts[0]["descriptions"]["en-GB"],
        json!(["Alpha", "Beta"])
    );
    assert_eq!(concepts[0]["credits"][2]["origin"]["contributor"], "Other");
    assert_eq!(concepts[1]["active"], false);
    assert_eq!(concepts[1]["origin"]["source_id"], "002");
    Ok(())
}

#[test]
fn required_adoption_evidence_and_invalid_licences() -> Result<()> {
    let original = suite()["files"].clone();
    let path = "provenance/bbbbbb.json";
    for key in original[path]["origin"].as_object().unwrap().keys() {
        let mut files = original.clone();
        files[path]["origin"].as_object_mut().unwrap().remove(key);
        let dir = tempfile::tempdir()?;
        setup(dir.path(), &files)?;
        assert!(
            Snapshot::load(dir.path(), None).is_err(),
            "accepted without {key}"
        );
    }
    for (key, value) in [
        ("licence", "CC-BY-ND-4.0"),
        ("licence", "NOASSERTION"),
        ("licence", "CC-BY-NC-4.0"),
        ("retrieved", "2025-02-29"),
        ("retrieved", "+2025-02-20"),
        ("retrieved", "-2025-02-20"),
        ("retrieved", "0000-01-01"),
        ("sha256", "000"),
        ("field", ""),
        ("field", "\u{600}"),
        ("attribution", "\u{2066}"),
        ("source", " Source"),
        ("source_id", "12\u{ad}3"),
        ("human_authorship_evidence", ""),
        ("transformation", " "),
        ("url", "file:///private"),
        ("licence_url", "https://"),
    ] {
        let mut files = original.clone();
        files[path]["origin"][key] = json!(value);
        let dir = tempfile::tempdir()?;
        setup(dir.path(), &files)?;
        assert!(
            Snapshot::load(dir.path(), None).is_err(),
            "accepted {key}: {value}"
        );
    }
    Ok(())
}

#[test]
fn evidence_matches_private_review_syntax() -> Result<()> {
    let inputs: Value = serde_json::from_str(include_str!("conformance/evidence.json"))?;
    let mut files = suite()["files"].clone();
    let record = "provenance/aaaaaa.json";
    let dir = tempfile::tempdir()?;
    for group in ["valid", "invalid"] {
        for url in inputs[group].as_array().unwrap() {
            files[record]["credits"][2]["origin"]["evidence"] = url.clone();
            setup(dir.path(), &files)?;
            assert_eq!(
                Snapshot::load(dir.path(), None).is_ok(),
                group == "valid",
                "{url}"
            );
        }
    }
    Ok(())
}

#[test]
fn duplicates_are_flagged_even_when_spelling_and_case_differ() -> Result<()> {
    let mut files = suite()["files"].clone();
    files["en-GB/bbbbbb.oct"] = json!("ALPHA");
    files["provenance/bbbbbb.json"]["credits"][0]["sha256"] =
        json!("73ab66a033c267e00b7429bb256f6deb2734ebc4cd4ff5b564a8c9f9b2c8a719");
    let dir = tempfile::tempdir()?;
    setup(dir.path(), &files)?;
    Snapshot::load(dir.path(), None)?; // Inactive history is still addressable.
    files["provenance/bbbbbb.json"]["active"] = json!(true);
    setup(dir.path(), &files)?;
    let error = Snapshot::load(dir.path(), None).unwrap_err();
    assert!(error.to_string().contains("duplicate active description"));
    Ok(())
}

#[test]
fn preserve_history_even_when_the_rest_of_a_namespace_would_validate() -> Result<()> {
    let prior = "2026-01-01T00:00:00Z aaaaaa";
    let next = format!("{prior}\n2026-01-02T00:00:00Z bbbbbb\n");
    assignments::preserves(&next, prior)?;
    assignments::preserves(&next.replace('\n', "\r\n"), prior)?;
    assert!(assignments::preserves(&next, "").is_err());
    assert!(assignments::preserves(&next, &next.replace('\n', "\r\n")).is_err());
    assert!(assignments::preserves(next.trim_end(), &next).is_err());
    assert!(assignments::preserves(&format!("{prior}0"), prior).is_err());
    assert!(assignments::preserves(&format!("{prior}\rx"), prior).is_err());
    assert!(assignments::preserves("", prior).is_err());
    assert!(assignments::preserves(prior, &next).is_err());
    assert!(assignments::preserves(&next.replace("aaaaaa", "cccccc"), prior).is_err());
    Ok(())
}

#[test]
fn language_is_a_single_canonical_component() {
    for tag in ["ja", "en-GB", "es-419", "zh-Hant", "zh-Hant-TW", "eng"] {
        assert!(valid_language(tag), "{tag}");
    }
    for tag in [
        "",
        "en-gb",
        "EN",
        "en-US-extra",
        "zh-",
        "en/GB",
        "../test",
        "en-GB/..",
        "en-äö",
    ] {
        assert!(!valid_language(tag), "{tag}");
    }
}

#[test]
fn provenance_template_keeps_every_line_and_requires_human_input() -> Result<()> {
    let files = suite()["files"].clone();
    let dir = tempfile::tempdir()?;
    setup(dir.path(), &files)?;
    let template = oct::provenance::template(dir.path(), Some("aaaaaa"), true)?;
    let recorded = &files["provenance/aaaaaa.json"]["credits"];
    for (i, credit) in template["credits"].as_array().unwrap().iter().enumerate() {
        for key in ["language", "position", "sha256"] {
            assert_eq!(credit[key], recorded[i][key]);
        }
        assert!(credit.get("origin").is_none());
    }
    assert_eq!(template["credits"].as_array().unwrap().len(), 3);
    assert!(template["active"].is_null());
    assert_eq!(template["origin"]["human_authorship_evidence"], "");
    assert_eq!(template["origin"]["licence"], "");
    assert!(serde_json::from_value::<oct::provenance::Record>(template).is_err());
    assert!(oct::provenance::template(dir.path(), Some("cccccc"), false).is_err());
    Snapshot::load(dir.path(), None)?;
    Ok(())
}
