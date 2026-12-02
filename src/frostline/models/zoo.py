"""P5: the models and baselines of plan 3.3 behind one small interface: fit on Learn rows with
their learning weights, then score any rows. A higher score means a closer resemblance to wallets
that were later frozen; it is a ranking, never a probability of wrongdoing (10.2).

- Floors (level 0): RandomRanking, with a fixed seed, and ActivityOnly, transfers per day in the
  30 days before t.
- SingleNumber: the one feature, and direction, with the highest weighted AUROC on Learn; the
  "best single number" of checks 1 and 2 (6.7).
- Checklist (level 1): the red flags that transfers can test, following plan 3.1's mapping to
  FATF (2026) Annex A (T2 and T15 tempo, T4 rapid in and out, T2 and T3 counterparties, T16
  sudden activation). Each rule fires beyond the 90th percentile, or below the 10th, of Learn
  comparison rows; the score counts the rules fired, with ties broken by a fixed random draw. The
  Annex A texts themselves were not read when this was written and need checking against the
  report.
- Logistic regression (level 2, scikit-learn), LightGBM (level 3, the main candidate) and a
  small multilayer perceptron (level 4, PyTorch), averaged over five seeds (6.4). GraphSAGE
  (level 5) runs on Colab and is not part of this module.

Logistic regression and the network see each feature as sign(x) * log(1 + |x|), with missing
values set to the Learn median and then standardised on Learn rows. LightGBM takes the raw
features and handles missing values itself. Hyperparameters are tuned on Tune only (L9, GRID).
"""

from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

SEED = 42
SEEDS = (0, 1, 2, 3, 4)
GRID = {
    "logistic": [{"C": 0.1}, {"C": 1.0}, {"C": 10.0}],
    "lightgbm": [{"num_leaves": 15}, {"num_leaves": 31}, {"num_leaves": 63}],
    "mlp": [{"weight_decay": 1e-4}, {"weight_decay": 1e-3}],
}
# (feature, "high" or "low" or "near_one", Annex A items in the plan's mapping, 3.1)
CHECKLIST = (
    ("per_day_7d", "high", "T2, T15"),
    ("max_per_hour_7d", "high", "T2, T15"),
    ("dwell_median_hours_7d", "low", "T4"),
    ("pass_through_7d", "near_one", "T4"),
    ("counterparties_30d", "high", "T2, T3"),
    ("new_share_30d", "high", "T2, T3"),
    ("activation_ratio", "high", "T16"),
)


def _lowest(scores: np.ndarray) -> np.ndarray:
    """Missing scores rank last."""
    return np.where(np.isnan(scores), -np.inf, scores)


class RandomRanking:
    name = "random"

    def __init__(self, seed: int = SEED):
        self.seed = seed

    def fit(self, X, y, w, cols):
        return self

    def score(self, X):
        return np.random.default_rng(self.seed).random(len(X))


class _OneColumn:
    feature: str
    sign: float = 1.0

    def score(self, X):
        return _lowest(self.sign * X[:, self.index])


class ActivityOnly(_OneColumn):
    name = "activity"
    feature = "per_day_30d"

    def fit(self, X, y, w, cols):
        self.index = cols.index(self.feature)
        return self


class SingleNumber(_OneColumn):
    """The best single number on Learn: highest weighted AUROC over all features, either way."""

    name = "single_number"

    def fit(self, X, y, w, cols):
        best = (-1.0, 0, 1.0)
        for j in range(X.shape[1]):
            v = X[:, j]
            if np.isnan(v).all() or np.nanmin(v) == np.nanmax(v):
                continue
            filled = np.where(np.isnan(v), np.nanmin(v) - 1, v)
            auc = roc_auc_score(y, filled, sample_weight=w)
            sign = 1.0 if auc >= 0.5 else -1.0
            if max(auc, 1 - auc) > best[0]:
                best = (max(auc, 1 - auc), j, sign)
        _, self.index, self.sign = best
        self.feature = cols[self.index]
        return self


class Checklist:
    name = "checklist"

    def __init__(self, seed: int = SEED):
        self.seed = seed

    def fit(self, X, y, w, cols):
        comparison = X[np.asarray(y) == 0]
        self.rules = []
        for feature, kind, _ in CHECKLIST:
            if feature not in cols:
                continue
            j = cols.index(feature)
            v = comparison[:, j]
            v = v[~np.isnan(v)]
            if not len(v):
                continue
            cut = np.percentile(v, 10 if kind == "low" else 90)
            self.rules.append((j, kind, float(cut)))
        return self

    def fired(self, X) -> np.ndarray:
        count = np.zeros(len(X))
        with np.errstate(invalid="ignore"):
            for j, kind, cut in self.rules:
                v = X[:, j]
                if kind == "high":
                    hit = v > cut
                elif kind == "low":
                    hit = v < cut
                else:
                    hit = (v >= 0.9) & (v <= 1.1)
                count += np.nan_to_num(hit.astype(float))
        return count

    def score(self, X):
        tie = np.random.default_rng(self.seed).random(len(X)) * 1e-3
        return self.fired(X) + tie


