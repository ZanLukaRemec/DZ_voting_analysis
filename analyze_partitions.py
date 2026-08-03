"""Ovrednotenje Louvainovih particij, shranjenih iz Pajka."""

import csv
import math
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PAJEK = ROOT / "data" / "pajek"
OUTPUT = ROOT / "data" / "processed"


def read_partition(path):
    lines = [
        line.strip()
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    return [int(value) for value in lines[1:]]


def read_edges(path):
    edges = []
    in_edges = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.casefold() == "*edges":
            in_edges = True
        elif in_edges and line:
            first, second, weight = line.split()
            edges.append((int(first) - 1, int(second) - 1, float(weight)))
    return edges


def modularity(edges, partition):
    total_weight = sum(weight for _, _, weight in edges)
    degrees = defaultdict(float)
    internal_weight = defaultdict(float)

    for first, second, weight in edges:
        degrees[first] += weight
        degrees[second] += weight
        if partition[first] == partition[second]:
            internal_weight[partition[first]] += weight

    group_degrees = defaultdict(float)
    for vertex, degree in degrees.items():
        group_degrees[partition[vertex]] += degree

    return sum(
        internal_weight[group] / total_weight
        - (degree / (2 * total_weight)) ** 2
        for group, degree in group_degrees.items()
    )


def agreement_scores(first, second, vertices):
    pairs = [(first[index], second[index]) for index in vertices]
    rows = Counter(value for value, _ in pairs)
    columns = Counter(value for _, value in pairs)
    cells = Counter(pairs)
    total = len(pairs)

    choose_two = lambda value: value * (value - 1) / 2
    cell_sum = sum(choose_two(value) for value in cells.values())
    row_sum = sum(choose_two(value) for value in rows.values())
    column_sum = sum(choose_two(value) for value in columns.values())
    total_pairs = choose_two(total)
    expected = row_sum * column_sum / total_pairs
    maximum = (row_sum + column_sum) / 2
    ari = (
        (cell_sum - expected) / (maximum - expected)
        if maximum != expected
        else 1.0
    )

    mutual_information = sum(
        count / total
        * math.log(count * total / (rows[first] * columns[second]))
        for (first, second), count in cells.items()
    )
    entropy_first = -sum(
        count / total * math.log(count / total)
        for count in rows.values()
    )
    entropy_second = -sum(
        count / total * math.log(count / total)
        for count in columns.values()
    )
    denominator = entropy_first + entropy_second
    nmi = 2 * mutual_information / denominator if denominator else 1.0
    return ari, nmi


def write_csv(path, columns, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(
            file, fieldnames=columns, lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def load_partitions(groups):
    results = []
    for partition_path in sorted(PAJEK.glob("k*/*_louvain.clu")):
        k = int(partition_path.parent.name.removeprefix("k"))
        network_name = partition_path.stem.removesuffix("_louvain")
        network_path = partition_path.with_name(f"{network_name}.net")
        variant = network_name.removesuffix(f"_k{k}")

        edges = read_edges(network_path)
        partition = read_partition(partition_path)
        active = {
            vertex
            for first, second, _ in edges
            for vertex in (first, second)
        }
        ari_groups, nmi_groups = agreement_scores(
            partition, groups, active
        )
        results.append(
            {
                "variant": variant,
                "k": k,
                "active": active,
                "partition": partition,
                "communities": len(
                    {partition[index] for index in active}
                ),
                "modularity": modularity(edges, partition),
                "group_modularity": modularity(edges, groups),
                "ari_groups": ari_groups,
                "nmi_groups": nmi_groups,
            }
        )
    return results


def main():
    groups = read_partition(PAJEK / "groups.clu")
    results = load_partitions(groups)
    OUTPUT.mkdir(parents=True, exist_ok=True)

    write_csv(
        OUTPUT / "partition_results.csv",
        [
            "variant",
            "k",
            "active_vertices",
            "communities",
            "modularity",
            "group_modularity",
            "ari_groups",
            "nmi_groups",
        ],
        [
            {
                "variant": result["variant"],
                "k": result["k"],
                "active_vertices": len(result["active"]),
                "communities": result["communities"],
                "modularity": f"{result['modularity']:.6f}",
                "group_modularity": f"{result['group_modularity']:.6f}",
                "ari_groups": f"{result['ari_groups']:.6f}",
                "nmi_groups": f"{result['nmi_groups']:.6f}",
            }
            for result in results
        ],
    )

    comparisons = []
    for first, second in combinations(results, 2):
        same_k = first["k"] == second["k"]
        same_variant = first["variant"] == second["variant"]
        if not same_k and not same_variant:
            continue
        common = first["active"] & second["active"]
        ari, nmi = agreement_scores(
            first["partition"], second["partition"], common
        )
        comparisons.append(
            {
                "comparison": "same_k" if same_k else "same_variant",
                "first_variant": first["variant"],
                "first_k": first["k"],
                "second_variant": second["variant"],
                "second_k": second["k"],
                "common_vertices": len(common),
                "ari": f"{ari:.6f}",
                "nmi": f"{nmi:.6f}",
            }
        )

    write_csv(
        OUTPUT / "partition_comparisons.csv",
        [
            "comparison",
            "first_variant",
            "first_k",
            "second_variant",
            "second_k",
            "common_vertices",
            "ari",
            "nmi",
        ],
        comparisons,
    )
    print(
        f"Analiziranih {len(results)} particij in "
        f"{len(comparisons)} primerjav."
    )


if __name__ == "__main__":
    main()
