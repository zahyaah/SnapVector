"""The compact model format that src/lib/quality/predict.ts reads."""

from __future__ import annotations


def convert_tree(node: dict):
    if "leaf_value" in node:
        return node["leaf_value"]
    assert node["decision_type"] == "<=", "only numeric splits are supported"
    return [
        node["split_feature"],
        node["threshold"],
        convert_tree(node["left_child"]),
        convert_tree(node["right_child"]),
    ]


def walk(node, values) -> float:
    while isinstance(node, list):
        feature, split, left, right = node
        node = left if values[feature] <= split else right
    return node


def predict(model: dict, features: dict) -> float:
    values = [features[name] for name in model["features"]]
    score = 0.0
    if "linear" in model:
        linear = model["linear"]
        score = linear["intercept"] + sum(
            (v - m) / s * c
            for v, m, s, c in zip(values, linear["mean"], linear["scale"], linear["coefficients"])
        )
    score += sum(walk(tree, values) for tree in model.get("trees", []))
    return min(1.0, max(0.0, score))
