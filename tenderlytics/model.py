import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder

from .features import CATEGORIES, LEVELS

SEED = 7
FOLDS = 4
TEXT_COLUMNS = [f"text_{name}" for name in LEVELS]


def join_text(tenders: pd.DataFrame) -> pd.Series:
    return (tenders["title"].fillna("") + " " + tenders["description"].fillna("")).str.lower()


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
        self.booster.fit(self.inputs(features, opinions), levels, sample_weight=weights)
        return self

    def inputs(self, features: pd.DataFrame, opinions: np.ndarray) -> pd.DataFrame:
        table = features.copy()
        table[CATEGORIES] = self.encoder.transform(features[CATEGORIES])
        table[TEXT_COLUMNS] = opinions
        return table

    def predict_proba(self, tenders: pd.DataFrame, features: pd.DataFrame) -> np.ndarray:
        opinions = self.text.predict_proba(join_text(tenders))
        return self.booster.predict_proba(self.inputs(features, opinions))
