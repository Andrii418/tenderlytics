import numpy as np
import pandas as pd

from tenderlytics.features import PRIOR_WEIGHT, level, past_results


def day(text: str) -> pd.Timestamp:
    return pd.Timestamp(text, tz="UTC")


HISTORY = pd.DataFrame(
    {
        "tender_id": ["a", "b", "b", "c"],
        "buyer_id": [1, 1, 1, 2],
        "published": [day("2026-01-10"), day("2026-02-10"), day("2026-02-10"), day("2026-01-01")],
        "offers": [0, 3, 3, 9],
    }
)


def ask(when: str, buyer: int) -> pd.Series:
    tenders = pd.DataFrame({"published": [day(when)], "buyer_id": [buyer]}, index=[7])
    return past_results(tenders, HISTORY, ["buyer_id"]).loc[7]


def test_levels():
    assert level(pd.Series([0, 1, 2, 3, 5, 6, 40])).tolist() == [0, 0, 0, 1, 1, 2, 2]


AVERAGE = np.log1p([0, 3, 9]).mean()


def expected(offers: list[int]) -> float:
    return (np.log1p(offers).sum() + PRIOR_WEIGHT * AVERAGE) / (len(offers) + PRIOR_WEIGHT)


def test_results_from_the_future_are_never_used():
    assert np.isclose(ask("2026-01-05", 1)["offers"], AVERAGE)
    assert np.isclose(ask("2026-01-10", 1)["offers"], AVERAGE)
    assert np.isclose(ask("2026-01-11", 1)["offers"], expected([0]))


def test_tender_with_many_parts_counts_once():
    assert np.isclose(ask("2026-03-01", 1)["offers"], expected([0, 3]))


def test_unknown_buyer_gets_the_average():
    assert np.isclose(ask("2026-03-01", 99)["offers"], AVERAGE)
