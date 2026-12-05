#Recency-weighted basic tennis Elo using local TennisMyLife ATP Tour CSV files.

import csv
from datetime import datetime
from pathlib import Path

INITIAL_ELO = 1500
BASE_K = 32
RECENT_K = 48
RECENCY_DAYS = 90
INPUT_FILES = ("2025.csv", "2026.csv")
REQUIRED_COLUMNS = {
    "tourney_date", "tourney_id", "match_num", "score",
    "winner_id", "winner_name", "loser_id", "loser_name",
}
INCOMPLETE_RESULTS = ("W/O", "RET", "DEF", "ABD")


def load_matches(folder):
    #Read both seasons and return the matches in approximate playing order.
    matches = []
    seen_matches = set()
    skipped = 0

    for filename in INPUT_FILES:
        with (folder / filename).open(encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            missing = REQUIRED_COLUMNS.difference(reader.fieldnames or [])
            if missing:
                raise ValueError(f"{filename} is missing columns: {', '.join(sorted(missing))}")

            for row in reader:
                #Skip rows that cannot supply a usable result and walkovers, retirements, defaults, and abandoned matches.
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

                #A repeated match should change ratings only once.
                match_id = (row["tourney_id"], match_number)
                if match_id in seen_matches:
                    skipped += 1
                    continue
                seen_matches.add(match_id)

                #The date is the tournament start date. Match numbers give an order within each event.
                order = (date, row["tourney_id"], match_number)
                matches.append((order, row))

    matches.sort(key=lambda match: match[0])
    return matches, skipped


def win_probability(rating_a, rating_b):
    #Estimate player A's chance of beating player B before they play.
    #Equal ratings give each player a 50% chance. A higher rating for A makes the exponent smaller and pushes A's chance above 50%.
    return 1 / (1 + 10 ** ((rating_b - rating_a) / 400))


def k_for_match(match_date, latest_date):
    """Increase K linearly over the last 90 days of the supplied results."""
    age_days = (latest_date - match_date).days
    recency = max(0, 1 - age_days / RECENCY_DAYS)
    return BASE_K + (RECENT_K - BASE_K) * recency


def calculate_ratings(matches):
    ratings = {}
    names = {}

    # The final row has the latest usable tournament start date. As new results arrive, rerun the history so older matches get less weight.
    latest_date = matches[-1][0][0]
    for (match_date, _, _), row in matches:
        winner = row["winner_id"]
        loser = row["loser_id"]
        winner_elo = ratings.get(winner, INITIAL_ELO)
        loser_elo = ratings.get(loser, INITIAL_ELO)
        expected_win = win_probability(winner_elo, loser_elo)

        #Elo change = K * (actual result - expected result).
        #The winner scored 1 and the loser scored 0. One gains exactly what the other loses. 
        #At equal ratings a win moves each player by K / 2, or 16 points for an older match and 24 for the most recent match.
        k = k_for_match(match_date, latest_date)
        change = k * (1 - expected_win)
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
        raise SystemExit(f"Place {filename} beside basic_elo_recent.py and run it again.")
    except (OSError, ValueError, csv.Error) as error:
        raise SystemExit(f"Could not read the match files: {error}")

    if not matches:
        raise SystemExit(f"No usable matches found. Rows skipped: {skipped}")

    ratings, names = calculate_ratings(matches)
    ranked_players = sorted(ratings, key=lambda player: (-ratings[player], names[player]))
    print(f"Recency reference date: {matches[-1][0][0]:%Y-%m-%d}")
    print(f"K rises from {BASE_K} to {RECENT_K} over the last {RECENCY_DAYS} days.")
    print(f"Matches used: {len(matches):,} | Rows skipped: {skipped:,}")
    print(f"{'Rank':>4}  {'Elo':>7}  Player")
    for rank, player in enumerate(ranked_players, start=1):
        print(f"{rank:>4}  {ratings[player]:>7.1f}  {names[player]}")


if __name__ == "__main__":
    main()

