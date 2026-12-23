// SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
// SPDX-License-Identifier: Apache-2.0
//! A concept is assigned once, regardless of the number of translations.

use std::collections::BTreeMap;
use std::fs::{self, File, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};

use anyhow::{Context, Result, bail, ensure};
use time::{OffsetDateTime, format_description::well_known::Rfc3339};

const ALPHABET: &[u8; 32] = b"0123456789abcdefghjkmnpqrstvwxyz";
const LENGTH: usize = 6;
const ATTEMPTS: usize = 1000;

pub fn valid_id(id: &str) -> bool {
    id.len() == LENGTH && id.bytes().all(|ch| ALPHABET.contains(&ch))
}

fn random_id() -> Result<String> {
    let mut bytes = [0u8; LENGTH];
    getrandom::fill(&mut bytes)?;
    Ok(bytes
        .iter()
        .map(|b| ALPHABET[(b & 31) as usize] as char)
        .collect())
}

pub fn parse(log: &str) -> Result<BTreeMap<String, String>> {
    let mut assignments = BTreeMap::new();
    for (index, line) in log.lines().enumerate() {
        let number = index + 1;
        let Some((timestamp, id)) = line.split_once(' ') else {
            bail!("invalid creation log entry at line {number}");
        };
        ensure!(
            valid_id(id),
            "invalid identifier in creation log at line {number}"
        );
        let created = OffsetDateTime::parse(timestamp, &Rfc3339)
            .with_context(|| format!("invalid creation timestamp at line {number}"))?;
        ensure!(
            created.offset().is_utc()
                && (timestamp.ends_with('Z') || timestamp.ends_with("+00:00")),
            "expected UTC (Z or +00:00) at line {number}"
        );
        ensure!(
            assignments
                .insert(id.to_owned(), timestamp.to_owned())
                .is_none(),
            "repeated identifier {id} in creation log at line {number}"
        );
    }
    Ok(assignments)
}

pub fn preserves(log: &str, baseline: &str) -> Result<()> {
    parse(baseline)?;
    let mut current = log.lines();
    for (index, original) in baseline.lines().enumerate() {
        ensure!(
            current.next() == Some(original),
            "creation log must preserve previous assignments (line {})",
            index + 1
        );
    }
    Ok(())
}

pub(crate) fn require_plain(path: &Path) -> Result<()> {
    match fs::symlink_metadata(path) {
        Ok(meta) => ensure!(
            !meta.is_symlink(),
            "refusing symbolic link: {}",
            path.display()
        ),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => {}
        Err(e) => return Err(e.into()),
    }
    Ok(())
}

fn lock(root: &Path) -> Result<File> {
    let path = root.join(".mint.lock");
    require_plain(&path)?;
    let file = OpenOptions::new()
        .create(true)
        .truncate(false)
        .write(true)
        .open(path)?;
    let start = Instant::now();
    loop {
        match file.try_lock() {
            Ok(()) => return Ok(file),
            Err(std::fs::TryLockError::WouldBlock) if start.elapsed() < Duration::from_secs(10) => {
                std::thread::sleep(Duration::from_millis(25));
            }
            Err(e) => return Err(e).context("cannot acquire namespace lock"),
        }
    }
}

pub fn mint(root: &Path, target: &Path) -> Result<PathBuf> {
    allocate(root, target, random_id)
}

