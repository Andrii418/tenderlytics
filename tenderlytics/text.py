import pandas as pd


def join_text(tenders: pd.DataFrame) -> pd.Series:
    return (tenders["title"].fillna("") + " " + tenders["description"].fillna("")).str.lower()
