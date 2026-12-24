import argparse
import json
import logging
import pickle
from datetime import UTC, date, datetime

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, mean_absolute_error, roc_auc_score

from .config import MODELS_DIR
from .database import connect
from .features import (
    LEVELS,
    TENDERS_SQL,
    build_features,
    level,
    limit_parts,
    read_frame,
    read_history,
)
from .model import CompetitionModel
from .price import PriceModel, check_prices, with_price
from .words import learn_words

CONFIDENT = 0.8
RANGES = 5
ENOUGH_PRICES = {"shown": 0.1, "inside": 0.75}

log = logging.getLogger("train")


def tender_weights(tenders: pd.DataFrame) -> np.ndarray:
    return (1 / tenders.groupby("tender_id")["part"].transform("size")).to_numpy()


class IndustryAverage:
    def fit(self, tenders: pd.DataFrame, weights: np.ndarray) -> "IndustryAverage":
        levels = pd.get_dummies(level(tenders["offers"])).reindex(columns=range(3), fill_value=0)
        weighted = levels.mul(weights, axis=0).assign(
            offers=tenders["offers"].to_numpy() * weights, weight=weights
        )
        self.overall = self.share(weighted.sum().to_frame().T).iloc[0]
        self.table = self.share(weighted.groupby(tenders["cpv"].str[:2].to_numpy()).sum())
        return self

    @staticmethod
    def share(sums: pd.DataFrame) -> pd.DataFrame:
        return sums.drop(columns="weight").div(sums["weight"], axis=0)

    def rows(self, tenders: pd.DataFrame) -> pd.DataFrame:
        return self.table.reindex(tenders["cpv"].str[:2]).fillna(self.overall)

    def probabilities(self, tenders: pd.DataFrame) -> np.ndarray:
        return self.rows(tenders)[[0, 1, 2]].to_numpy()


def calibration(small: np.ndarray, chances: np.ndarray, weights: np.ndarray) -> list[dict]:
    groups = np.minimum((chances * RANGES).astype(int), RANGES - 1)
    return [
        {
            "start": number / RANGES,
            "tenders": round(float(weights[groups == number].sum())),
            "expected": float(
                np.average(chances[groups == number], weights=weights[groups == number])
            ),
            "actual": float(np.average(small[groups == number], weights=weights[groups == number])),
        }
        for number in np.unique(groups)
    ]


def scores(truth: np.ndarray, probabilities: np.ndarray, weights: np.ndarray) -> dict:
    guess = probabilities.argmax(axis=1)
    small = truth == 0
    surest = np.argsort(-probabilities[:, 0], kind="stable")
    top = surest[np.cumsum(weights[surest]) <= 0.2 * weights.sum()]
    confident = probabilities[:, 0] >= CONFIDENT
    return {
        "accuracy": accuracy_score(truth, guess, sample_weight=weights),
        "macro_f1": f1_score(truth, guess, average="macro", sample_weight=weights),
        "level_error": mean_absolute_error(truth, guess, sample_weight=weights),
        "small_auc": roc_auc_score(small, probabilities[:, 0], sample_weight=weights),
        "small_in_top_fifth": float(np.average(small[top], weights=weights[top])),
        "confident_share": float(np.average(confident, weights=weights)),
        "confident_and_right": float(np.average(small[confident], weights=weights[confident]))
        if confident.any()
        else None,
        "ranges": calibration(small, probabilities[:, 0], weights),
    }


def fit(tenders: pd.DataFrame, features: pd.DataFrame) -> CompetitionModel:
    known = limit_parts(tenders[tenders["offers"].notna()])
    return CompetitionModel().fit(
        known, features.loc[known.index], level(known["offers"]), tender_weights(known)
    )


def fit_prices(tenders: pd.DataFrame, features: pd.DataFrame) -> PriceModel:
    known = limit_parts(with_price(tenders))
    return PriceModel().fit(known, features.loc[known.index], tender_weights(known))


