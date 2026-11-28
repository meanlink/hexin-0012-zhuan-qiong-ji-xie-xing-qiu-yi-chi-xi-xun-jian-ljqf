import numpy as np
from sklearn.metrics import balanced_accuracy_score, confusion_matrix
from sklearn.model_selection import GroupShuffleSplit
from sklearn.tree import DecisionTreeClassifier

from core.errors import DomainError

from .references import FEATURES, LABELS


def drop_in_tree():
    return DecisionTreeClassifier(max_depth=4, min_samples_leaf=3, random_state=20261125)


def classify(features, cases, counts, digest):
    x = np.array([[row[key] for key in FEATURES] for row in cases])
    labels = np.array([row["reference_label"] for row in cases])
    groups = np.array([row["specimen_group"] for row in cases])
    split = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=12)
    train, holdout = next(split.split(x, labels, groups=groups))
    if set(labels[train]) != set(LABELS) or set(labels[holdout]) != set(LABELS):
        raise DomainError(409, "reference holdout lacks coverage for every outcome")
    validation_tree = drop_in_tree().fit(x[train], labels[train])
    holdout_predictions = validation_tree.predict(x[holdout])

    tree = drop_in_tree().fit(x, labels)
    angles = [[features[key] for key in FEATURES]]
    label = str(tree.predict(angles)[0])
    probabilities = tree.predict_proba(angles)[0]
    diagnostics = {
        "specimens_per_label": counts,
        "calibration_sha256": digest,
        "holdout_specimens": len(holdout),
        "holdout_groups": [int(group) for group in sorted(set(groups[holdout]))],
        "label_order": list(LABELS),
        "holdout_confusion": confusion_matrix(labels[holdout], holdout_predictions, labels=LABELS).tolist(),
        "holdout_balanced_accuracy": round(float(balanced_accuracy_score(labels[holdout], holdout_predictions)), 4),
        "probabilities": {str(key): round(float(p), 4) for key, p in zip(tree.classes_, probabilities)},
        "feature_importance": {
            key: round(float(weight), 4) for key, weight in zip(FEATURES, tree.feature_importances_)
        },
        "tree_depth": tree.get_depth(),
    }
    return label, diagnostics
