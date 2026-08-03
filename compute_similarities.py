"""Izračun podobnosti poslancev iz glasovalne matrike."""

import csv
import math
from collections import Counter
from itertools import combinations
from pathlib import Path


ROOT = Path(__file__).resolve().parent
MATRIX = ROOT / "data" / "processed" / "vote_matrix.csv"
OUTPUT = ROOT / "data" / "processed"
MIN_COMMON_VOTES = 100

MODELS = {
    "M1": (
        {"for": "for", "against": "against"},
        ("smc", "jaccard"),
    ),
    "M2": (
        {"for": "for", "against": "against", "abstain": "abstain"},
        ("smc", "jaccard"),
    ),
    "M3": (
        {
            "for": "for",
            "against": "against",
            "abstain": "abstain",
            "absent": "absent",
        },
        ("smc", "jaccard"),
    ),
    "M4": (
        {
            "for": "support",
            "against": "non_support",
            "abstain": "non_support",
        },
        ("smc", "jaccard"),
    ),
    "M5": (
        {
            "for": "non_opposition",
            "against": "opposition",
            "abstain": "non_opposition",
        },
        ("smc", "jaccard"),
    ),
    "M6": (
        {"for": 1, "against": -1, "abstain": 0},
        ("pearson", "ordinal_agreement"),
    ),
}


def read_matrix():
    with MATRIX.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.reader(file))
    vote_ids = rows[0][2:]
    people = [(row[0], row[1], row[2:]) for row in rows[1:]]
    return vote_ids, people


def normalized_entropy(values, category_count):
    counts = Counter(values)
    return sum(
        -(count / len(values)) * math.log(count / len(values))
        for count in counts.values()
    ) / math.log(category_count)


def smc_and_jaccard(values_a, values_b, weights, categories):
    total = sum(weights)
    smc = sum(
        weight
        for a, b, weight in zip(values_a, values_b, weights)
        if a == b
    ) / total

    category_scores = []
    for category in categories:
        union = sum(
            weight
            for a, b, weight in zip(values_a, values_b, weights)
            if a == category or b == category
        )
        if union:
            intersection = sum(
                weight
                for a, b, weight in zip(values_a, values_b, weights)
                if a == category and b == category
            )
            category_scores.append(intersection / union)
    return smc, sum(category_scores) / len(category_scores)


def pearson(values_a, values_b, weights):
    total = sum(weights)
    mean_a = sum(
        value * weight for value, weight in zip(values_a, weights)
    ) / total
    mean_b = sum(
        value * weight for value, weight in zip(values_b, weights)
    ) / total
    covariance = sum(
        weight * (a - mean_a) * (b - mean_b)
        for a, b, weight in zip(values_a, values_b, weights)
    )
    variance_a = sum(
        weight * (a - mean_a) ** 2
        for a, weight in zip(values_a, weights)
    )
    variance_b = sum(
        weight * (b - mean_b) ** 2
        for b, weight in zip(values_b, weights)
    )
    denominator = math.sqrt(variance_a * variance_b)
    return covariance / denominator if denominator else None


def pearson_and_ordinal_agreement(values_a, values_b, weights):
    correlation = pearson(values_a, values_b, weights)
    agreement = sum(
        weight * (1 - abs(a - b) / 2)
        for a, b, weight in zip(values_a, values_b, weights)
    ) / sum(weights)
    return correlation, agreement


def format_number(value):
    return "" if value is None else f"{value:.6f}"


def main():
    vote_ids, people = read_matrix()
    OUTPUT.mkdir(parents=True, exist_ok=True)

    with (
        (OUTPUT / "similarities.csv").open(
            "w", encoding="utf-8-sig", newline=""
        ) as similarity_file,
        (OUTPUT / "vote_entropy.csv").open(
            "w", encoding="utf-8-sig", newline=""
        ) as entropy_file,
    ):
        similarity_writer = csv.writer(
            similarity_file, lineterminator="\n"
        )
        entropy_writer = csv.writer(entropy_file, lineterminator="\n")
        similarity_writer.writerow(
            [
                "model",
                "metric",
                "entropy_weighted",
                "person_a_id",
                "person_a_name",
                "person_b_id",
                "person_b_name",
                "common_votes",
                "similarity",
            ]
        )
        entropy_writer.writerow(
            ["model", "vote_id", "valid_ballots", "informative", "entropy"]
        )

        for model_name, (mapping, metrics) in MODELS.items():
            categories = tuple(dict.fromkeys(mapping.values()))
            transformed = [
                [mapping.get(option) for option in options]
                for _, _, options in people
            ]

            weights = []
            informative_columns = []
            for column, vote_id in enumerate(vote_ids):
                values = [
                    row[column]
                    for row in transformed
                    if row[column] is not None
                ]
                weight = normalized_entropy(values, len(categories))
                informative = len(set(values)) >= 2
                weights.append(weight)
                if informative:
                    informative_columns.append(column)
                entropy_writer.writerow(
                    [
                        model_name,
                        vote_id,
                        len(values),
                        str(informative).lower(),
                        format_number(weight),
                    ]
                )

            pair_count = 0
            for person_a, person_b in combinations(range(len(people)), 2):
                common = [
                    (
                        transformed[person_a][column],
                        transformed[person_b][column],
                        weights[column],
                    )
                    for column in informative_columns
                    if transformed[person_a][column] is not None
                    and transformed[person_b][column] is not None
                ]
                if len(common) < MIN_COMMON_VOTES:
                    continue

                pair_count += 1
                values_a, values_b, entropy_weights = map(list, zip(*common))
                id_a, name_a, _ = people[person_a]
                id_b, name_b, _ = people[person_b]

                for weighted, pair_weights in (
                    (False, [1.0] * len(common)),
                    (True, entropy_weights),
                ):
                    if metrics[0] == "smc":
                        scores = smc_and_jaccard(
                            values_a, values_b, pair_weights, categories
                        )
                    else:
                        scores = pearson_and_ordinal_agreement(
                            values_a, values_b, pair_weights
                        )

                    for metric, score in zip(metrics, scores):
                        similarity_writer.writerow(
                            [
                                model_name,
                                metric,
                                str(weighted).lower(),
                                id_a,
                                name_a,
                                id_b,
                                name_b,
                                len(common),
                                format_number(score),
                            ]
                        )

            print(
                f"{model_name}: {len(informative_columns)} glasovanj, "
                f"{pair_count} parov"
            )


if __name__ == "__main__":
    main()
