"""Prenos poimenskih glasovanj DZ iz API-ja Parlameter."""

import csv
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


BASE_URL = "https://data.parlameter.si/v3"
MANDATE_ID = 2
HOUSE_ID = 137
START_DATE = "2022-05-13"
END_DATE = "2026-04-10"  # Izključujoča meja.

OUTPUT = Path(__file__).resolve().parent / "data" / "raw"


def get_json(path, params=None):
    url = f"{BASE_URL}/{path}"
    if params:
        url += "?" + urlencode(params)
    request = Request(url, headers={"User-Agent": "dz-vote-pipeline"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def get_all(path, params=None, limit=1000):
    rows = []
    while True:
        page = get_json(
            path,
            {**(params or {}), "limit": limit, "offset": len(rows)},
        )
        rows.extend(page["results"])
        if len(rows) >= page["count"]:
            return rows


def write_csv(filename, columns, rows):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with (OUTPUT / filename).open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=columns, lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def main():
    sessions = get_all(
        "sessions/",
        {"mandate": MANDATE_ID, "organizations": HOUSE_ID},
    )
    session_names = {
        session["id"]: session["name"] for session in sessions
    }

    votes = []
    for index, session in enumerate(sessions, 1):
        session_votes = get_all(
            "votes/", {"motion__session": session["id"]}
        )
        votes.extend(
            {**vote, "session_id": session["id"]}
            for vote in session_votes
            if vote["has_ballots"]
            and not vote["has_anonymous_ballots"]
            and START_DATE <= vote["timestamp"][:10] < END_DATE
        )
        print(f"\rSeje: {index}/{len(sessions)}", end="")
    print()
    votes.sort(key=lambda vote: (vote["timestamp"], vote["id"]))

    ballots = []
    for index, vote in enumerate(votes, 1):
        ballots.extend(
            get_all("ballots/", {"vote": vote["id"]}, limit=200)
        )
        print(f"\rGlasovanja: {index}/{len(votes)}", end="")
    print()

    memberships = get_all(
        "person-memberships/",
        {
            "mandate": MANDATE_ID,
            "organization": HOUSE_ID,
            "role": "voter",
        },
    )
    person_ids = {
        membership["member"] for membership in memberships
    } | {
        ballot["personvoter"]
        for ballot in ballots
        if ballot["personvoter"] is not None
    }
    people = [
        get_json(f"people/{person_id}/")
        for person_id in sorted(person_ids)
    ]

    final_membership = {}
    for membership in memberships:
        person_id = membership["member"]
        previous = final_membership.get(person_id)
        if previous is None or (membership["start_time"] or "") > (
            previous["start_time"] or ""
        ):
            final_membership[person_id] = membership

    group_ids = {
        membership["on_behalf_of"]
        for membership in final_membership.values()
        if membership["on_behalf_of"] is not None
    }
    groups = {
        group_id: get_json(f"organizations/{group_id}/")
        for group_id in group_ids
    }

    write_csv(
        "votes.csv",
        [
            "vote_id",
            "session_id",
            "session_name",
            "motion_id",
            "name",
            "timestamp",
            "result",
            "for",
            "against",
            "abstain",
            "absent",
            "did_not_vote",
        ],
        [
            {
                "vote_id": vote["id"],
                "session_id": vote["session_id"],
                "session_name": session_names[vote["session_id"]],
                "motion_id": vote["motion"],
                "name": vote["name"],
                "timestamp": vote["timestamp"],
                "result": vote["result"],
                "for": vote["results"].get("for", 0),
                "against": vote["results"].get("against", 0),
                "abstain": vote["results"].get("abstain", 0),
                "absent": vote["results"].get("absent", 0),
                "did_not_vote": vote["results"].get("did not vote", 0),
            }
            for vote in votes
        ],
    )

    write_csv(
        "ballots.csv",
        ["ballot_id", "vote_id", "person_id", "option"],
        [
            {
                "ballot_id": ballot["id"],
                "vote_id": ballot["vote"],
                "person_id": ballot["personvoter"],
                "option": ballot["option"],
            }
            for ballot in sorted(ballots, key=lambda row: row["id"])
        ],
    )

    people_rows = []
    for person in people:
        membership = final_membership.get(person["id"])
        group_id = membership["on_behalf_of"] if membership else None
        group = groups.get(group_id, {})
        unaffiliated = membership is not None and group_id is None
        people_rows.append(
            {
                "person_id": person["id"],
                "name": person["name"],
                "group_id": group_id,
                "group_name": (
                    "Brez poslanske skupine"
                    if unaffiliated
                    else group.get("name")
                ),
                "group_acronym": (
                    "NeP" if unaffiliated else group.get("acronym")
                ),
            }
        )

    write_csv(
        "people.csv",
        [
            "person_id",
            "name",
            "group_id",
            "group_name",
            "group_acronym",
        ],
        people_rows,
    )
    print(
        f"Koncano: {len(votes)} glasovanj, "
        f"{len(ballots)} glasovnic, {len(people)} oseb."
    )


if __name__ == "__main__":
    main()
