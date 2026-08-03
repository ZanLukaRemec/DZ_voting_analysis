"""Priprava glasovalne matrike poslanci × glasovanja."""

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
OUTPUT = ROOT / "data" / "processed" / "vote_matrix.csv"


def read_csv(filename):
    with (RAW / filename).open(
        encoding="utf-8-sig", newline=""
    ) as file:
        return list(csv.DictReader(file))


def keep_vote(vote):
    name = vote["name"].casefold()
    procedural = (
        name == "dnevni red v celoti"
        or "dnevnega reda" in name
        or name == "navzočnost"
        or name.startswith("proceduralni predlog")
    )
    expressed_positions = sum(
        int(vote[option]) > 0
        for option in ("for", "against", "abstain")
    )
    return not procedural and expressed_positions >= 2


def main():
    votes = read_csv("votes.csv")
    ballots = read_csv("ballots.csv")
    people = read_csv("people.csv")

    kept_votes = [vote for vote in votes if keep_vote(vote)]
    vote_ids = [vote["vote_id"] for vote in kept_votes]
    kept_ids = set(vote_ids)
    choices = {
        (ballot["person_id"], ballot["vote_id"]): ballot["option"]
        for ballot in ballots
        if ballot["vote_id"] in kept_ids
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["person_id", "name", *vote_ids])
        for person in people:
            writer.writerow(
                [
                    person["person_id"],
                    person["name"],
                    *[
                        choices.get((person["person_id"], vote_id), "")
                        for vote_id in vote_ids
                    ],
                ]
            )

    print(f"Vsa glasovanja: {len(votes)}")
    print(f"Izlocena glasovanja: {len(votes) - len(kept_votes)}")
    print(f"Vkljucena glasovanja: {len(kept_votes)}")
    print(f"Poslanci v matriki: {len(people)}")


if __name__ == "__main__":
    main()
