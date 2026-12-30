# Nepal Road-Crash News Project

A crash-by-crash map of Nepal's road accidents, built from news.

Coursework for CMP6232 Deep Neural Networks and Ethics (Birmingham City University).
Author: Utkarsh Khatri. Module leader: Rabin Ghimire.

## Overview

Nepal Police publish road-crash totals by nation, province and district. They do not publish a
list of individual crashes with locations. Those details exist only in news reports, which are
written in Nepali and English, scattered across many outlets, and often repeat the same crash.

This project builds a six-stage pipeline that turns those reports into a located,
de-duplicated crash dataset. It also compares three families of deep learning model for
extracting crash details when labelled data is scarce.

| Stage | Task | Method |
|---|---|---|
| 1 | Collect articles | Outlet APIs and pages, keyword filter |
| 2 | Sort article type | Fine-tuned XLM-R or MuRIL classifier |
| 3 | Extract crash details | Fine-tuned encoder vs GLiNER vs Qwen3-4B with QLoRA |
| 4 | Locate each crash | Fuzzy matching to 77 districts and 753 local governments |
| 5 | Merge duplicate reports | Blocking rules plus multilingual sentence embeddings |
| 6 | Validate and map | Comparison with Nepal Police daily figures |

### Research questions

1. Which model family extracts crash details most accurately from Nepali and English news?
2. How many labelled articles does each model need to reach good accuracy?
3. How much of the police-recorded death toll does news reporting capture?
4. How often do crash reports state a contributing cause?

## Setup

The project uses [uv](https://docs.astral.sh/uv/) and Python 3.12.

```bash
uv sync                 # create .venv and install dependencies
cp .env.example .env    # then add your contact address to the user-agent
```

Run code inside the environment with `uv run`, or select `.venv` as the interpreter in your
editor. GPU training can also be run on Google Colab.

Common tasks (also available through `make` where it is installed):

```bash
uv run ruff check --fix && uv run ruff format   # format and lint
uv run pytest                                   # run the tests
```

## Data collection

Stage 1 downloads every post from each outlet month by month, turns the posts into one table and
keeps the likely crash reports.

```bash
uv run python -m crashnews.dataset collect --outlet all --start 2021-01 --end 2026-12
uv run python -m crashnews.dataset normalise    # build data/interim/articles.parquet
uv run python -m crashnews.dataset filter       # build data/interim/crash_candidates.parquet
uv run python -m crashnews.dataset summary      # counts by outlet and month
uv run python -m crashnews.dataset sample --n 20 --seed 42   # titles to check by hand
```

The outlets are `onlinekhabar_ne` and `onlinekhabar_en`. Months already recorded as complete in
`data/raw/collection_log.csv` are skipped, so an interrupted run can simply be started again.
Use `--force` to download a month again. `make data` runs the first three commands.

## Data and ethics

- Scraped article text is stored privately for research only and is never committed.
  Only extracted fields and source URLs are published.
- Names of victims and drivers are not stored or published.
- Scrapers respect each site's robots.txt, wait between requests and identify themselves.
- Causes are recorded as *reported*, never as proven.

## Project Organisation

```
├── Makefile           <- Convenience commands such as `make requirements` and `make lint`
├── README.md          <- This file
├── pyproject.toml     <- Project metadata, dependencies and tool settings
├── .env.example       <- Template for local settings (copy to .env)
│
├── data
│   ├── external       <- Police figures and the place-name gazetteer
│   ├── interim        <- Filtered and de-duplicated articles
│   ├── processed      <- Final crash dataset
│   └── raw            <- Articles exactly as downloaded (private)
│
├── models             <- Trained models and adapters
│
├── notebooks          <- Jupyter notebooks. Naming: stage number, version, initials and a
│                         short description, e.g. `1.0-uk-onlinekhabar-volume-check.ipynb`
│
├── references         <- Labelling guideline, data dictionary and other reference material
│
├── reports
│   ├── figures        <- Plots used in the report
│   └── latex          <- Final report source
│
├── tests              <- Offline tests for the source code
│
└── crashnews          <- Source code for this project
    ├── __init__.py    <- Makes crashnews a Python package
    ├── config.py      <- Paths and constants shared by every stage
    ├── dataset.py     <- Command line for collecting and preparing articles
    │
    └── collect        <- Stage 1: news collection
        ├── __init__.py    <- Makes collect a Python package
        ├── http.py        <- Rate-limited requests and robots.txt checks
        ├── keywords.py    <- Keyword filter for likely crash reports
        ├── normalise.py   <- Turns raw posts into one article table
        ├── outlets.py     <- The news outlets that are collected
        └── wordpress.py   <- Month-by-month download from WordPress sites
```
