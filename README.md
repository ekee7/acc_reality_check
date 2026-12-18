# ACC Reality Check
#### Group Members: Emma Kee (hvh6ng), Kylie Sharp (dhq4mr), Raffaella Alpaca (bet3at), and Sophie Li (aqy7vc)

### Project Question
Which ACC men's basketball teams are performing as well as their records suggest, and which teams have built their records by playing weaker opponents?

### Project Description
The beginning of every college basketball season can be difficult to evaluate. During November, most teams play their non-conference schedules, which include opponents of varying levels of competition. Some teams face strong opponents, while others schedule smaller programs that they are more likely to defeat.

By the middle of November, several ACC teams may have undefeated records, making them appear similar in the standings. However, a team with a 5–0 record against strong opponents is in a very different position from a team with a 5–0 record against weaker opponents.

This project aims to look beyond win-loss records by combining team ratings, game results, and player statistics to evaluate the strength of each team's performance.

### Project Objectives
Build a small data system that can distinguish between teams with strong records against competitive opponents and teams whose records may be influenced by weaker schedules.

The system will combine a public basketball ratings file with game results and box scores from ESPN's public API, store the collected and processed data in a SQLite database, and publish the results through a web API that others can access.

### What Our Pipeline Does
- **Extract:** Downloads the Bart Torvik CSV and retrieves every ESPN scoreboard date from November 1, 2026, through the most recent completed games. It then downloads the game summary for every finished game. Raw responses are saved locally and reused on subsequent runs.
- **Transform:** Processes the extracted data and records important decisions in a decision log.

  - **Team name matching:** Builds a name crosswalk connecting ESPN team names to their corresponding Bart Torvik names. An automatic first pass, such as lowercasing names and treating "State" and "St." as equivalent, should match most schools. Any remaining unmatched names are identified and corrected manually. Assertions verify that all 18 ACC schools are matched and that no two ESPN teams map to the same Torvik team.
  - **Game filtering:** Keeps only completed games and determines how to handle opponents that do not have a Bart Torvik rating.
  - **Date and time conversion:** Converts game start times from UTC to Eastern Time and uses the Eastern calendar date as the official game date.
  - **Game restructuring:** Reshapes the game data into one row per team per game. Each game appears twice, once from each team's perspective, with points for, points against, scoring margin, and whether the team played at home, away, or at a neutral site.
  - **Statistical calculations:** Splits made-and-attempted statistics into separate numeric columns and calculates estimated possessions for each team in each game.
  - **Player statistics:** Flattens individual player box scores into one row per player per game.

- **Load:** Creates SQLite tables with primary keys and loads the processed data using INSERT OR REPLACE. This ensures that rerunning the pipeline updates existing records instead of creating duplicates. The final notebook will demonstrate that running the load process twice leaves all database row counts unchanged.

### The Data We Are Working With

