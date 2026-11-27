# QuantBet AI

A local, mobile-first web platform for sports statistical analysis (**Football**, **NBA**, and **ATP Top 100 Tennis**) featuring a **10,000× Monte Carlo simulation engine**, tactical head-to-head card risk analysis, referee impact weighting, anytime goalscorer modeling, and real player event streaks/delays.

## Key Features

* **Football (Serie A, Premier League, La Liga, Ligue 1, Champions League, Europa League)**
  * **10,000× Monte Carlo Simulation (Poisson):** calculates 1X2 probabilities, Over/Under, BTTS (Both Teams To Score), top exact scorelines, and interactive **Golden Value (EV+)** checks against your bookmaker's odds.
  * **Home/Away Splits & Opponent Tiers:** filters real historical averages by opponent strength (*Top / Mid / Bottom* table tiers).
  * **Tactical Card Analysis & Referee Impact:** maps probable starters by pitch zone and direct matchup (e.g., Left-Back vs. Right-Winger, Defensive Midfielder vs. Attacking Midfielder), combining fouls committed, fouls drawn, yellow card averages, and referee strictness (with quick referee search and live recalculation).
  * **Goalscorer Analysis:** evaluates offensive starters using recent form, shots on target volume, opponent defensive solidity, opposing goalkeeper performance, and automatic **Former Club ("Ex-Player")** detection.
  * **Real Player Streaks & Delays:** computes consecutive match streaks without a specific event (yellow cards, fouls, shots, goals) directly from match boxscores.
* **NBA**
  * Live and upcoming schedule, team averages (PPG, RPG, APG, 3PM), 10,000× score/spread/Over-Under simulation, seasonal player leaders (Player Props), and injury reports.
* **ATP Top 100 Tennis**
  * Live/recent official ATP matches plus a head-to-head **10,000× Match Simulator** across **Hard, Clay, and Grass** surfaces using surface-specific Elo ratings and EV+ odds checks.

---

## Requirements

* **Python 3.10+** (3.11 or 3.12 recommended)
* Active internet connection to fetch live schedules, rosters, and boxscores

---

## Installation

1. **Clone the repository:**
   ```bash
   git clone [https://github.com/YOUR-USERNAME/QuantBet.git](https://github.com/YOUR-USERNAME/QuantBet.git)
   cd QuantBet