"""Conformal calibration. All functions work on arrays with one row per instance, one column per letter.

Prediction sets are {k : score_k >= threshold}. A threshold of -inf returns every option.
"""
from __future__ import annotations

import numpy as np


def crc_threshold(scores: np.ndarray, labels: np.ndarray, alpha: float, loss: str = "fraction") -> float:
    """Option-wise conformal risk control (Angelopoulos et al., ICLR 2024).

    loss="fraction": share of the labelled options missing from the set (proposal, Section 4.3).
    loss="any":      1 if none of the labelled options is in the set (target = the paper's success rate).
    Returns the largest threshold t = 1 - lambda with n/(n+1) * R_n + 1/(n+1) <= alpha.
    """
    labels = labels.astype(bool)
    if not labels.any(1).all():
        raise ValueError("every calibration instance needs at least one labelled option")
    n = len(scores)
    if loss == "any":
        value = np.where(labels, scores, -np.inf).max(1)  # leaves the set when t exceeds this
        weight = np.ones(n)
    else:
        row, _ = np.nonzero(labels)
        value, weight = scores[labels], 1.0 / labels.sum(1)[row]
    order = np.argsort(value, kind="stable")
    value, weight = value[order], weight[order]
    budget = alpha * (n + 1) - 1  # largest admissible total loss
    if budget < 0:
        return -np.inf
    total = np.concatenate([[0.0], np.cumsum(weight)])
    # At threshold t the total loss is the weight of all values strictly below t.
    cand, first = np.unique(value, return_index=True)
    ok = np.nonzero(total[first] <= budget + 1e-9)[0]
    best = cand[ok[-1]]
    # Everything may be dropped: the infimum over lambda is then the top of the score range.
    return float("inf") if total[-1] <= budget + 1e-9 else float(best)


def softmax_t(logp: np.ndarray, temperature: float = 5.0) -> np.ndarray:
    z = logp / temperature
    z = np.exp(z - z.max(1, keepdims=True))
    return z / z.sum(1, keepdims=True)


def cp_threshold(scores: np.ndarray, labels: np.ndarray, alpha: float) -> float:
    """Split conformal prediction with one label; with several, the best-scored one, as in [1]."""
    n = len(scores)
    nonconf = np.sort(1 - np.where(labels.astype(bool), scores, -np.inf).max(1))
    k = int(np.ceil((n + 1) * (1 - alpha)))
    return -np.inf if k > n else float(1 - nonconf[k - 1])


def thresholds(scores: np.ndarray, labels: np.ndarray, copies: np.ndarray, alpha: float, loss: str) -> np.ndarray:
    """One threshold per row of `copies`, which says how often each instance is in that calibration set.

    Equals crc_threshold (loss "fraction" or "any") or cp_threshold (loss "cp") on the repeated instances.
    """
    labels, n = labels.astype(bool), copies.sum(1)
    if loss == "fraction":
        row, _ = np.nonzero(labels)
        value, weight = scores[labels], 1.0 / labels.sum(1)[row]
    else:
        row, value, weight = np.arange(len(scores)), np.where(labels, scores, -np.inf).max(1), np.ones(len(scores))
    budget = n - np.ceil((n + 1) * (1 - alpha)) if loss == "cp" else alpha * (n + 1) - 1
    order = np.argsort(value, kind="stable")
    total = np.zeros((len(copies), len(order) + 1))
    np.cumsum(copies[:, row[order]] * weight[order], axis=1, out=total[:, 1:])
    cand, first = np.unique(value[order], return_index=True)
    fits = (total[:, first] <= budget[:, None] + 1e-9).sum(1)  # the loss grows with the threshold
    return np.where(budget < 0, -np.inf, np.where(total[:, -1] <= budget + 1e-9, np.inf, cand[fits - 1]))


def predict(scores: np.ndarray, threshold: float) -> np.ndarray:
    return scores >= threshold - 1e-12
