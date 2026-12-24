import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder

from .features import CATEGORIES, HISTORY_KEYS, LEVELS, SEED
from .price import PriceModel
from .text import join_text

FOLDS = 4
TEXT_COLUMNS = [f"text_{name}" for name in LEVELS]
TYPICAL_ROWS = 25
ROWS_AT_ONCE = 4000


def history(*names: str) -> list[str]:
    return [f"{name}_{column}" for name in names for column in ("offers", "small")]


REASONS = {
    "subject": ["kind", "cpv2", *history("group", "category", "exact"), *TEXT_COLUMNS],
    "buyer": ["buyer_sector", *history(*(name for name in HISTORY_KEYS if "buyer" in name))],
    "region": ["province", *history("region")],
    "size": [
        "parts",
        "log_value",
        "log_deposit",
        "log_required",
        "deposit",
        "security",
        "duration",
    ],
    "time": ["days_to_apply"],
    "terms": ["procedure", "source", "eu_funded", "conditions", "price_weight"],
}


def create_text_model() -> Pipeline:
    return Pipeline(
        [
            (
                "words",
                TfidfVectorizer(
                    min_df=10,
                    max_df=0.4,
                    max_features=60_000,
                    ngram_range=(1, 2),
                    sublinear_tf=True,
                    token_pattern=r"[^\W\d_]{3,}",
                    dtype=np.float32,
                ),
            ),
            ("classifier", LogisticRegression(max_iter=400)),
        ]
    )


class CompetitionModel:
    def __init__(self) -> None:
        self.encoder = OrdinalEncoder(
            handle_unknown="use_encoded_value",
            unknown_value=np.nan,
            encoded_missing_value=np.nan,
            min_frequency=50,
        )
        self.text = create_text_model()
        self.booster = HistGradientBoostingClassifier(
            learning_rate=0.05,
            max_iter=150,
            max_leaf_nodes=15,
            min_samples_leaf=100,
            l2_regularization=5.0,
            categorical_features=CATEGORIES,
            early_stopping=False,
            random_state=SEED,
        )
        self.prices: PriceModel | None = None

    def fit(
        self, tenders: pd.DataFrame, features: pd.DataFrame, levels: np.ndarray, weights: np.ndarray
    ) -> "CompetitionModel":
        self.encoder.fit(features[CATEGORIES])
        words = join_text(tenders).to_numpy()
        opinions = np.zeros((len(tenders), len(LEVELS)))
        folds = GroupKFold(FOLDS).split(words, levels, tenders["buyer_id"].fillna(-1))
        for known, hidden in folds:
            model = create_text_model().fit(
                words[known], levels[known], classifier__sample_weight=weights[known]
            )
            opinions[hidden] = model.predict_proba(words[hidden])
        self.text.fit(words, levels, classifier__sample_weight=weights)
        inputs = self.inputs(features, opinions)
        self.booster.fit(inputs, levels, sample_weight=weights)
        self.typical = inputs.sample(TYPICAL_ROWS, weights=weights, random_state=SEED)
        return self

    def inputs(self, features: pd.DataFrame, opinions: np.ndarray) -> pd.DataFrame:
        table = features.copy()
        table[CATEGORIES] = self.encoder.transform(features[CATEGORIES])
        table[TEXT_COLUMNS] = opinions
        return table

    def read(self, tenders: pd.DataFrame, features: pd.DataFrame) -> pd.DataFrame:
        return self.inputs(features, self.text.predict_proba(join_text(tenders)))

    def predict_proba(self, tenders: pd.DataFrame, features: pd.DataFrame) -> np.ndarray:
        return self.booster.predict_proba(self.read(tenders, features))

    def small_chance(self, inputs: pd.DataFrame) -> np.ndarray:
        return self.booster.predict_proba(inputs)[:, 0]

    def explain(self, tenders: pd.DataFrame, features: pd.DataFrame) -> pd.DataFrame:
        inputs = self.read(tenders, features)
        chunks = range(0, len(inputs), ROWS_AT_ONCE)
        return pd.concat([self.compare(inputs.iloc[n : n + ROWS_AT_ONCE]) for n in chunks])

    def compare(self, inputs: pd.DataFrame) -> pd.DataFrame:
        chance = self.small_chance(inputs)
        found = {"chance": chance}
        for reason, columns in REASONS.items():
            changed, usual = inputs.copy(), np.zeros(len(inputs))
            for row in self.typical[columns].itertuples(index=False):
                changed[columns] = list(row)
                usual += self.small_chance(changed)
            found[reason] = chance - usual / len(self.typical)
        return pd.DataFrame(found, index=inputs.index)