class _Prepared:
    """Signed log, Learn medians for missing values, standardised on Learn."""

    def _prepare(self, X, fit: bool):
        Z = np.sign(X) * np.log1p(np.abs(X))
        if fit:
            with np.errstate(all="ignore"):
                med = np.nanmedian(Z, axis=0)
            self.median = np.where(np.isnan(med), 0.0, med)
        Z = np.where(np.isnan(Z), self.median, Z)
        if fit:
            self.mean, sd = Z.mean(axis=0), Z.std(axis=0)
            self.sd = np.where(sd > 0, sd, 1.0)
        return (Z - self.mean) / self.sd


class Logistic(_Prepared):
    name = "logistic"

    def __init__(self, C: float = 1.0):
        self.C = C

    def fit(self, X, y, w, cols):
        self.model = LogisticRegression(C=self.C, max_iter=2000)
        self.model.fit(self._prepare(X, fit=True), y, sample_weight=w)
        return self

    def score(self, X):
        return self.model.predict_proba(self._prepare(X, fit=False))[:, 1]


class LightGBM:
    name = "lightgbm"

    def __init__(self, num_leaves: int = 31, n_estimators: int = 400, learning_rate: float = 0.05):
        self.params = {
            "num_leaves": num_leaves,
            "n_estimators": n_estimators,
            "learning_rate": learning_rate,
            "min_child_samples": 50,
            "subsample": 0.8,
            "subsample_freq": 1,
            "colsample_bytree": 0.8,
            "reg_lambda": 1.0,
            "random_state": SEED,
            "deterministic": True,
            "force_row_wise": True,
            "verbose": -1,
        }

    def fit(self, X, y, w, cols):
        from lightgbm import LGBMClassifier

        self.model = LGBMClassifier(**self.params)
        self.model.fit(X, y, sample_weight=w)
        return self

    def score(self, X):
        return self.model.predict_proba(X)[:, 1]

    def contributions(self, X) -> np.ndarray:
        """LightGBM's own feature contributions (3.3); the last column is the base value."""
        return self.model.predict_proba(X, pred_contrib=True)


class MLP(_Prepared):
    """A small network: two hidden layers (64 and 32), five seeds, scores averaged (6.4). It
    trains for 15 passes over the rows, and for at least 1,500 steps when the rows are few."""

    name = "mlp"
    MIN_STEPS = 1500

    def __init__(self, weight_decay: float = 1e-4, epochs: int = 15, batch: int = 1024):
        self.weight_decay, self.epochs, self.batch = weight_decay, epochs, batch

    def fit(self, X, y, w, cols):
        import torch

        Z = torch.tensor(self._prepare(X, fit=True), dtype=torch.float32)
        target = torch.tensor(np.asarray(y), dtype=torch.float32)
        weight = torch.tensor(np.asarray(w), dtype=torch.float32)
        per_epoch = -(-len(Z) // self.batch)
        epochs = max(self.epochs, -(-self.MIN_STEPS // per_epoch))
        self.nets = []
        for seed in SEEDS:
            torch.manual_seed(seed)
            net = torch.nn.Sequential(
                torch.nn.Linear(Z.shape[1], 64),
                torch.nn.ReLU(),
                torch.nn.Dropout(0.1),
                torch.nn.Linear(64, 32),
                torch.nn.ReLU(),
                torch.nn.Linear(32, 1),
            )
            opt = torch.optim.Adam(net.parameters(), lr=1e-3, weight_decay=self.weight_decay)
            loss_fn = torch.nn.BCEWithLogitsLoss(reduction="none")
            order = torch.Generator().manual_seed(seed)
            net.train()
            for _ in range(epochs):
                for idx in torch.randperm(len(Z), generator=order).split(self.batch):
                    opt.zero_grad()
                    loss = (loss_fn(net(Z[idx]).squeeze(1), target[idx]) * weight[idx]).mean()
                    loss.backward()
                    opt.step()
            net.eval()
            self.nets.append(net)
        return self

    def score(self, X):
        import torch

        Z = torch.tensor(self._prepare(X, fit=False), dtype=torch.float32)
        with torch.no_grad():
            return np.mean([torch.sigmoid(n(Z)).squeeze(1).numpy() for n in self.nets], axis=0)


CANDIDATES = {"logistic": Logistic, "lightgbm": LightGBM, "mlp": MLP}
BASELINES = {
    "random": RandomRanking,
    "activity": ActivityOnly,
    "single_number": SingleNumber,
    "checklist": Checklist,
}
