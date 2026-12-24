import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder

from .features import CATEGORIES, SEED
from .text import join_text

FOLDS = 3
QUANTILES = {"low": 0.1, "middle": 0.5, "high": 0.9}
INSIDE = 0.8
NEWEST = 0.2
WIDEST = 4


def create_text_model() -> Pipeline:
    return Pipeline(
        [
            (
                "words",
                TfidfVectorizer(
                    min_df=10,
                    max_df=0.4,
                    max_features=40_000,
                    ngram_range=(1, 2),
                    sublinear_tf=True,
                    token_pattern=r"[^\W\d_]{3,}",
                    dtype=np.float32,
                ),
            ),
            ("price", Ridge(alpha=2.0, solver="sparse_cg", tol=1e-3)),
        ]
    )


def with_price(tenders: pd.DataFrame) -> pd.DataFrame:
    known = tenders["winning"].notna() & (tenders["winning"] > 0) & (tenders["source"] == "BZP")
    return tenders[known]


class PriceModel:
    def __init__(self) -> None:
        self.encoder = OrdinalEncoder(
            handle_unknown="use_encoded_value",
            unknown_value=np.nan,
            encoded_missing_value=np.nan,
            min_frequency=50,
        )
        self.text = create_text_model()
        self.boosters = {
            name: HistGradientBoostingRegressor(
                loss="quantile",
                quantile=quantile,
                learning_rate=0.1,
                max_iter=150,
                max_leaf_nodes=31,
                min_samples_leaf=60,
                categorical_features=CATEGORIES,
                early_stopping=False,
                random_state=SEED,
            )
            for name, quantile in QUANTILES.items()
        }
        self.margin = 0.0

    def fit(
        self, tenders: pd.DataFrame, features: pd.DataFrame, weights: np.ndarray
    ) -> "PriceModel":
        prices = np.log(tenders["winning"].astype(float).to_numpy())
        self.encoder.fit(features[CATEGORIES])
        words = join_text(tenders).to_numpy()
        opinions = np.zeros(len(tenders))
        for known, hidden in GroupKFold(FOLDS).split(words, prices, tenders["buyer_id"].fillna(-1)):
            model = create_text_model().fit(
                words[known], prices[known], price__sample_weight=weights[known]
            )
            opinions[hidden] = model.predict(words[hidden])
        self.text.fit(words, prices, price__sample_weight=weights)
        inputs = self.inputs(features, opinions)
        order = np.argsort(tenders["published"].to_numpy(), kind="stable")
        older, newest = np.split(order, [int(len(order) * (1 - NEWEST))])
        self.train(inputs.iloc[older], prices[older], weights[older])
        guess = self.guess(inputs.iloc[newest])
        outside = np.maximum(guess["low"] - prices[newest], prices[newest] - guess["high"])
        self.margin = weighted_quantile(outside, weights[newest], INSIDE)
        self.train(inputs, prices, weights)
        return self

    def train(self, inputs: pd.DataFrame, prices: np.ndarray, weights: np.ndarray) -> None:
        for booster in self.boosters.values():
            booster.fit(inputs, prices, sample_weight=weights)

    def inputs(self, features: pd.DataFrame, opinions: np.ndarray) -> pd.DataFrame:
        table = features.copy()
        table[CATEGORIES] = self.encoder.transform(features[CATEGORIES])
        return table.assign(text_price=opinions)

    def guess(self, inputs: pd.DataFrame) -> dict[str, np.ndarray]:
        return {name: booster.predict(inputs) for name, booster in self.boosters.items()}

    def predict(self, tenders: pd.DataFrame, features: pd.DataFrame) -> pd.DataFrame:
        guess = self.guess(self.inputs(features, self.text.predict(join_text(tenders))))
        found = pd.DataFrame(
            {
                "low": np.exp(guess["low"] - self.margin),
                "middle": np.exp(guess["middle"]),
                "high": np.exp(guess["high"] + self.margin),
            },
            index=tenders.index,
        )
        useful = (found["high"] <= WIDEST * found["low"]) & (tenders["source"] == "BZP")
        return found[useful & found["middle"].between(found["low"], found["high"])]


def weighted_quantile(values: np.ndarray, weights: np.ndarray, share: float) -> float:
    order = np.argsort(values)
    reached = np.cumsum(weights[order]) >= share * weights.sum()
    return float(np.asarray(values)[order][reached.argmax()])


def check_prices(model: PriceModel, tenders: pd.DataFrame, features: pd.DataFrame) -> dict:
    known = with_price(tenders)
    found = model.predict(known, features.loc[known.index])
    real = known.loc[found.index, "winning"].astype(float)
    weights = 1 / known.groupby("tender_id")["part"].transform("size")
    shown = weights.loc[found.index]
    inside = real.between(found["low"], found["high"])
    return {
        "tenders": int(known["tender_id"].nunique()),
        "shown": float(shown.sum() / weights.sum()),
        "inside": float(np.average(inside, weights=shown)) if len(found) else 0.0,
        "width": float((found["high"] / found["low"]).median()) if len(found) else 0.0,
    }
