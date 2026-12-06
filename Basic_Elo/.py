#Tennis Elo System
import csv
from pathlib import Path

STARTING_ELO = 1500
K = 32


def load_matches():
    folder = Path(__file__).parent
    matches = []
    seen = set()
    skipped = 0

    for filename in ["2025.csv", "2026.csv"]:
        with (folder / filename).open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                score = row["score"].strip().upper()
                if not score or "W/O" in score or "RET" in score or "DEF" in score or "ABD" in score:
                    skipped += 1
                    continue

                date = int(row["tourney_date"])
                tournament = row["tourney_id"]
                number = int(row["match_num"])
                match_id = (tournament, number)
                if match_id in seen:
                    skipped += 1
                    continue
                seen.add(match_id)

                winner = row["winner_id"]
                loser = row["loser_id"]
                matches.append((date, tournament, number, winner, loser,
                                row["winner_name"], row["loser_name"]))

    #Put the tournament date first, then the event and match number.
    matches.sort()
    return matches, skipped


def main():
    matches, skipped = load_matches()
    ratings = {}
    names = {}

    for date, tournament, number, winner, loser, winner_name, loser_name in matches:
        if winner not in ratings:
            ratings[winner] = STARTING_ELO
        if loser not in ratings:
            ratings[loser] = STARTING_ELO

        winner_elo = ratings[winner]
        loser_elo = ratings[loser]
        expected = 1 / (1 + 10 ** ((loser_elo - winner_elo) / 400))

        #Less likely win (higher elo difference upset) moves more points between the players.
        change = K * (1 - expected)
        ratings[winner] = winner_elo + change
        ratings[loser] = loser_elo - change
        names[winner] = winner_name
        names[loser] = loser_name

    ranking = []
    for player in ratings:
        #Sort highest rating first and use names to break ties.
        ranking.append((-ratings[player], names[player]))
    ranking.sort()

    print("Matches used:", len(matches), "| Rows skipped:", skipped)
    print("Rank\tElo\tPlayer")
    rank = 1
    for rating, name in ranking:
        print(rank, round(-rating, 1), name, sep="\t")
        rank += 1


if __name__ == "__main__":
    main()
