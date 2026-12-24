<div align="center">

<img src="web/public/icon.svg" width="72" alt="">

# Tenderlytics

**Forecasts how much competition a public tender in Poland will attract.**

[![tests](https://github.com/Andrii418/tenderlytics/actions/workflows/tests.yml/badge.svg)](https://github.com/Andrii418/tenderlytics/actions/workflows/tests.yml)
[![update](https://github.com/Andrii418/tenderlytics/actions/workflows/update.yml/badge.svg)](https://github.com/Andrii418/tenderlytics/actions/workflows/update.yml)
![Python 3.13](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)

### [Open the app](https://tenderlytics.onrender.com/?lang=en)

<sub>After a quiet period the server needs about a minute to wake up.</sub>

</div>

![Open tenders matched to a company, with the chance of low competition](docs/list.png)

Preparing an offer for a public tender takes days of work, and a company finds out how many rivals
it had only after the deadline. Tenderlytics learns from finished tenders and estimates, for every
open one, the chance that at most two companies will bid. It covers national tenders from the Public
Procurement Bulletin (BZP) and larger ones published in the EU register (TED).

## Features

- **Every open tender with a forecast.** Around 6,000 tenders at a time, each with one clear number.
- **Tenders for a given company.** A short description of what the company does is enough to find
  tenders that fit it, starting with those that have few competitors. The description never leaves
  the browser.
- **The reasons behind the number.** What raises or lowers the chance in this tender and by how much:
  the subject, the buyer, the region, the size, the time to prepare an offer and the terms.
- **Terms in brief.** Deposit, contract time, scoring criteria and what the buyer requires.
- **Estimated price.** A likely range for the winning offer, shown only when it is narrow enough to be
  useful, which is about 29% of national tenders. In the test 78% of winning offers were inside it.
- **Changes of deadlines.** A moved deadline is shown with both dates.
- **Saved tenders and a calendar.** Tenders are saved without an account. Their deadlines can be
  downloaded, or subscribed to in a calendar app, which then follows later changes.
- **Map of Poland.** Shows where each industry has the least competition. Clicking a province filters
  the list.
- **Buyer profiles.** How many offers a buyer usually gets, how often it cancels tenders and what it
  buys, compared with the average for Poland.
- **Live check.** Every forecast is stored before the deadline, never changed, and compared with the
  real result once it is published.
- **RSS feed for any filter.** New matching tenders arrive in a feed reader.
- **Filters and search.** Search understands Polish word endings and works without Polish letters.
- **Polish and English.** The interface works on desktop, tablet and mobile.

![Details of a tender with the reasons behind its forecast](docs/details.png)

![Profile of a buyer compared with the average for Poland](docs/buyer.png)

## How good is the forecast

The model was tested on 16,091 tenders published in September and October 2026. It was trained only
on results known before that period. The baseline is the average of the tender's industry.

|  | Industry average | Tenderlytics |
|---|---|---|
| Tenders marked as at least 80% likely to have low competition | 14% | **24%** |
| How many of them really had at most two offers | 87% | **89%** |
| Correct level: 0–2, 3–5 or more offers | 56% | **61%** |
| ROC AUC for low competition | 0.70 | **0.79** |

The model marks 1.7 times as many tenders as the average does and is right slightly more often. It is
weak at recognising tenders that attract a very large number of offers.

National and EU tenders separately:

|  | National | EU |
|---|---|---|
| Tested tenders | 14,020 | 2,071 |
| Tenders from that period that already had a result | 89% | 50% |
| Tenders that had at most two offers | 52% | 76% |
| Tenders marked as at least 80% likely to have low competition | 20% | 51% |
| How many of them really had at most two offers | 87% | 94% |
| ROC AUC for low competition | 0.78 | 0.83 |

EU tenders take longer to settle, so many of them had no result yet. Those with few offers are settled
fastest, which means that the EU numbers may look slightly too good.

The percentages can be read literally. This is how often a tender really had at most two offers:

| Chance given by the model | Tenders | Happened |
|---|---|---|
| 80–100% | 3,868 | 89% |
| 60–80% | 2,948 | 70% |
| 40–60% | 3,200 | 51% |
| 20–40% | 3,553 | 35% |
| 0–20% | 2,522 | 19% |

The app repeats this check on new tenders. Early live results look better than they should, because
tenders with few offers are settled fastest, and the page says so.

The estimated price is a range, not a single number. Among the tenders that show it, the upper end is
usually about 2.8 times the lower one. The page hides ranges wider than 4 times.

## How tenders are matched to a company

Titles are short and the same work has many names, so comparing words alone misses good tenders.
`words.py` reads the titles of old tenders and learns which categories each word belongs to. Thanks to
this, a company that writes "sprzątamy biura" (we clean offices) also finds "utrzymanie czystości"
(keeping premises clean). In a test on 2,000 tenders that were not used for learning, 52% of the first
ten results belonged to the same category. With words alone it was 34%.

The page downloads this vocabulary and a short list of open tenders, and calculates the match in the
browser. The server is only asked for the tenders that were found, so it never receives the description.

## How it works

```mermaid
flowchart LR
    bzp["BZP open API"] --> collect["collect.py<br/>download and clean"]
    ted["TED open API"] --> collect
    collect --> db[("PostgreSQL")]
    db --> features["features.py<br/>history before each tender"]
    features --> model["model.py<br/>text model + gradient boosting"]
    model --> predict["predict.py<br/>forecasts and reasons"]
    predict --> db
    db --> retrain["retrain.py<br/>monthly check of a new model"]
    retrain --> db
    db --> api["api.py<br/>FastAPI"]
    api --> web["React + TypeScript"]
```

The model combines two parts. A logistic regression reads the title and description of the tender.
Gradient boosting joins its opinion with the conditions of the tender and with the history of the
same category, region and buyer.

To explain a forecast, the model repeats it with one group of facts replaced by those of 25 typical
tenders. The difference shows how much this group raised or lowered the chance.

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
| A deadline moved later says something about the interest in the tender | The model uses the original deadline, the only one known at the time of the forecast |
| A random split would let the model learn from the future | The test period comes after the whole training period |
| A tender with 200 parts would count 200 times | Every tender has the same weight, split between its parts |
| The text model would be too confident about tenders it has already seen | Its opinions for training come from folds separated by buyer |
| A category with two finished tenders says little | Small samples are pulled towards the overall average |
| Tenders with few offers are settled fastest, so recent results are not typical | Models are compared on tenders that are at least 60 days old |
| A tender cancelled because nobody applied has no list of offers | It is stored as zero offers |
| The same buyer has different numbers in the national and EU registers | Buyers are joined by their tax number |
| An EU notice is published again after every change | The first version gives the date and the deadline, later ones are stored as changes |
| The bulletin limits the speed of downloading | One slow connection, a pause after refusal, and a restart from the last finished day |

## Run it locally

No API keys or accounts are needed.

```bash
docker compose up --build
```

The page opens at http://localhost:8010. The first start downloads the last 60 days of notices,
which takes about 15 minutes. Until then the list is empty.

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
| `GET /api/tenders/{id}` | One tender with its forecast, reasons, terms, parts and similar tenders |
| `GET /api/chosen?id=…` | Several tenders at once, up to 100 |
| `GET /api/matches` | Short list of all open tenders for matching in the browser |
| `GET /api/words` | Vocabulary with the categories learned from old tenders |
| `GET /api/calendar.ics?id=…` | Calendar with the deadlines of the given tenders |
| `GET /api/feed` | RSS feed with the newest tenders, accepts the same filters as the list |
| `GET /api/buyers/{id}` | Profile of a buyer with its open and finished tenders |
| `GET /api/map` | Share of low-competition tenders in each province, also for one industry |
| `GET /api/track` | Stored forecasts compared with real results |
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
Public Procurement Office and from [TED](https://ted.europa.eu), the register of the Publications
Office of the European Union. The project is independent of both offices.

- Notices are read twice a day, so always check the original before preparing an offer.
- Terms are an automatic summary of the notice. Attachments are not read.
- Prices come only from national notices, because EU notices state them in a different way.
- Notices are in Polish. The English version translates the interface, not the notices.
- Data older than two years is removed, which keeps the database small.

The province borders on the map come from [Natural Earth](https://www.naturalearthdata.com).