| File | Format | Description | Approximate Size |
|------|--------|-------------|-----------------|
| [Bart Torvik's Team Ratings](https://barttorvik.com/2027_team_results.csv) | CSV | Daily Division I basketball team ratings, including offensive and defensive efficiency, tempo, and strength of schedule. | ~365 rows |
| [ESPN Scoreboard API](https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?groups=2&dates=20261114&limit=200) | JSON API | Retrieves games played by ACC teams on a specific date, including game IDs, opponents, dates, and scores. | Varies by date |
| [ESPN Game Summary API](https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event=401920307) | JSON API | Retrieves the detailed box score for an individual game, including team and player statistics. | One game per request |

### Our Database: ```acc.db```
The database stores ratings for every Division I team, not just ACC teams, because evaluating the strength of ACC schedules requires ratings for their opponents as well.
| Table | One Row Per | Purpose |
|------|--------|-------------|
| ```teams``` | Team | Stores team information, including ESPN ID, ESPN name, Bart Torvik name, and ACC membership. |
| ```team_crosswalk``` | Source team name | Maps different ESPN and Bart Torvik team name spellings to the same team. |
| ```ratings``` | Team per snapshot date | Stores Bart Torvik ratings for each team on each date the data is downloaded. |
| ```games``` | Game | Stores the game date, UTC start time, home and away teams, final scores, and whether the game was played at a neutral site. |
| ```team_games``` | Team per game | Stores points for and against, scoring margin, box score totals, and estimated possessions from each team's perspective. |
| ```player_games``` | Player per game | Stores individual player statistics, including minutes, points, rebounds, assists, steals, blocks, and turnovers. |

### Dates We Pulled the Source URLs
- Torvik Dates:
  - November 23, 2026
  - November 30, 2026
  - December 2, 2026
  - December 5, 2026
  - December 7, 2026
  - December 9, 2026
- ESPN Dates: November 1–December 16, 2026

### How to Run the Project
1. Clone the GitHub repository to your computer.
2. Open the project notebook in Google Colab or Jupyter Notebook.
3. Make sure the data/raw/ folders and required CSV and JSON files are available.
4. Run the notebook cells in order to collect, clean, and transform the data.

### Live API Address With Its Routes
**Live Address:** https://sophieli0113.pythonanywhere.com

**Interactive Documentation:** https://sophieli0113.pythonanywhere.com/docs

The API is a FastAPI app (`api/main.py`) that reads only `acc.db`.

| Route | What it returns | Errors |
|---|---|---|
| `/teams` | All 18 ACC teams with record, efficiency margin, average opponent Barthag, and our label | — |
| `/teams/{team}` | One team's summary and its last five games | Unknown team → 404 |
| `/games?date=YYYY-MM-DD` | Every game on that Eastern date, with both teams and scores | Bad date format → 400 |
| `/matchup?a=...&b=...` | Both teams' current ratings, the favorite, and the efficiency margin gap | Unknown team → 404 |
| `/leaders?stat=...` | ACC players ranked by points, rebounds, assists, steals, or blocks per game | Any other stat → 400 |

**Example:** https://sophieli0113.pythonanywhere.com/teams/Virginia

**Presentation Link:** https://docs.google.com/presentation/d/1NHvzBKc2FOwkQU0Po9D2lFaRUpnnWgKFu3Ob8-JMous/edit?usp=sharing
**Presentation Video Link:** https://drive.google.com/file/d/1NaOgBuLCoFlbB1DminIsbZowKihRzamP/view?usp=sharing

---

### Reflection
**The Crosswalk** \
_Which names failed to match, how did you fix them, and what would have happened to your answers if one ACC school had gone unmatched?_

**Answer:** During the crosswalk part of the project, we noticed that ESPN and Torvik had different naming conventions for the teams, so we normalized both sets of names by lowercasing them, removing periods and hyphens, and treating "St." and "State" as the same word. This matched 160 of the 170 ESPN teams. We printed the failures, checked Torvik's exact spellings, and fixed the remaining nine by hand: Miami to Miami FL, American University to American, Texas A&M-Corpus Christi to Texas A&M Corpus Chris, Loyola Maryland to Loyola MD, Ole Miss to Mississippi, UConn to Connecticut, UAlbany to Albany, Long Island University to LIU, and SE Louisiana to Southeastern Louisiana. After manually correcting nine team names, we successfully matched 169 of the 170 ESPN teams.

Adams State was not available in Torvik, so we made the decision to keep the game results and flag it but did not impute the missing rating. If one of the ACC schools were unmatched, our analysis would be incomplete. This could result in excluding the school from comparisons or analyses that utilized ESPN or Torvik data, which thus would make the analysis incomplete. To ensure that we did not have any unmatched schools, we validated the 18 ACC schools before moving forward with the analysis.

**A Pipeline Decision** \
_Choose one decision, such as how you handled unrated opponents, how you estimated possessions, or how you assigned game dates. What else could you have done, and how might your results have changed?_

**Answer:** One important decision we made was converting ESPN's game start times from UTC to Eastern Time before assigning game dates. We could have simply extracted the date from the original timestamp, which would have been easier, but this would have incorrectly assigned 139 games to a different calendar date in our current dataset.

This would have affected several results, including our daily game results and potentially our analysis in Q6, since we needed to use ratings published before each game. A game played on November 14 would have been labeled November 15, so we could have matched it to a rating snapshot taken after the game, which already reflects the result and would make the favorite look more accurate than it really was. We decided that using Eastern Time was more appropriate because it better reflects when the games actually took place locally in the context of our analysis. This showed us how a small decision during data transformation can affect the reliability of later results.

**Trust** \
_If your pipeline ran automatically every morning for the rest of the season, what would break first, and how would you find out?_

**Answer:** We think the Torvik part would break first. Our Torvik snapshots are saved by hand every few days as torvik_YYYY-MM-DD.csv, so an automatic morning run would depend on someone remembering to add the file. Our notebook gets the snapshot date from the file name, so if someone forgets a day or names a file incorrectly, the notebook still runs but uses the wrong date, and we would not get an error. That would quietly affect Q6, because we use the date to pick the latest rating from before each game.

ESPN is less of a worry because our code already stops if the data comes back in a different format. We also ran into a real ESPN problem that an automatic run would hit. ESPN marked the Florida vs. Georgia Tech game as final before it posted the box score, so our download saved an empty file and kept using it on every rerun. We fixed this by skipping empty box scores, leaving those games out until the data is available, and not saving incomplete responses.

To catch the Torvik problem, we could add a check that the file names are in the right format and that the newest file is only a day or two old. We could also make the API show which snapshot date it is using, so it is easy to see if it falls behind.

**Our Numbers and Torvik's** \
_Describe a place where your own calculation and Torvik's rating told different stories. Which did you believe, and why?_

**Answer:** One difference we noticed was Louisville's offensive efficiency. Based on our calculations, Louisville scored 116.16 points per 100 possessions across 12 games, while Torvik's adjusted offensive efficiency was 121.98. Our number made Louisville look like a good offense, but Torvik's rating put it clearly higher. Although our calculation reflects how Louisville actually performed in the collected games, it does not account for the difficulty of its opponents. Our Q2 results also showed that Louisville had the strongest schedule among the ACC teams, with an average opponent Barthag of 0.6874, so it was scoring against strong defenses and our raw number understated how good the offense is. For this reason, we would rely more on Torvik's adjusted rating when comparing the overall strength of teams, since it adjusts for opponent quality and is built from every game each team has played, while our number covers only 12 games and uses an estimated possession count. However, our own calculation is still valuable because it shows what actually happened on the court. This helped us understand why looking at raw statistics alone can sometimes be misleading.

**Teamwork** \
_How did your team divide the work, and what would you change with another week?_

**Answer:** The team divided the work into several areas: data cleaning / transformation, SQL tables & Questions 1-2, SQLite tables Questions 3-5, Question 6 and API development. Kylie and Emma focused on data cleaning and transformation, Raffaella focused on SQLite tables, and Sophie focused on API development. In addition, we all collaborated on the presentation, README, and recording for our final presentation.

This split worked well because each person owned one part of the pipeline, but it also meant we had to understand each other's work. Several of our problems came from pieces that did not match, such as updated variable or column names that changed after one person updated a step. To better handle these situations, we all communicated about what we changed, updated, or added.

If we had one more week, we would focus on incorporating more data, such as Torvik snapshots, to improve the overall accuracy and reliability of our results. This would improve our results for Q6.

For future work, we could expand our dataset to other conferences or college sports teams.
