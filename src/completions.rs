// SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
// SPDX-License-Identifier: Apache-2.0
use std::{fs, io::Write, path::PathBuf};

use anyhow::{Context, Result, bail, ensure};
use clap::{Args, CommandFactory, ValueHint};
use clap_complete::Shell;
use serde_json::json;

use crate::cli::{Cli, Format, path};

#[derive(Args)]
pub(crate) struct Options {
    /// Shell name, or `install` to write to the current user's completion directory.
    #[arg(value_parser = ["bash", "zsh", "fish", "powershell", "elvish", "install"])]
    action: Option<String>,
    /// Choose the shell when installing.
    #[arg(long)]
    shell: Option<Shell>,
    /// Write a completion file here instead of stdout.
    #[arg(long, value_parser = path, value_hint = ValueHint::DirPath)]
    dir: Option<PathBuf>,
}

impl Options {
    pub(crate) fn run(&self, format: Format, dry_run: bool) -> Result<String> {
        let Some(action) = self.action.as_deref() else {
            let mut cli = Cli::command();
            let help = cli
                .find_subcommand_mut("completions")
                .unwrap()
                .render_help()
                .to_string();
            return format.render(&json!({"help":help}), || help);
        };
        let install = action == "install";
        let shell = if install {
            self.shell
                .or_else(Shell::from_env)
                .context("specify --shell for installation")?
        } else {
            ensure!(
                self.shell.is_none(),
                "use --shell with completions install only"
            );
            action.parse().map_err(anyhow::Error::msg)?
        };
        let mut bytes = Vec::new();
        clap_complete::generate(shell, &mut Cli::command(), "oct", &mut bytes);
        let script = String::from_utf8(bytes)?;
        if !install && self.dir.is_none() {
            return format.render(&json!({"script":script}), || script);
        }
        let (dir, file, hint) = match shell {
            Shell::Bash => (
                ".local/share/bash-completion/completions",
                "oct",
                "Enable bash-completion.",
            ),
            Shell::Zsh => (
                ".zfunc",
                "_oct",
                "Add this directory to fpath before compinit (for the default, fpath=(~/.zfunc $fpath)).",
            ),
            Shell::Fish => (".config/fish/completions", "oct.fish", "Restart fish."),
            Shell::PowerShell => (
                "Documents/PowerShell/Completions",
                "oct.ps1",
                "Dot-source the file from your profile.",
            ),
            Shell::Elvish => (
                ".config/elvish/lib",
                "oct.elv",
                "Load the file from rc.elv.",
            ),
            _ => bail!("unsupported shell"),
        };
        let directory = match &self.dir {
            Some(dir) => dir.clone(),
            None => std::env::home_dir()
                .context("cannot determine home directory")?
                .join(dir),
        };
        let output = directory.join(file);
        if !dry_run {
            fs::create_dir_all(&directory)?;
            fs::File::create_new(&output)
                .with_context(|| format!("cannot create {}", output.display()))?
                .write_all(script.as_bytes())?;
        }
        format.render(
            &json!({"path":output,"dry_run":dry_run,"hint":hint}),
            || {
                let verb = if dry_run { "Would create" } else { "Created" };
                format!("{verb} {}. {hint}", output.display())
            },
        )
    }
}
