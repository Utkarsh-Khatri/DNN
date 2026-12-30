"""Command line for collecting and preparing the article data.

Run with `uv run python -m crashnews.dataset <command>`.
"""

import re
import sys

import pandas as pd
import typer

from crashnews import config
from crashnews.collect.keywords import filter_candidates, match_keywords
from crashnews.collect.normalise import normalise_all
from crashnews.collect.outlets import OUTLETS, get_outlet
from crashnews.collect.wordpress import collect

app = typer.Typer(no_args_is_help=True, help="Collect and prepare news articles.")

# Reports of a death, used to look for crashes that the keyword filter missed.
DEATH_PATTERN = re.compile(r"मृत्यु|\b(?:died|killed)\b", re.IGNORECASE)


@app.callback()
def _use_utf8() -> None:
    """Print Nepali text correctly on consoles that do not default to UTF-8."""
    sys.stdout.reconfigure(encoding="utf-8")


@app.command("collect")
def collect_command(
    outlet: str = typer.Option(..., help="Outlet name, or 'all'."),
    start: str = typer.Option(..., help="First month, YYYY-MM."),
    end: str = typer.Option(..., help="Last month, YYYY-MM."),
    force: bool = typer.Option(False, help="Download completed months again."),
) -> None:
    """Download posts month by month."""
    names = list(OUTLETS) if outlet == "all" else [get_outlet(outlet).name]
    for name in names:
        collect(name, start, end, force)


@app.command("normalise")
def normalise_command() -> None:
    """Build the article table from the raw files."""
    normalise_all()


@app.command("filter")
def filter_command() -> None:
    """Keep the likely crash reports."""
    filter_candidates()


@app.command("summary")
def summary_command() -> None:
    """Show article, language and candidate counts by outlet and month."""
    articles = pd.read_parquet(config.ARTICLES_FILE)
    candidates = pd.read_parquet(config.CANDIDATES_FILE, columns=["article_id"])
    articles["month"] = articles["published_at"].dt.strftime("%Y-%m")
    articles["candidate"] = articles["article_id"].isin(candidates["article_id"])

    keys = [articles["outlet"], articles["month"]]
    table = articles.groupby(keys).agg(
        articles=("article_id", "size"), candidates=("candidate", "sum")
    )
    languages = pd.crosstab(keys, articles["language"])
    table = table.join(languages)
    table["keep_rate"] = (table["candidates"] / table["articles"]).map("{:.1%}".format)
    typer.echo(table.to_string())


def _print_sample(heading: str, frame: pd.DataFrame, n: int, seed: int) -> None:
    """Print the titles and matched terms of a random selection of articles."""
    chosen = frame.sample(n=min(n, len(frame)), random_state=seed)
    typer.echo(f"\n{heading} ({len(chosen)} of {len(frame)})")
    for number, row in enumerate(chosen.itertuples(), start=1):
        typer.echo(f"{number:3}. {row.title}  [{', '.join(row.matched_keywords)}]")


@app.command("sample")
def sample_command(
    n: int = typer.Option(20, help="Titles per group."),
    seed: int = typer.Option(config.RANDOM_SEED, help="Random seed."),
) -> None:
    """Print random candidate and rejected titles for checking the filter by hand."""
    articles = pd.read_parquet(config.ARTICLES_FILE)
    candidates = pd.read_parquet(config.CANDIDATES_FILE, columns=["article_id"])
    text = articles["title"] + "\n" + articles["body"]
    articles["matched_keywords"] = text.map(match_keywords)
    is_kept = articles["article_id"].isin(candidates["article_id"])
    mentions_death = text.str.contains(DEATH_PATTERN)

    for outlet, group in articles.groupby("outlet"):
        _print_sample(f"{outlet}: candidates", group[is_kept[group.index]], n, seed)
        rejected = group[~is_kept[group.index] & mentions_death[group.index]]
        _print_sample(f"{outlet}: not candidates but mention a death", rejected, n, seed)


if __name__ == "__main__":
    app()
