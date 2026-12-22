// SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
// SPDX-License-Identifier: Apache-2.0
use clap::Parser;
use oct::cli::Cli;

fn main() -> anyhow::Result<()> {
    #[cfg(unix)]
    // SAFETY: restore the normal Unix pipe behaviour at program start, before
    // spawning threads. Embedded library callers keep their own signal policy.
    unsafe {
        libc::signal(libc::SIGPIPE, libc::SIG_DFL);
    }
    let mut args = std::env::args_os().collect::<Vec<_>>();
    if args.len() == 2 && (args[1] == "-v" || args[1] == "-version") {
        args[1] = "--version".into();
    }
    let output = Cli::parse_from(args).run()?;
    if !output.is_empty() {
        println!("{output}");
    }
    Ok(())
}
