"""Izvoz podobnosti v neusmerjena unijska kNN-omrežja za Pajek."""

import csv
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PEOPLE = ROOT / "data" / "raw" / "people.csv"
SIMILARITIES = ROOT / "data" / "processed" / "similarities.csv"
OUTPUT = ROOT / "data" / "pajek"
K_VALUES = (5, 10, 20)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def union_knn_edges(edges, k):
    neighbours = defaultdict(list)
    for (a, b), weight in edges.items():
        neighbours[a].append((b, weight))
        neighbours[b].append((a, weight))

    selected = set()
    for vertex, candidates in neighbours.items():
        nearest = sorted(
            candidates, key=lambda item: (-item[1], item[0])
        )[:k]
        for neighbour, _ in nearest:
            selected.add(
                (min(vertex, neighbour), max(vertex, neighbour))
            )
    return selected


def network_filename(key, k):
    model, metric, weighted = key
    weighting = "entropy" if weighted == "true" else "plain"
    positive = "_positive" if metric == "pearson" else ""
    return f"{model}_{metric}_{weighting}{positive}_k{k}.net"


def write_network(path, people, edges, selected):
    with path.open("w", encoding="utf-8", newline="\n") as file:
        file.write(f"*Vertices {len(people)}\n")
        for index, person in enumerate(people, 1):
            name = person["name"].replace('"', "'")
            file.write(f'{index} "{name}"\n')
        file.write("*Edges\n")
        for edge in sorted(selected):
            file.write(f"{edge[0]} {edge[1]} {edges[edge]:.6f}\n")


def write_group_partition(path, people):
    def group_key(person):
        if person["group_acronym"] == "NeP":
            return f"NeP:{person['person_id']}"
        return person["group_acronym"]

    acronyms = sorted({group_key(person) for person in people})
    group_number = {
        acronym: number for number, acronym in enumerate(acronyms, 1)
    }
    with path.open("w", encoding="utf-8", newline="\n") as file:
        file.write(f"*Vertices {len(people)}\n")
        for person in people:
            file.write(f"{group_number[group_key(person)]}\n")


def main():
    people = read_csv(PEOPLE)
    vertex = {
        person["person_id"]: index
        for index, person in enumerate(people, 1)
    }

    networks = defaultdict(dict)
    for row in read_csv(SIMILARITIES):
        key = (
            row["model"],
            row["metric"],
            row["entropy_weighted"],
        )
        weight = float(row["similarity"])
        if row["metric"] == "pearson" and weight <= 0:
            continue
        a = vertex[row["person_a_id"]]
        b = vertex[row["person_b_id"]]
        networks[key][(min(a, b), max(a, b))] = weight

    OUTPUT.mkdir(parents=True, exist_ok=True)
    write_group_partition(OUTPUT / "groups.clu", people)

    exported = 0
    for k in K_VALUES:
        output_dir = OUTPUT / f"k{k}"
        output_dir.mkdir(parents=True, exist_ok=True)
        for key, edges in sorted(networks.items()):
            selected = union_knn_edges(edges, k)
            write_network(
                output_dir / network_filename(key, k),
                people,
                edges,
                selected,
            )
            exported += 1

    print(f"Izvozenih {exported} omrezij za k = {K_VALUES}.")


if __name__ == "__main__":
    main()
