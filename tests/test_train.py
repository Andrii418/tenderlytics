from datetime import date

import numpy as np
import pandas as pd
import pytest

from tenderlytics.features import build_features
from tenderlytics.train import IndustryAverage, evaluate, scores, tender_weights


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
