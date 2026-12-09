"""
ACC Reality Check API (DS2002 Capstone)

Reads only acc.db, which sits in the same folder as this file.

Routes:
    /teams                    all 18 ACC teams with record, efficiency margin,
                              average opponent Barthag, and our label
    /teams/{team}             one team's summary and its last five games
    /games?date=YYYY-MM-DD    every game on that Eastern date
    /matchup?a=...&b=...      both teams' current ratings and the favorite
    /leaders?stat=...         ACC players ranked by a per-game stat
"""

import os
import sqlite3
import statistics
from datetime import datetime

from fastapi import FastAPI, HTTPException

# Build the database path from this file's location,
# because PythonAnywhere does not start the app in our folder
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "acc.db")

app = FastAPI(
    title="ACC Reality Check API",
    description="Which ACC teams are as good as their records? Results from our DS2002 capstone database.",
    version="1.0",
)


# Runs a SQL query and returns the rows as a list of dictionaries
def query(sql, params=()):
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


# Finds the most recent Torvik snapshot (used for "current" ratings)
LATEST_SNAPSHOT = "(SELECT MAX(snapshot_date) FROM ratings)"


# Builds the summary for every ACC team, then adds our label
def get_team_summaries():
    teams = query(f"""
        SELECT
            s.espn_id,
            s.team,
            s.wins,
            s.losses,
            s.games_played,
            s.avg_opponent_barthag,
            s.unrated_opponents,
            ROUND(r.efficiency_margin, 2) AS efficiency_margin,
            ROUND(r.barthag, 4) AS barthag

        FROM (
            -- Record and opponent strength from our own games
            SELECT
                t.espn_id,
                t.espn_name AS team,
                SUM(CASE WHEN tg.margin > 0 THEN 1 ELSE 0 END) AS wins,
                SUM(CASE WHEN tg.margin < 0 THEN 1 ELSE 0 END) AS losses,
                COUNT(*) AS games_played,
                ROUND(AVG(opp_r.barthag), 4) AS avg_opponent_barthag,
                SUM(CASE WHEN opp_r.barthag IS NULL THEN 1 ELSE 0 END) AS unrated_opponents
            FROM team_games AS tg
            JOIN teams AS t ON tg.team_id = t.espn_id
            JOIN teams AS o ON tg.opponent_id = o.espn_id
            LEFT JOIN ratings AS opp_r
                ON opp_r.torvik_name = o.torvik_name
                AND opp_r.snapshot_date = {LATEST_SNAPSHOT}
            WHERE t.is_acc = 1
            GROUP BY t.espn_id, t.espn_name
        ) AS s

        -- Each team's own rating from the latest snapshot
        JOIN teams AS t ON s.espn_id = t.espn_id
        LEFT JOIN ratings AS r
            ON r.torvik_name = t.torvik_name
            AND r.snapshot_date = {LATEST_SNAPSHOT}

        ORDER BY efficiency_margin DESC
    """)

    # ACC medians, used as cutoffs for the labels
    median_opp = statistics.median(t["avg_opponent_barthag"] for t in teams)
    median_em = statistics.median(t["efficiency_margin"] for t in teams)

    for t in teams:
        win_pct = t["wins"] / t["games_played"]
        t["win_pct"] = round(win_pct, 3)

        # TODO: our team should agree on these labels and cutoffs
        if win_pct >= 0.75 and t["avg_opponent_barthag"] >= median_opp:
            t["label"] = "Proven: strong record against a tough schedule"
        elif win_pct >= 0.75:
            t["label"] = "Untested: strong record against a soft schedule"
        elif t["efficiency_margin"] >= median_em:
            t["label"] = "Better than their record"
        else:
            t["label"] = "Struggling"

    return teams


@app.get("/")
def home():
    return {
        "project": "ACC Reality Check",
        "routes": ["/teams", "/teams/{team}", "/games?date=YYYY-MM-DD",
                   "/matchup?a=...&b=...", "/leaders?stat=..."],
        "docs": "/docs",
    }


@app.get("/teams")
def all_teams():
    teams = get_team_summaries()
    for t in teams:
        del t["espn_id"]
    return teams


