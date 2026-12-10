"""Model zoo, built from the protocol so that hyperparameters and feature sets are part of the hashed record."""
from __future__ import annotations

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from maloti.protocol import Protocol


def build_models(proto: Protocol) -> dict:
    """Return {name: (feature columns, fresh unfitted estimator)}."""
    raw, weather = proto.feature_group("raw"), proto.feature_group("weather")
    static, season = proto.feature_group("static"), proto.feature_group("season")
    persist = proto.feature_group("persistence")
    lg, bo = proto["models"]["logistic"], proto["models"]["boosting"]

    def logistic():
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=lg["max_iter"], C=lg["C"]))

    def logistic_with_site_intercepts():
        # Control: weather plus a free intercept per site. Whatever terrain adds beyond this is not just site base rates.
        ct = ColumnTransformer([("num", StandardScaler(), weather + season), ("site", OneHotEncoder(handle_unknown="ignore"), ["site_id"])])
        return make_pipeline(ct, LogisticRegression(max_iter=lg["max_iter"], C=lg["C"]))

    # early_stopping=False: the automatic internal split is random by row and would leak correlated site-days
    # once a training set exceeds 10,000 rows.
    boosting = HistGradientBoostingClassifier(**bo, early_stopping=False)
    return {
        "seasonal": (season, logistic()),
        "raw_calibrated": (raw, logistic()),
        "weather_only": (weather + season, logistic()),
        "weather_site_effects": (weather + season + ["site_id"], logistic_with_site_intercepts()),
        "terrain_logistic": (weather + static + season, logistic()),
        "terrain_boosting": (weather + static + season, boosting),
        # Rival: the newest clear satellite label available before the run, its age, and season. No forecast at all.
        "persistence": (persist + season, logistic()),
        # What a product would ship: the terrain model that also knows what the satellite last saw.
        "terrain_persistence": (weather + static + season + persist, logistic()),
    }