def between(tenders: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    first, last = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
    return tenders[tenders["published"].between(first, last, inclusive="left")]


def split(tenders: pd.DataFrame, start: date, end: date) -> tuple[pd.DataFrame, pd.DataFrame]:
    finished = tenders[tenders["offers"].notna()]
    past = finished["result_published"] < pd.Timestamp(start, tz="UTC")
    return finished[past], between(finished, start, end)


def settled(tenders: pd.DataFrame) -> pd.Series:
    results = tenders.groupby(["source", "tender_id"])["result_published"].count()
    return (results > 0).groupby("source").mean()


def by_source(
    asked: pd.DataFrame,
    unseen: pd.DataFrame,
    truth: np.ndarray,
    chances: np.ndarray,
    weights: np.ndarray,
) -> dict:
    found, ready = {}, settled(asked)
    for source in unseen["source"].unique():
        own = (unseen["source"] == source).to_numpy()
        found[source] = {
            "tenders": unseen.loc[own, "tender_id"].nunique(),
            "settled": float(ready[source]),
            "small": float(np.average(truth[own] == 0, weights=weights[own])),
            "model": scores(truth[own], chances[own], weights[own]),
        }
    return found


def evaluate_prices(tenders: pd.DataFrame, features: pd.DataFrame, start: date, end: date) -> dict:
    past, unseen = split(tenders, start, end)
    return check_prices(fit_prices(past, features), unseen, features)


def prices_are_useful(report: dict) -> bool:
    return all(report["prices"][name] >= least for name, least in ENOUGH_PRICES.items())


def evaluate(tenders: pd.DataFrame, features: pd.DataFrame, start: date, end: date) -> dict:
    past, unseen = split(tenders, start, end)
    weights, truth = tender_weights(unseen), level(unseen["offers"])

    average = IndustryAverage().fit(past, tender_weights(past))
    chances = fit(past, features).predict_proba(unseen, features.loc[unseen.index])
    shares = np.bincount(truth, weights=weights) / weights.sum()
    return {
        "trained_on": {"tenders": past["tender_id"].nunique(), "parts": len(past)},
        "tested_on": {
            "from": str(start),
            "to": str(end),
            "tenders": unseen["tender_id"].nunique(),
            "parts": len(unseen),
            "levels": dict(zip(LEVELS, shares.tolist(), strict=True)),
        },
        "industry_average": scores(truth, average.probabilities(unseen), weights),
        "model": scores(truth, chances, weights),
        "sources": by_source(between(tenders, start, end), unseen, truth, chances, weights),
        "prices": evaluate_prices(tenders, features, start, end),
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
    }


def fit_all(tenders: pd.DataFrame, features: pd.DataFrame, report: dict) -> CompetitionModel:
    model = fit(tenders, features)
    if prices_are_useful(report):
        model.prices = fit_prices(tenders, features)
    return model


def save_words(tenders: pd.DataFrame) -> None:
    titles = tenders.drop_duplicates("tender_id")[["title", "cpv"]].itertuples(index=False)
    text = json.dumps(learn_words(titles), ensure_ascii=False, separators=(",", ":"))
    (MODELS_DIR / "words.json").write_text(text, encoding="utf-8")


def save(model: CompetitionModel, report: dict) -> None:
    MODELS_DIR.mkdir(exist_ok=True)
    unfinished = MODELS_DIR / "model.pkl.tmp"
    with unfinished.open("wb") as file:
        pickle.dump(model, file)
    unfinished.replace(MODELS_DIR / "model.pkl")
    (MODELS_DIR / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the model and compare it with the average")
    parser.add_argument("--test-from", type=date.fromisoformat, required=True)
    parser.add_argument("--test-to", type=date.fromisoformat, required=True)
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    with connect() as db:
        tenders, history = read_frame(db, TENDERS_SQL), read_history(db)
    features = build_features(tenders, history)
    report = evaluate(tenders, features, options.test_from, options.test_to)
    log.info(json.dumps(report, indent=2))

    save(fit_all(tenders, features, report), report)
    save_words(tenders)
    log.info("Model saved")


if __name__ == "__main__":
    main()