@app.get("/teams/{team}")
def one_team(team: str):
    # Finds the team by its ESPN name or Torvik name, ignoring capitalization
    matches = query(
        "SELECT espn_id FROM teams WHERE is_acc = 1 AND (lower(espn_name) = lower(?) OR lower(torvik_name) = lower(?))",
        (team, team),
    )
    if not matches:
        raise HTTPException(status_code=404, detail=f"No ACC team named '{team}'")

    espn_id = matches[0]["espn_id"]

    # Gets the team's summary (with its label) from the full list
    summary = [t for t in get_team_summaries() if t["espn_id"] == espn_id][0]
    del summary["espn_id"]

    # Gets the team's last five games
    last_five = query("""
        SELECT
            date(tg.game_date) AS game_date,
            o.espn_name AS opponent,
            tg.location,
            tg.points_for,
            tg.points_against,
            tg.margin
        FROM team_games AS tg
        JOIN teams AS o ON tg.opponent_id = o.espn_id
        WHERE tg.team_id = ?
        ORDER BY tg.game_date DESC
        LIMIT 5
    """, (espn_id,))

    summary["last_five_games"] = last_five
    return summary


@app.get("/games")
def games_on_date(date: str):
    # Checks the date looks like YYYY-MM-DD
    try:
        datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="date must look like YYYY-MM-DD, for example 2026-12-02")

    return query("""
        SELECT
            g.game_id,
            date(g.game_date) AS game_date,
            home.espn_name AS home_team,
            g.home_score,
            away.espn_name AS away_team,
            g.away_score,
            g.neutral_site
        FROM games AS g
        JOIN teams AS home ON g.home_id = home.espn_id
        JOIN teams AS away ON g.away_id = away.espn_id
        WHERE date(g.game_date) = ?
        ORDER BY g.start_utc
    """, (date,))


# Gets one team's rating from the latest snapshot (404 if not found)
def get_rating(team):
    rows = query(f"""
        SELECT
            t.espn_name AS team,
            r.snapshot_date,
            ROUND(r.barthag, 4) AS barthag,
            ROUND(r.adjoe, 2) AS adjoe,
            ROUND(r.adjde, 2) AS adjde,
            ROUND(r.efficiency_margin, 2) AS efficiency_margin
        FROM teams AS t
        JOIN ratings AS r ON r.torvik_name = t.torvik_name
        WHERE (lower(t.espn_name) = lower(?) OR lower(t.torvik_name) = lower(?))
          AND r.snapshot_date = {LATEST_SNAPSHOT}
    """, (team, team))

    if not rows:
        raise HTTPException(status_code=404, detail=f"No rated team named '{team}'")
    return rows[0]


@app.get("/matchup")
def matchup(a: str, b: str):
    team_a = get_rating(a)
    team_b = get_rating(b)

    # The team with the higher Barthag is the favorite
    if team_a["barthag"] > team_b["barthag"]:
        favorite = team_a["team"]
    elif team_b["barthag"] > team_a["barthag"]:
        favorite = team_b["team"]
    else:
        favorite = None

    return {
        "team_a": team_a,
        "team_b": team_b,
        "favorite": favorite,
        "efficiency_margin_gap": round(abs(team_a["efficiency_margin"] - team_b["efficiency_margin"]), 2),
    }


# Stats allowed in /leaders (a column name cannot use a ? placeholder,
# so only names from this list ever go into the SQL)
ALLOWED_STATS = {
    "points": "points",
    "rebounds": "rebounds",
    "assists": "assists",
    "steals": "steals",
    "blocks": "blocks",
}


@app.get("/leaders")
def leaders(stat: str, limit: int = 10):
    if stat not in ALLOWED_STATS:
        raise HTTPException(
            status_code=400,
            detail=f"stat must be one of: {', '.join(ALLOWED_STATS)}",
        )
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 100")

    column = ALLOWED_STATS[stat]

    rows = query(f"""
        SELECT
            pg.player_name,
            t.espn_name AS team,
            COUNT(*) AS games,
            ROUND(AVG(pg.{column}), 1) AS per_game
        FROM player_games AS pg
        JOIN teams AS t ON pg.team_id = t.espn_id
        WHERE t.is_acc = 1
        GROUP BY pg.player_id, pg.player_name, t.espn_name
        HAVING COUNT(*) >= 3
        ORDER BY per_game DESC
        LIMIT ?
    """, (limit,))

    return {"stat": stat, "leaders": rows}
