"""Basic tennis Elo using local TennisMyLife ATP Tour CSV files.

Put 2025.csv and 2026.csv beside this file, then run:
    python basic_elo.py

This script uses only Python's standard library.
"""

import csv
from datetime import datetime
from pathlib import Path

INITIAL_ELO = 1500
K = 32
INPUT_FILES = ("2025.csv", "2026.csv")
REQUIRED_COLUMNS = {
    "tourney_date", "tourney_id", "match_num", "score",
    "winner_id", "winner_name", "loser_id", "loser_name",
}
INCOMPLETE_RESULTS = ("W/O", "RET", "DEF", "ABD")


def load_matches(folder):
    """Read both seasons and return the matches in approximate playing order."""
    matches = []
    seen_matches = set()
    skipped = 0

    for filename in INPUT_FILES:
        # utf-8-sig also handles a byte-order mark in the header, if present.
        with (folder / filename).open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            missing = REQUIRED_COLUMNS.difference(reader.fieldnames or [])
            if missing:
                raise ValueError(f"{filename} is missing columns: {', '.join(sorted(missing))}")

            for row in reader:
                # Skip rows that cannot supply a usable result and walkovers,
                # retirements, defaults, and abandoned matches.
                row = {column: (row[column] or "").strip() for column in REQUIRED_COLUMNS}
                if (
                    not all(row.values())
                    or row["winner_id"] == row["loser_id"]
                    or any(marker in row["score"].upper() for marker in INCOMPLETE_RESULTS)
                ):
                    skipped += 1
                    continue

                try:
                    date = datetime.strptime(row["tourney_date"], "%Y%m%d")
                    match_number = int(row["match_num"])
                except ValueError:
                    skipped += 1
                    continue

                # A repeated match should change ratings only once.
                match_id = (row["tourney_id"], match_number)
                if match_id in seen_matches:
                    skipped += 1
                    continue
                seen_matches.add(match_id)

                # The date is the tournament start date. Match numbers give
                # an order within each event. Simultaneous and overlapping
                # tournaments cannot be ordered exactly with these fields.
                order = (date, row["tourney_id"], match_number)
                matches.append((order, row))

    matches.sort(key=lambda match: match[0])
    return matches, skipped


def win_probability(rating_a, rating_b):
    """Estimate player A's chance of beating player B before they play."""
    # Equal ratings give each player a 50% chance. A higher rating for A
    # makes the exponent smaller and pushes A's chance above 50%.
    return 1 / (1 + 10 ** ((rating_b - rating_a) / 400))


def calculate_ratings(matches):
    ratings = {}
    names = {}

    for _, row in matches:
        winner = row["winner_id"]
        loser = row["loser_id"]

        # IDs keep the same player together if their name spelling changes.
        # A player starts at 1500 the first time they appear in these files.
        winner_elo = ratings.get(winner, INITIAL_ELO)
        loser_elo = ratings.get(loser, INITIAL_ELO)
        expected_win = win_probability(winner_elo, loser_elo)

        # Elo change = K * (actual result - expected result).
        # The winner scored 1 and the loser scored 0. One gains exactly
        # what the other loses. An upset moves ratings more than an expected
        # win. For two equally rated players, the change is 32 * 0.5 = 16.
        change = K * (1 - expected_win)
        ratings[winner] = winner_elo + change
        ratings[loser] = loser_elo - change
        names[winner] = row["winner_name"]
        names[loser] = row["loser_name"]

    return ratings, names


def main():
    folder = Path(__file__).resolve().parent
    try:
        matches, skipped = load_matches(folder)
    except FileNotFoundError as error:
        filename = Path(error.filename).name
        raise SystemExit(f"Place {filename} beside basic_elo.py and run it again.")
    except (OSError, ValueError, csv.Error) as error:
        raise SystemExit(f"Could not read the match files: {error}")

    if not matches:
        raise SystemExit(f"No usable matches found. Rows skipped: {skipped}")

    ratings, names = calculate_ratings(matches)

    # This ranking reflects only the supplied results. All surfaces use the
    # same rating and K. Elo here ignores score margin and time away, and
    # ratings based on just a few matches can be noisy.
    ranked_players = sorted(ratings, key=lambda player: (-ratings[player], names[player]))
    print(f"Matches used: {len(matches):,} | Rows skipped: {skipped:,}")
    print(f"{'Rank':>4}  {'Elo':>7}  Player")
    for rank, player in enumerate(ranked_players, start=1):
        print(f"{rank:>4}  {ratings[player]:>7.1f}  {names[player]}")


if __name__ == "__main__":
    main()
