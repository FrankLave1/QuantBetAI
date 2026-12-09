# QuantBet AI — Football Analytics

A local, mobile-first web platform dedicated 100% to **Football statistical analysis**, combining a **10,000× Monte Carlo simulation engine**, **ClubElo** automatic team tiering, real **Opta/ESPN team boxscore projections**, **1X2 Fouls Committed** modeling, tactical head-to-head card risk with automatic referee weighting, anytime goalscorer modeling, and real player event streaks.

## Competitions Covered (14)

* **Domestic Leagues:** Serie A, Premier League, La Liga, Bundesliga, Ligue 1, **Süper Lig (Turkey)**
* **UEFA Competitions:** Champions League, Europa League
* **Domestic Cups:** Coppa Italia, Copa del Rey, FA Cup, Carabao Cup, DFB-Pokal, Coupe de France

## Key Features

* **ClubElo Auto-Tiering & Bayesian Smoothing:** fetches daily European ClubElo ratings (`api.clubelo.com`) to classify teams into *Big / Mid / Bottom* tiers automatically and prevent small-sample xG spikes.
* **Real Team Boxscore Projections & 1X2 Fouls Market:** pulls match-by-match team stats (Goals, Shots, Shots on Target, Saves, Fouls Committed, Offsides, Corners, Yellow Cards) directly from Opta/ESPN boxscores and computes **1X2 Fouls Committed** probabilities with EV+ odds checks.
* **10,000× Monte Carlo Simulation (Poisson):** calculates 1X2 probabilities, Over/Under 2.5, BTTS, top exact scorelines, combo markets (including *Multigol 1-4 Home + 1-4 Away*), and interactive **Golden Value (EV+)** checks against bookmaker odds.
* **Tactical Card Analysis & 3-Tier Referee Engine:** maps probable starters by pitch zone and direct matchup (e.g., Left-Back vs. Right-Winger), combining fouls committed/drawn, yellow card averages, and automatic referee strictness via **Sofascore (Playwright headless Chromium)**, **UEFA Official API**, **WorldFootball.net**, and a built-in 120+ European/Turkish referee archive.
* **Goalscorer Modeling:** evaluates offensive starters using recent form, shots on target volume, opponent defensive solidity, opposing goalkeeper save percentage, and automatic **Former Club ("Ex-Player")** detection.
* **Real Player Streaks & Delays:** computes consecutive match streaks without yellow cards, fouls, shots, or goals directly from match boxscores.

---

## Requirements

* **Python 3.10+** (3.11 or 3.12 recommended)
* Active internet connection to fetch live schedules, ClubElo ratings, rosters, and boxscores

---

## Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/FrankLave1/QuantBetAI.git
   cd QuantBetAI
   ```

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

3. **Install dependencies and headless Chromium (for Sofascore live data):**
   ```bash
   pip install -r requirements.txt
   python -m playwright install chromium
   ```
   *(If you skip the Playwright browser install, the app still works automatically via ESPN, UEFA Official API, ClubElo, and WorldFootball.net.)*

4. **Configure environment variables (Optional):**
   * The app works out of the box **with no API key required** using public ESPN feeds.
   * For full-season historical splits across the Top 5 European leagues and Champions League, you can get a free API token from [Football-Data.org](https://www.football-data.org/client/register), copy the template file:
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
   python server.py
   ```
   *(or run `python -m uvicorn server:app --host 0.0.0.0 --port 8000`)*

2. **Open the web interface:**
   * **On your computer:** open `http://localhost:8000`
   * **On your smartphone (same Wi-Fi network):** open `http://<YOUR-PC-LOCAL-IP>:8000`

3. **Caching & Rate-Limit Protection:**
   * On first launch, a local SQLite database (`quantbet.db`) is created automatically with built-in caching and a 65-second manual sync cooldown to prevent HTTP 429 rate limits.
   * Opening a match for the first time takes 2–3 seconds to fetch real Opta boxscores and referee stats; subsequent views load instantly from cache.

---

## Security & Privacy

* Never hardcode API keys into `server.py`. Always store them in your local `.env` file, which is excluded from version control via `.gitignore`.
* The local SQLite database (`quantbet.db`) is generated at runtime and ignored by Git.

## Disclaimer

This project is built strictly for educational, informational, and personal statistical analysis purposes. Mathematical models and simulations do not guarantee financial returns. Please gamble responsibly (18+).



## Screenshots

### Monte Carlo Match Predictions & EV+ Gold Odds
<img width="2558" height="1438" alt="Screenshot 2026-11-27 145107" src="https://github.com/user-attachments/assets/037d7f34-389e-44d3-937e-740e92bec60c" />

### Tactical Card Risk & Referee Impact
<img width="1262" height="1306" alt="Screenshot 2026-11-27 145203" src="https://github.com/user-attachments/assets/ad584ab6-dcdd-42a7-8435-816ed932fd44" />

### Goalscorer Modeling & Player Streaks
<img width="1236" height="1317" alt="Screenshot 2026-11-27 145212" src="https://github.com/user-attachments/assets/85141490-c017-4e46-9f1a-e058fcaed2c5" />

---
