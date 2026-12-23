import json
from datetime import UTC, date, datetime

import numpy as np
import pandas as pd
import psycopg
import pytest

from tenderlytics import retrain, store
from tenderlytics.features import build_features
from tenderlytics.model import CompetitionModel
from tenderlytics.train import IndustryAverage, evaluate, fit, scores, tender_weights


@pytest.fixture(scope="module")
def market():
    random = np.random.default_rng(1)
    size = 3000
    published = pd.Timestamp("2026-01-01", tz="UTC") + pd.to_timedelta(
        np.sort(random.uniform(0, 300, size)), unit="D"
    )
    buyer = random.integers(0, 20, size)
    offers = np.array([1, 4, 9])[buyer % 3]
    return pd.DataFrame(
        {
            "tender_id": [f"t{number}" for number in range(size)],
            "part": 1,
            "title": random.choice(["remont szkoły", "dostawa leków", "budowa drogi"], size),
            "description": random.choice(["wymiana okien", "zakup sprzętu", "prace"], size),
            "kind": "Works",
            "procedure": "1.1.1",
            "cpv": random.choice(["45000000", "33000000"], size),
            "buyer_id": buyer,
            "buyer_sector": "Zdrowie",
            "province": "PL12",
            "published": published,
            "deadline": published + pd.Timedelta(days=15),
            "parts": 1,
            "eu_funded": False,
            "deposit": None,
            "security": True,
            "conditions": True,
            "value": None,
            "duration": 30,
            "price_weight": 60.0,
            "offers": offers.astype(float),
            "result_published": published + pd.Timedelta(days=30),
        }
    )


def test_model_finds_what_the_average_cannot_see(market):
    history = market.assign(published=market["result_published"])
    features = build_features(market, history)
    report = evaluate(market, features, date(2026, 8, 1), date(2026, 10, 1))
    assert report["industry_average"]["accuracy"] < 0.5
    assert report["model"]["accuracy"] > 0.95


def test_training_never_sees_results_published_after_the_cutoff(market):
    features = build_features(market, market.assign(published=market["result_published"]))
    before = evaluate(market, features, date(2026, 8, 1), date(2026, 10, 1))
    late = market["result_published"] >= pd.Timestamp("2026-08-01", tz="UTC")
    known = market[~late]
    assert before["trained_on"]["tenders"] == len(known)


def test_every_tender_counts_once():
    parts = pd.DataFrame({"tender_id": ["a", "a", "b"], "part": [1, 2, 1]})
    assert tender_weights(parts).tolist() == [0.5, 0.5, 1]


def test_average_of_an_unknown_industry_is_the_overall_one(market):
    average = IndustryAverage().fit(market, np.ones(len(market)))
    unknown = average.probabilities(market.head(1).assign(cpv="99000000"))
    assert unknown.sum() == pytest.approx(1)


def test_perfect_forecast_gets_perfect_scores():
    truth = np.array([0, 0, 1, 2, 0])
    result = scores(truth, np.eye(3)[truth], np.ones(5))
    assert (result["accuracy"], result["small_auc"], result["level_error"]) == (1, 1, 0)
    assert result["small_in_top_fifth"] == 1
    assert [(row["start"], row["actual"]) for row in result["ranges"]] == [(0, 0), (0.8, 1)]


def test_new_model_replaces_the_current_one_only_when_it_is_better(market, monkeypatch):
    monkeypatch.setattr(retrain, "ENOUGH_TENDERS", 100)
    today = date(2026, 11, 20)
    changed = market.assign(offers=np.array([9.0, 1.0, 4.0])[market["buyer_id"] % 3])
    features = build_features(market, market.assign(published=market["result_published"]))
    outdated, good = fit(market, features), fit(changed, features)
    assert retrain.newer_is_better(outdated, changed, features, today)
    assert not retrain.newer_is_better(good, changed, features, today)


def test_too_few_results_keep_the_current_model(market):
    features = build_features(market, market.assign(published=market["result_published"]))
    assert not retrain.newer_is_better(None, market, features, date(2026, 11, 20))


def test_monthly_check_puts_the_better_model_in_use(database_url, market, monkeypatch, tmp_path):
    (tmp_path / "report.json").write_text(json.dumps({"created": "2026-01-01T00:00:00+00:00"}))
    monkeypatch.setattr(store, "MODELS_DIR", tmp_path)
    monkeypatch.setattr(retrain, "connect", lambda: psycopg.connect(database_url))
    monkeypatch.setattr(retrain, "current_model", lambda db: None)
    monkeypatch.setattr(retrain, "read_frame", lambda db, query: market)
    monkeypatch.setattr(retrain, "evaluate", lambda *_: {"created": datetime.now(UTC).isoformat()})
    monkeypatch.setattr(retrain, "fit", lambda *_: CompetitionModel())
    answers = iter([False, True])
    monkeypatch.setattr(retrain, "newer_is_better", lambda *_: next(answers))
    with psycopg.connect(database_url, autocommit=True) as db:
        retrain.main()
        assert store.newer_model(db) is None
        retrain.main()
        assert store.newer_model(db) is not None
        retrain.main()
        db.execute("DELETE FROM models")
