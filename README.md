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





## Screenshots

### Monte Carlo Match Predictions & EV+ Gold Odds
<img width="2558" height="1438" alt="Screenshot 2026-11-27 145107" src="https://github.com/user-attachments/assets/037d7f34-389e-44d3-937e-740e92bec60c" />

### Tactical Card Risk & Referee Impact
<img width="1262" height="1306" alt="Screenshot 2026-11-27 145203" src="https://github.com/user-attachments/assets/ad584ab6-dcdd-42a7-8435-816ed932fd44" />

### Goalscorer Modeling & Player Streaks
<img width="1236" height="1317" alt="Screenshot 2026-11-27 145212" src="https://github.com/user-attachments/assets/85141490-c017-4e46-9f1a-e058fcaed2c5" />

---

## Requirements

* **Python 3.10+** (3.11 or 3.12 recommended)
* Active internet connection to fetch live schedules, rosters, and boxscores

---

## Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/FrankLave1/QuantBetAI.git
   cd QuantBetAI
2. **(Recommended) Create and activate a virtual environment:**
   * **Windows (PowerShell):**
     ```powershell
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```
   * **Linux / macOS:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables (Optional):**
   * The app works out of the box **with no API key required** using public ESPN feeds.
   * For full-season historical splits across Serie A, Premier League, La Liga, Ligue 1, and Champions League, you can get a free API token from [Football-Data.org](https://www.football-data.org/client/register), copy the template file:
     ```bash
     cp .env.example .env
     ```
     and add your token to `.env`:
     ```env
     FOOTBALL_DATA_TOKEN=your_personal_token_here
     ```

---

## Usage

1. **Start the local server:**
   ```bash
   python -m uvicorn server:app --host 0.0.0.0 --port 8000
   ```
   *(or run `python server.py`)*

2. **Open the web interface:**
   * **On your computer:** open `http://localhost:8000`
   * **On your smartphone (same Wi-Fi network):** open `http://<YOUR-PC-LOCAL-IP>:8000`

3. **Caching & Rate-Limit Protection:**
   * On first launch, a local SQLite database (`quantbet.db`) is created automatically with built-in caching and a 65-second manual sync cooldown to prevent HTTP 429 rate limits.
   * Opening a match's **Cards / Scorers / Delays** tabs for the first time takes 2–3 seconds to fetch match boxscores; subsequent views load instantly from cache.

---

## Security & Privacy

* Never hardcode API keys into `server.py`. Always store them in your local `.env` file, which is excluded from version control via `.gitignore`.
* The local SQLite database (`quantbet.db`) is generated at runtime and ignored by Git.

## Disclaimer

This project is built strictly for educational, informational, and personal statistical analysis purposes. Mathematical models and simulations do not guarantee financial returns. Please gamble responsibly (18+).
