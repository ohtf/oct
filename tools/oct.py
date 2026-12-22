#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2022-2026 Dr Marcus Baw and Baw Medical Ltd
# SPDX-License-Identifier: Apache-2.0
"""
OCT - Open Clinical Terminology Tool

A command-line tool for managing the Open Clinical Terminology.
"""

import click
import secrets
from filelock import FileLock, Timeout
from datetime import datetime, timezone
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Crockford Base32 alphabet in lowercase (excludes i, l, o, u to avoid confusion)
CROCKFORD_BASE32 = "0123456789abcdefghjkmnpqrstvwxyz"


def generate_crockford_base32_id(length=6):
    """
    Generate a random identifier using Crockford Base32 encoding.

    Args:
        length (int): Length of the identifier to generate

    Returns:
        str: Random identifier using Crockford Base32 characters
    """
    return "".join(secrets.choice(CROCKFORD_BASE32) for _ in range(length))


def get_terms_directory():
    """Get the path to the terms directory."""
    # Assume we're in tools/ and terms/ is a sibling directory
    tools_dir = Path(__file__).parent
    terms_dir = tools_dir.parent / "terms"
    return terms_dir


def read_assignments(log):
    """Reject ambiguous history rather than risk reissuing an identifier."""
    assigned = set()
    separator = ""
    for line_number, line in enumerate(log, 1):
        fields = line.split()
        if len(fields) != 2 or len(fields[1]) != 6 or any(
            c not in CROCKFORD_BASE32 for c in fields[1]
        ):
            raise click.ClickException(f"Invalid creation log entry at line {line_number}")
        assigned.add(fields[1])
        separator = "" if line.endswith("\n") else "\n"
    return assigned, separator


def mint_concept(target_dir):
    """Serialise namespace checks and creation, including custom destinations."""
    root = get_terms_directory()
    root.mkdir(parents=True, exist_ok=True)
    target_dir.mkdir(parents=True, exist_ok=True)
    with FileLock(root / ".mint.lock", timeout=10):
        with (root / "terms").open("a+", encoding="utf-8") as log:
            log.seek(0)
            assigned, separator = read_assignments(log)
            locales = [path for path in root.iterdir() if path.is_dir()]
            for _ in range(1000):
                identifier = generate_crockford_base32_id()
                name = f"{identifier}.oct"
                if identifier in assigned or any((path / name).exists() for path in locales):
                    continue
                filepath = target_dir / name
                try:
                    filepath.touch(exist_ok=False)
                except FileExistsError:
                    continue
                timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
                log.write(f"{separator}{timestamp} {identifier}\n")
                return filepath
    raise click.ClickException("Could not generate a unique identifier after 1000 attempts")


@click.group()
@click.version_option(version="0.1.1")
def cli():
    """OCT - Open Clinical Terminology Tool"""
    pass


@cli.command()
@click.option(
    "--directory",
    "-d",
    default=None,
    help="Directory to create the file in (defaults to terms/)",
)
@click.option(
    "--language",
    "-l",
    default="en-GB",
    help="Language code for the concept (defaults to en-GB)",
)
def new(directory, language):
    """Create a new concept file with a unique Crockford Base32 identifier."""

    target_dir = Path(directory) if directory else get_terms_directory() / language
    try:
        filepath = mint_concept(target_dir)
    except Timeout as exc:
        raise click.ClickException("Another process is creating a concept") from exc
    except (OSError, UnicodeError) as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(f"Created new concept file: {filepath}")
    click.echo(f"Concept ID: {filepath.stem}")


# ----------------------------------------------------------------
# COMMAND: SEARCH
# ----------------------------------------------------------------
@cli.command()
@click.argument("query", required=True)
@click.option(
    "--directory", "-d", default=None, help="Directory to search (defaults to terms/)"
)
@click.option(
    "--language",
    "-l",
    default="en-GB",
    help="Language code for the concept (defaults to en-GB)",
)
def search(query, directory, language):
    """Search for a concept file by ID or content."""
    if directory:
        search_dir = Path(directory)
    else:
        search_dir = get_terms_directory() / language
    if not search_dir.exists():
        click.echo(f"Directory not found: {search_dir}")
        return
    found = False
    for filepath in search_dir.rglob('*.oct'):
        concept_id = filepath.stem
        if query.lower() in concept_id.lower():
            click.echo(f"Found by filename: {concept_id}")
            found = True
        elif filepath.is_file():
            try:
                content = filepath.read_text(encoding="utf-8")
                if query.lower() in content.lower():
                    click.echo(f"{filepath.name} # {content}")
                    found = True
            except Exception as e:
                click.echo(f"Could not read {filepath}: {e}")
    if not found:
        click.echo("No matches found.")


# ----------------------------------------------------------------
# COMMAND: SIMILAR
# ----------------------------------------------------------------
@cli.command()
@click.argument("query", required=True)
@click.option(
    "--directory", "-d", default=None, help="Directory to search (defaults to terms/)"
)
@click.option(
    "--language",
    "-l",
    default="en-GB",
    help="Language code for the concept (defaults to en-GB)",
)
@click.option(
    "--threshold",
    "-t",
    default=0.2,
    type=float,
    help="Cosine similarity threshold for matching (default: 0.2)",
)
def similar(query, directory, language, threshold):
    """Find concept files similar in meaning to the query using cosine similarity."""
    # Determine search directory
    if directory:
        search_dir = Path(directory)
    else:
        search_dir = get_terms_directory() / language

    if not search_dir.exists():
        click.echo(f"Directory not found: {search_dir}")
        return

    # Read all concept files
    filepaths, texts = [], []
    for filepath in search_dir.glob("*"):
        if filepath.is_file():
            try:
                text = filepath.read_text(encoding="utf-8").strip()
                filepaths.append(filepath)
                texts.append(text)
            except Exception as e:
                click.echo(f"Could not read {filepath}: {e}")

    if not texts:
        click.echo("No readable files found.")
        return

    # Vectorize query and all texts
    vectorizer = TfidfVectorizer().fit([query] + texts)
    vectors = vectorizer.transform([query] + texts)

    # Compute cosine similarity scores
    similarities = cosine_similarity(vectors[0:1], vectors[1:]).flatten()

    # Display results sorted by similarity score
    found = False
    for filepath, score in sorted(
        zip(filepaths, similarities), key=lambda x: x[1], reverse=True
    ):
        if score >= threshold:
            click.echo(f"[{score:.3f}] {filepath.name}")
            found = True

    if not found:
        click.echo("No similar concepts found above the threshold.")


if __name__ == "__main__":
    cli()
# End-of-file (EOF)