fn allocate(
    root: &Path,
    target: &Path,
    mut generate: impl FnMut() -> Result<String>,
) -> Result<PathBuf> {
    require_plain(root)?;
    require_plain(target)?;
    fs::create_dir_all(root)?;
    let _lock = lock(root)?;
    let log = root.join("terms");
    require_plain(&log)?;
    let previous = match fs::read_to_string(&log) {
        Ok(text) => text,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => String::new(),
        Err(e) => return Err(e).context("cannot read creation log as UTF-8"),
    };
    let assigned = parse(&previous)?;
    let mut locales = Vec::new();
    for entry in fs::read_dir(root)? {
        let entry = entry?;
        ensure!(
            !previous.is_empty()
                || matches!(entry.file_name().to_str(), Some(".mint.lock" | "terms")),
            "missing or empty creation log in non-empty namespace; recover its history before minting"
        );
        let kind = entry.file_type()?;
        ensure!(
            !kind.is_symlink(),
            "link in namespace: {}",
            entry.path().display()
        );
        if kind.is_dir() {
            locales.push(entry.path());
        }
    }
    // A custom external draft directory is supported. Inside the namespace
    // only a locale directory can contain descriptions. Check before creating it.
    let absolute_root = root.canonicalize()?;
    let mut ancestor = target;
    while !ancestor.as_os_str().is_empty() && !ancestor.try_exists()? {
        ancestor = ancestor.parent().context("invalid draft directory")?;
    }
    let existing = if ancestor.as_os_str().is_empty() {
        Path::new(".")
    } else {
        ancestor
    };
    let suffix = target.strip_prefix(ancestor)?;
    ensure!(
        !suffix
            .components()
            .any(|c| c == std::path::Component::ParentDir),
        "avoid parent traversal through a missing draft directory"
    );
    let resolved = existing.canonicalize()?.join(suffix);
    if let Ok(relative) = resolved.strip_prefix(&absolute_root) {
        ensure!(
            relative.components().count() == 1
                && relative
                    .to_str()
                    .is_some_and(crate::namespace::valid_language),
            "use one locale directory inside the namespace, or a separate draft directory"
        );
    }
    fs::create_dir_all(target)?;
    let mut writer = OpenOptions::new().create(true).append(true).open(log)?;
    let separator = if previous.is_empty() || previous.ends_with('\n') {
        ""
    } else {
        "\n"
    };
    for _ in 0..ATTEMPTS {
        let id = generate()?;
        let name = format!("{id}.oct");
        let evidence = root.join("provenance").join(format!("{id}.json"));
        require_plain(&evidence)?;
        if assigned.contains_key(&id) || evidence.try_exists()? {
            continue;
        }
        let mut taken = false;
        for locale in &locales {
            let path = locale.join(&name);
            require_plain(&path)?;
            if path.try_exists()? {
                taken = true;
                break;
            }
        }
        if taken {
            continue;
        }
        let path = target.join(name);
        let timestamp = OffsetDateTime::now_utc()
            .replace_nanosecond(0)?
            .format(&Rfc3339)?;
        match File::create_new(&path) {
            Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => continue,
            Err(e) => return Err(e.into()),
            Ok(_) => {}
        }
        // Leave the reservation visible on an I/O failure. Never silently retry a
        // partially recorded assignment, truncate the log or overwrite a draft.
        writer
            .write_all(format!("{separator}{timestamp} {id}\n").as_bytes())
            .and_then(|()| writer.sync_all())
            .with_context(|| {
                format!("check reservation {id} and creation log before continuing")
            })?;
        return Ok(path);
    }
    bail!("could not generate a unique identifier after {ATTEMPTS} attempts")
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::{Arc, Barrier};

    #[test]
    fn no_reuse_across_custom_targets_locales_provenance_and_history() -> Result<()> {
        let temp = tempfile::tempdir()?;
        let root = temp.path().join("terms");
        let custom = temp.path().join("outside");
        for path in [root.join("ja-JP"), root.join("provenance"), custom.clone()] {
            fs::create_dir_all(path)?;
        }
        fs::write(root.join("terms"), "2025-01-01T00:00:00+00:00 aaaaaa")?;
        fs::write(root.join("ja-JP/bbbbbb.oct"), "test")?;
        fs::write(custom.join("cccccc.oct"), "keep")?;
        fs::write(root.join("provenance/dddddd.json"), "{}")?;
        let mut ids = ["aaaaaa", "bbbbbb", "cccccc", "dddddd", "eeeeee"].into_iter();
        let created = allocate(&root, &custom, || Ok(ids.next().unwrap().to_owned()))?;
        assert_eq!(created, custom.join("eeeeee.oct"));
        assert_eq!(fs::read_to_string(custom.join("cccccc.oct"))?, "keep");
        assert_eq!(parse(&fs::read_to_string(root.join("terms"))?)?.len(), 2);
        Ok(())
    }

    #[test]
    fn simultaneous_locales_retry_a_forced_collision() -> Result<()> {
        let dir = tempfile::tempdir()?;
        let start = Arc::new(Barrier::new(2));
        let workers = ["en-GB", "ja-JP"].map(|language| {
            let start = start.clone();
            let root = dir.path().to_owned();
            std::thread::spawn(move || {
                let mut ids = ["aaaaaa", "bbbbbb"].into_iter();
                start.wait();
                allocate(&root, &root.join(language), || {
                    Ok(ids.next().unwrap().to_owned())
                })
            })
        });
        for worker in workers {
            assert!(worker.join().unwrap()?.is_file());
        }
        let log = fs::read_to_string(dir.path().join("terms"))?;
        assert_eq!(
            parse(&log)?.keys().collect::<Vec<_>>(),
            ["aaaaaa", "bbbbbb"]
        );
        Ok(())
    }

    #[test]
    fn exhaustion_does_not_assign() -> Result<()> {
        let root = tempfile::tempdir()?;
        let old = "2026-01-01T00:00:00Z aaaaaa\n";
        fs::write(root.path().join("terms"), old)?;
        let target = root.path().join("en");
        let mut count = 0;
        let result = allocate(root.path(), &target, || {
            count += 1;
            Ok("aaaaaa".into())
        });
        assert!(result.is_err());
        assert_eq!(count, 1000);
        assert_eq!(fs::read_to_string(root.path().join("terms"))?, old);
        assert_eq!(fs::read_dir(target)?.count(), 0);
        Ok(())
    }

    #[test]
    fn never_recreate_missing_history_or_put_drafts_in_metadata() -> Result<()> {
        let root = tempfile::tempdir()?;
        fs::create_dir(root.path().join("en-GB"))?;
        assert!(mint(root.path(), &root.path().join("ja-JP")).is_err());
        assert!(!root.path().join("terms").exists());
        fs::write(root.path().join("terms"), "")?;
        assert!(mint(root.path(), &root.path().join("ja-JP")).is_err());
        assert!(!root.path().join("ja-JP").exists());
        assert_eq!(fs::read_to_string(root.path().join("terms"))?, "");
        fs::write(root.path().join("terms"), "2026-01-01T00:00:00Z aaaaaa\n")?;
        for name in ["", "provenance", "en-GB/subdir", "EN", "terms"] {
            assert!(
                mint(root.path(), &root.path().join(name)).is_err(),
                "{name}"
            );
        }
        assert!(!root.path().join("provenance").exists());
        assert!(!root.path().join("en-GB/subdir").exists());
        Ok(())
    }
}
