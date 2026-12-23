<div align="center">

<img src="web/public/icon.svg" width="72" alt="">

# Tenderlytics

**Forecasts how much competition a Polish public tender will attract.**

[![tests](https://github.com/Andrii418/tenderlytics/actions/workflows/tests.yml/badge.svg)](https://github.com/Andrii418/tenderlytics/actions/workflows/tests.yml)
[![update](https://github.com/Andrii418/tenderlytics/actions/workflows/update.yml/badge.svg)](https://github.com/Andrii418/tenderlytics/actions/workflows/update.yml)
![Python 3.13](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)

### [Open the app](https://tenderlytics.onrender.com)

<sub>After a quiet period the server needs about a minute to wake up.</sub>

</div>

![Open tenders with the chance of low competition](docs/list.png)

Preparing an offer for a public tender takes days of work, and a company finds out how many rivals
it had only after the deadline. Tenderlytics learns from finished tenders published in the Polish
Public Procurement Bulletin (BZP) and estimates, for every open one, the chance that at most two
companies will bid.

## Features

- **Every open tender with a forecast.** Around 3,000 tenders at a time, each with one clear number.
- **Filters and search.** Industry, province, type and minimum chance. Search understands Polish
  word endings and works without Polish letters.
- **Map of Poland.** Shows where each industry has the least competition. Clicking a province filters
  the list.
- **The reasoning behind the number.** How many offers similar tenders received, how the same buyer's
  earlier tenders ended and what the winning prices were.
- **Buyer profiles.** How many offers a buyer usually gets, how often it cancels tenders and what it
  buys, compared with the average for Poland.
- **Live check.** Every forecast is stored before the deadline, never changed, and compared with the
  real result once it is published.
- **RSS feed for any filter.** New matching tenders arrive in a feed reader, without an account.
- **A forecast for each part.** Large tenders are split into parts, and each one is assessed separately.
- **Published accuracy.** The page shows how often the model is right and where it is weak.
- **Desktop and mobile.** The interface is in Polish and adapts to small screens.

![Details of a tender with its forecast](docs/details.png)

![Profile of a buyer compared with the average for Poland](docs/buyer.png)

## How good is the forecast

The model was tested on 14,016 tenders published in September and October 2026. It was trained only
on results known before that period. The baseline is the average of the tender's industry.

| | Industry average | Tenderlytics |
|---|---|---|
| Tenders marked as at least 80% likely to have low competition | 9% | **21%** |
| How many of them really had at most two offers | 86% | **87%** |
| Correct level: 0–2, 3–5 or more offers | 53% | **59%** |
| ROC AUC for low competition | 0.68 | **0.78** |

At the same precision the model finds more than twice as many low-competition tenders. It is weak at
recognising tenders that attract a very large number of offers.

The percentages can be read literally. This is how often a tender really had at most two offers:

| Chance given by the model | Tenders | Happened |
|---|---|---|
| 80–100% | 2,908 | 87% |
| 60–80% | 2,491 | 69% |
| 40–60% | 2,824 | 50% |
| 20–40% | 3,345 | 35% |
| 0–20% | 2,448 | 19% |

The app repeats this check on new tenders. Early live results look better than they should, because
tenders with few offers are settled fastest, and the page says so.

## How it works

```mermaid
flowchart LR
    bzp["BZP open API"] --> collect["collect.py + parsing.py<br/>download and clean"]
    collect --> db[("PostgreSQL")]
    db --> features["features.py<br/>history before each tender"]
    features --> model["model.py<br/>text model + gradient boosting"]
    model --> predict["predict.py<br/>forecasts for open tenders"]
    predict --> db
    db --> retrain["retrain.py<br/>monthly check of a new model"]
    retrain --> db
    db --> api["api.py<br/>FastAPI"]
    api --> web["React + TypeScript"]
```

The model combines two parts. A logistic regression reads the title and description of the tender.
Gradient boosting joins its opinion with the conditions of the tender and with the history of the
same category, region and buyer.

Forecasts are calculated in advance and stored in the database, so the web server does not need the
machine learning libraries and uses about 60 MB of memory. Each forecast is written once and stays in
the database, which makes the later comparison with the result possible.

Once a month `retrain.py` checks whether the current model is at least 90 days old. If it is, a new
one is trained and both are tested on the same 30 days of tenders that neither has seen. The new model
replaces the current one only if its error is lower.

## Making the results trustworthy

| Problem | Solution |
|---|---|
| A result published later could leak into the history of an earlier tender | Every feature uses only results published before the tender |
| A random split would let the model learn from the future | The test period comes after the whole training period |
| A tender with 200 parts would count 200 times | Every tender has the same weight, split between its parts |
| The text model would be too confident about tenders it has already seen | Its opinions for training come from folds separated by buyer |
| A category with two finished tenders says little | Small samples are pulled towards the overall average |
| Tenders with few offers are settled fastest, so recent results are not typical | Models are compared on tenders that are at least 60 days old |
| A tender cancelled because nobody applied has no list of offers | It is stored as zero offers |
| The bulletin limits the speed of downloading | One slow connection, a pause after refusal, and a restart from the last finished day |

## Run it locally

No API keys or accounts are needed.

```bash
docker compose up --build
```

The page opens at http://localhost:8010. The first start downloads the last 60 days of notices,
which takes about five minutes. Until then the list is empty.

To work without Docker you need Python 3.13, Node.js 22 and PostgreSQL 17 or newer. Set
`TENDERLYTICS_DATABASE_URL` to an empty database and run:

```bash
pip install -r requirements-dev.txt
python -m tenderlytics.refresh
npm --prefix web ci
npm --prefix web run build
uvicorn tenderlytics.api:app --port 8010
```

To train the model on your own copy of the data:

```bash
python -m tenderlytics.collect --start 2025-12-01
python -m tenderlytics.train --test-from 2026-09-01 --test-to 2026-10-16
```

`python -m tenderlytics.retrain` runs the monthly check by hand.

## API

| Endpoint | Returns |
|---|---|
| `GET /api/tenders` | Open tenders with filters, search, sorting and paging |
| `GET /api/tenders/{id}` | One tender with its parts, similar tenders and prices |
| `GET /api/buyers/{id}` | Profile of a buyer with its open and finished tenders |
| `GET /api/map` | Share of low-competition tenders in each province, also for one industry |
| `GET /api/track` | Stored forecasts compared with real results |
| `GET /api/feed` | RSS feed with the newest tenders, accepts the same filters as the list |
| `GET /api/filters` | Industries and provinces with the number of open tenders |
| `GET /api/report` | Size of the data and accuracy of the model |
| `GET /api/health` | Application status |
| `GET /docs` | [Interactive documentation](https://tenderlytics.onrender.com/docs) |

## Tests

```bash
pytest
ruff check .
ruff format --check .
```

The API tests need an empty PostgreSQL database in `TENDERLYTICS_TEST_DATABASE_URL`. Its tables are
deleted at the start of the tests.

Every push runs the tests, checks the code style, builds the Docker images and confirms that the app
responds. A second workflow downloads new notices and adds forecasts twice a day, and a third one runs
the monthly check of the model. Both use the database from the `TENDERLYTICS_DATABASE_URL` secret and
do nothing when the secret is missing.

## Tech stack

| Area | Tools |
|---|---|
| Data | Python, httpx, PostgreSQL, pandas |
| Model | scikit-learn |
| Backend | FastAPI, psycopg |
| Frontend | React, TypeScript, Vite |
| Quality | pytest, Ruff, GitHub Actions |
| Deployment | Docker, Render, Neon |

## Data and limits

The data comes from the [Public Procurement Bulletin](https://ezamowienia.gov.pl) run by the Polish
Public Procurement Office. The project is independent of the office. Tenderlytics covers national
notices, without the largest tenders published only at EU level. Later changes of deadlines are not
tracked, so always check the original notice before preparing an offer. The province borders on the map
come from [Natural Earth](https://www.naturalearthdata.com).
