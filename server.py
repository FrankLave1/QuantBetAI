import re
import json
import time
import math
import sqlite3
import unicodedata
import requests
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.background import BackgroundScheduler

try:
    from curl_cffi import requests as cffi_requests
except ImportError:
    cffi_requests = None

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# --- TOKEN FOOTBALL-DATA.ORG ---
FOOTBALL_DATA_TOKEN = "INCOLLA_QUI_IL_TUO_TOKEN_FOOTBALL-DATA.ORG"  # https://www.football-data.org/client/register

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
}

FD_LEAGUES = {
    "SA": (135, "Serie A"),
    "PL": (39, "Premier League"),
    "PD": (140, "Liga"),
    "FL1": (61, "Ligue 1"),
    "CL": (2, "Champions"),
}

ESPN_SOCCER_SLUGS = {
    135: "ita.1",
    39: "eng.1",
    140: "esp.1",
    61: "fra.1",
    2: "uefa.champions",
    3: "uefa.europa",
}

# Media gialli di riferimento per competizione (baseline per calcolare l'impatto arbitrale)
LEAGUE_AVG_YELLOWS = {
    135: 4.35,  # Serie A
    39: 3.95,   # Premier League
    140: 4.75,  # Liga
    61: 3.90,   # Ligue 1
    2: 4.05,    # Champions League
    3: 4.45,    # Europa League
}

# Archivio di backup arbitri UEFA / Top 5 (usato se Sofascore non restituisce i dettagli)
REFEREE_DB = {
    "daniele orsato": {"overall": 4.65, "uefa": 4.35, "dom": 4.80},
    "maurizio mariani": {"overall": 4.75, "uefa": 4.40, "dom": 4.85},
    "davide massa": {"overall": 4.80, "uefa": 4.50, "dom": 4.95},
    "marco guida": {"overall": 4.55, "uefa": 4.30, "dom": 4.65},
    "daniele doveri": {"overall": 4.10, "uefa": 3.95, "dom": 4.15},
    "simone sozza": {"overall": 4.60, "uefa": 4.35, "dom": 4.70},
    "daniele chiffi": {"overall": 4.45, "uefa": 4.25, "dom": 4.55},
    "federico la penna": {"overall": 4.95, "uefa": 4.60, "dom": 5.05},
    "fabio maresca": {"overall": 5.15, "uefa": 4.80, "dom": 5.25},
    "gianluca aureliano": {"overall": 4.70, "uefa": 4.40, "dom": 4.75},
    "matteo marcenaro": {"overall": 4.85, "uefa": 4.50, "dom": 4.90},
    "clement turpin": {"overall": 3.70, "uefa": 3.85, "dom": 3.60},
    "francois letexier": {"overall": 4.15, "uefa": 4.25, "dom": 4.05},
    "benoit bastien": {"overall": 4.40, "uefa": 4.55, "dom": 4.30},
    "szymon marciniak": {"overall": 4.35, "uefa": 4.15, "dom": 4.50},
    "felix zwayer": {"overall": 4.75, "uefa": 4.65, "dom": 4.80},
    "daniel siebert": {"overall": 4.60, "uefa": 4.55, "dom": 4.65},
    "tobias stieler": {"overall": 4.25, "uefa": 4.30, "dom": 4.20},
    "harm osmers": {"overall": 4.30, "uefa": 4.35, "dom": 4.25},
    "michael oliver": {"overall": 3.85, "uefa": 4.10, "dom": 3.75},
    "anthony taylor": {"overall": 4.15, "uefa": 4.35, "dom": 4.05},
    "chris kavanagh": {"overall": 4.30, "uefa": 4.40, "dom": 4.25},
    "jesus gil manzano": {"overall": 5.20, "uefa": 4.70, "dom": 5.45},
    "jose maria sanchez martinez": {"overall": 5.35, "uefa": 4.80, "dom": 5.55},
    "alejandro hernandez": {"overall": 5.40, "uefa": 4.90, "dom": 5.60},
    "mateu lahoz": {"overall": 5.10, "uefa": 4.85, "dom": 5.20},
    "danny makkelie": {"overall": 3.95, "uefa": 4.15, "dom": 3.85},
    "serdar gozubuyuk": {"overall": 4.30, "uefa": 4.45, "dom": 4.20},
    "slavko vincic": {"overall": 4.35, "uefa": 4.20, "dom": 4.50},
    "istvan kovacs": {"overall": 5.15, "uefa": 5.05, "dom": 5.25},
    "joao pinheiro": {"overall": 4.85, "uefa": 4.65, "dom": 4.95},
    "glenn nyberg": {"overall": 3.65, "uefa": 3.75, "dom": 3.55},
    "irfan peljto": {"overall": 4.55, "uefa": 4.45, "dom": 4.65},
    "rade obrenovic": {"overall": 4.65, "uefa": 4.55, "dom": 4.75},
    "sandro schaerer": {"overall": 4.50, "uefa": 4.40, "dom": 4.60},
    "urs schnyder": {"overall": 4.45, "uefa": 4.35, "dom": 4.55},
    "espen eskas": {"overall": 3.90, "uefa": 4.05, "dom": 3.80},
    "georgios kominis": {"overall": 4.80, "uefa": 4.65, "dom": 4.90},
    "halil umut meler": {"overall": 4.90, "uefa": 4.70, "dom": 5.05},
    "lawrence visser": {"overall": 4.55, "uefa": 4.45, "dom": 4.60},
    "donatas rumsas": {"overall": 4.40, "uefa": 4.35, "dom": 4.45},
    "ivan kruzliak": {"overall": 4.70, "uefa": 4.60, "dom": 4.80},
    "andris treimanis": {"overall": 4.60, "uefa": 4.50, "dom": 4.70},
    "georgii kabakov": {"overall": 4.95, "uefa": 4.80, "dom": 5.10},
    "igor pajac": {"overall": 4.83, "uefa": 4.65, "dom": 4.90},
}

TEAM_ALIASES = {
    "barca": "barcelona", "psg": "paris saint germain", "man city": "manchester city",
    "man united": "manchester united", "man utd": "manchester united", "spurs": "tottenham",
    "wolves": "wolverhampton", "inter": "internazionale", "milan": "ac milan",
    "atleti": "atletico madrid", "bilbao": "athletic club", "gladbach": "monchengladbach",
    "leverkusen": "bayer leverkusen", "bayern": "bayern munich", "dortmund": "borussia dortmund",
    "rb leipzig": "rb leipzig", "leipzig": "rb leipzig", "frankfurt": "eintracht frankfurt",
    "c palace": "crystal palace", "nottm forest": "nottingham forest", "real sociedad": "real sociedad",
    "betis": "real betis", "marseille": "olympique marseille", "lyon": "olympique lyonnais",
    # Extra-Top 5 Champions / Europa League
    "shakhtar": "shakhtar donetsk", "shakthar": "shakhtar donetsk", "shaktar": "shakhtar donetsk",
    "shakhtar donetsk": "shakhtar donetsk",
    "slavia praha": "slavia prague", "sparta praha": "sparta prague",
    "viktoria plzen": "viktoria plzen", "plzen": "viktoria plzen",
    "crvena zvezda": "red star belgrade", "red star": "red star belgrade",
    "sl bratislava": "slovan bratislava", "slovan bratislava": "slovan bratislava",
    "kobenhavn": "copenhagen", "fc copenhagen": "copenhagen",
    "bodo glimt": "bodo glimt", "sporting cp": "sporting", "sporting": "sporting",
    "psv": "psv eindhoven", "az": "az alkmaar", "club brugge": "club brugge",
    "union sg": "union saint gilloise", "usg": "union saint gilloise", "olympiakos": "olympiacos",
    "gnk dinamo": "dinamo zagreb", "dinamo zagreb": "dinamo zagreb",
    "rb salzburg": "rb salzburg", "salzburg": "rb salzburg",
    "sturm graz": "sturm graz", "young boys": "young boys",
    "qarabag": "qarabag", "galatasaray": "galatasaray", "fenerbahce": "fenerbahce",
    "besiktas": "besiktas", "benfica": "benfica", "porto": "porto", "braga": "braga",
    "feyenoord": "feyenoord", "ajax": "ajax", "twente": "twente",
    "celtic": "celtic", "rangers": "rangers", "paok": "paok", "panathinaikos": "panathinaikos",
    "ferencvaros": "ferencvaros", "ludogorets": "ludogorets", "fcsb": "fcsb",
    "malmo": "malmo", "elfsborg": "elfsborg", "midtjylland": "midtjylland",
    "anderlecht": "anderlecht", "gent": "gent", "genk": "genk",
    "maccabi tel aviv": "maccabi tel aviv", "rfs": "rigas fs",
    "pafos": "pafos", "kairat": "kairat almaty", "lech poznan": "lech poznan",
    "levski sofia": "levski sofia", "sabah": "sabah", "ararat armenia": "ararat armenia",
}

GENERIC_WORDS = {
    "united", "city", "real", "sporting", "dynamo", "dinamo", "athletic", "atletico",
    "inter", "olympique", "saint", "royal", "racing", "union", "club", "sport", "football",
}

ZONE_LABELS = {
    "DEF_L": "Terzino SX", "DEF_R": "Terzino DX", "DEF_C": "Centrale Dif.",
    "MID_D": "Mediano", "MID_L": "Mezzala SX", "MID_R": "Mezzala DX",
    "MID_A": "Trequartista", "MID_C": "Centrocampista",
    "ATT_L": "Ala SX", "ATT_R": "Ala DX", "ATT_C": "Punta Centrale",
}

MATCHUP_PRIORITY = {
    "DEF_L": ["ATT_R", "MID_R", "ATT_C", "MID_A", "ATT_L"],
    "DEF_R": ["ATT_L", "MID_L", "ATT_C", "MID_A", "ATT_R"],
    "DEF_C": ["ATT_C", "MID_A", "ATT_L", "ATT_R", "MID_C"],
    "MID_D": ["MID_A", "ATT_C", "MID_C", "MID_R", "MID_L"],
    "MID_L": ["MID_R", "MID_D", "ATT_R", "MID_C", "DEF_R"],
    "MID_R": ["MID_L", "MID_D", "ATT_L", "MID_C", "DEF_L"],
    "MID_A": ["MID_D", "DEF_C", "MID_C", "MID_L", "MID_R"],
    "MID_C": ["MID_C", "MID_D", "MID_A", "MID_L", "MID_R"],
    "ATT_L": ["DEF_R", "MID_R", "DEF_C", "MID_D"],
    "ATT_R": ["DEF_L", "MID_L", "DEF_C", "MID_D"],
    "ATT_C": ["DEF_C", "MID_D", "DEF_L", "DEF_R"],
}

ATP_TOP_PLAYERS = [
    {"name": "Jannik Sinner", "rank": 1, "style": "ALL-COURT", "elo_hard": 2230, "elo_clay": 2090, "elo_grass": 2110, "ace": 8.6, "df": 1.8, "brk": 2.95},
    {"name": "Carlos Alcaraz", "rank": 2, "style": "ALL-COURT", "elo_hard": 2145, "elo_clay": 2220, "elo_grass": 2190, "ace": 6.4, "df": 2.4, "brk": 3.15},
    {"name": "Alexander Zverev", "rank": 3, "style": "ATTACCANTE", "elo_hard": 2125, "elo_clay": 2110, "elo_grass": 2010, "ace": 10.2, "df": 2.1, "brk": 2.35},
    {"name": "Taylor Fritz", "rank": 4, "style": "BIG SERVER", "elo_hard": 2065, "elo_clay": 1950, "elo_grass": 2040, "ace": 11.4, "df": 2.0, "brk": 2.05},
    {"name": "Novak Djokovic", "rank": 5, "style": "CONTRATTACCANTE", "elo_hard": 2115, "elo_clay": 2085, "elo_grass": 2130, "ace": 7.8, "df": 2.2, "brk": 2.85},
    {"name": "Daniil Medvedev", "rank": 6, "style": "CONTRATTACCANTE", "elo_hard": 2080, "elo_clay": 1930, "elo_grass": 1990, "ace": 8.9, "df": 3.4, "brk": 2.65},
    {"name": "Jack Draper", "rank": 7, "style": "MANCINO", "elo_hard": 2040, "elo_clay": 1940, "elo_grass": 2035, "ace": 9.8, "df": 2.9, "brk": 2.40},
    {"name": "Alex de Minaur", "rank": 8, "style": "CONTRATTACCANTE", "elo_hard": 2035, "elo_clay": 1945, "elo_grass": 2010, "ace": 5.2, "df": 2.3, "brk": 2.90},
    {"name": "Ben Shelton", "rank": 9, "style": "BIG SERVER", "elo_hard": 2020, "elo_clay": 1880, "elo_grass": 1975, "ace": 12.1, "df": 3.5, "brk": 1.85},
    {"name": "Lorenzo Musetti", "rank": 10, "style": "ALL-COURT", "elo_hard": 1955, "elo_clay": 2055, "elo_grass": 2020, "ace": 5.8, "df": 2.1, "brk": 2.55},
    {"name": "Casper Ruud", "rank": 11, "style": "ATTACCANTE", "elo_hard": 1960, "elo_clay": 2080, "elo_grass": 1850, "ace": 6.9, "df": 2.2, "brk": 2.45},
    {"name": "Andrey Rublev", "rank": 12, "style": "ATTACCANTE", "elo_hard": 2005, "elo_clay": 1985, "elo_grass": 1930, "ace": 8.3, "df": 2.5, "brk": 2.30},
    {"name": "Holger Rune", "rank": 13, "style": "ATTACCANTE", "elo_hard": 1990, "elo_clay": 2015, "elo_grass": 1950, "ace": 7.5, "df": 3.1, "brk": 2.50},
    {"name": "Arthur Fils", "rank": 14, "style": "ATTACCANTE", "elo_hard": 1980, "elo_clay": 1995, "elo_grass": 1940, "ace": 7.4, "df": 2.8, "brk": 2.35},
    {"name": "Tommy Paul", "rank": 15, "style": "ALL-COURT", "elo_hard": 2000, "elo_clay": 1965, "elo_grass": 2015, "ace": 6.8, "df": 2.0, "brk": 2.60},
    {"name": "Stefanos Tsitsipas", "rank": 16, "style": "ATTACCANTE", "elo_hard": 1965, "elo_clay": 2060, "elo_grass": 1920, "ace": 8.1, "df": 2.4, "brk": 2.25},
    {"name": "Matteo Berrettini", "rank": 18, "style": "BIG SERVER", "elo_hard": 1970, "elo_clay": 1980, "elo_grass": 2050, "ace": 11.8, "df": 1.9, "brk": 1.95},
    {"name": "Flavio Cobolli", "rank": 22, "style": "ALL-COURT", "elo_hard": 1935, "elo_clay": 1955, "elo_grass": 1900, "ace": 6.2, "df": 2.7, "brk": 2.40},
    {"name": "Jakub Mensik", "rank": 24, "style": "BIG SERVER", "elo_hard": 1965, "elo_clay": 1910, "elo_grass": 1930, "ace": 11.2, "df": 3.0, "brk": 2.10},
    {"name": "Joao Fonseca", "rank": 26, "style": "ATTACCANTE", "elo_hard": 1955, "elo_clay": 1985, "elo_grass": 1905, "ace": 8.5, "df": 2.6, "brk": 2.45},
]

LAST_SYNC_TS = 0
SYNC_COOLDOWN = 65


# --- 1. DATABASE & HELPERS ---
def init_db():
    conn = sqlite3.connect("quantbet.db")
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS v2_football_history (
            fixture_id TEXT PRIMARY KEY,
            league_id INTEGER,
            date TEXT,
            home_team TEXT,
            away_team TEXT,
            home_goals INTEGER,
            away_goals INTEGER
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS v2_football_upcoming (
            fixture_id TEXT PRIMARY KEY,
            league_id INTEGER,
            league_name TEXT,
            date TEXT,
            home_team TEXT,
            away_team TEXT,
            status TEXT,
            home_id INTEGER DEFAULT 0,
            away_id INTEGER DEFAULT 0,
            espn_event_id TEXT DEFAULT '',
            espn_home_id TEXT DEFAULT '',
            espn_away_id TEXT DEFAULT '',
            referee_name TEXT DEFAULT ''
        )
    """)
    cols = [r[1] for r in c.execute("PRAGMA table_info(v2_football_upcoming)").fetchall()]
    for col_name in ("espn_event_id", "espn_home_id", "espn_away_id", "referee_name"):
        if col_name not in cols:
            c.execute(f"ALTER TABLE v2_football_upcoming ADD COLUMN {col_name} TEXT DEFAULT ''")

    c.execute("""
        CREATE TABLE IF NOT EXISTS v2_cache (
            cache_key TEXT PRIMARY KEY,
            updated_at REAL,
            payload TEXT
        )
    """)
    conn.commit()
    conn.close()


def cache_get(key: str, ttl_sec: int):
    conn = sqlite3.connect("quantbet.db")
    row = conn.execute("SELECT updated_at, payload FROM v2_cache WHERE cache_key = ?", (key,)).fetchone()
    conn.close()
    if row and (time.time() - row[0]) < ttl_sec:
        try:
            return json.loads(row[1])
        except Exception:
            return None
    return None


def cache_set(key: str, data):
    conn = sqlite3.connect("quantbet.db")
    conn.execute(
        "INSERT OR REPLACE INTO v2_cache (cache_key, updated_at, payload) VALUES (?, ?, ?)",
        (key, time.time(), json.dumps(data)),
    )
    conn.commit()
    conn.close()


def _to_float(val) -> float:
    try:
        return float(val)
    except Exception:
        return 0.0


SOFA_IMPERSONATE = "chrome"
SOFA_COOKIES = {}
SOFA_BLOCKED_UNTIL = 0

def sofascore_get(path: str, timeout: int = 8):
    """Interroga api.sofascore.com con circuit-breaker: se Cloudflare blocca (403), evita lag per 30 minuti."""
    global SOFA_IMPERSONATE, SOFA_COOKIES, SOFA_BLOCKED_UNTIL
    if cffi_requests is None or time.time() < SOFA_BLOCKED_UNTIL:
        return None

    url = f"https://api.sofascore.com/api/v1{path}"
    clean_headers = {
        "Accept": "*/*",
        "Accept-Language": "it-IT,it;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": "https://www.sofascore.com/",
        "Origin": "https://www.sofascore.com",
    }
    try:
        r = cffi_requests.get(url, impersonate=SOFA_IMPERSONATE, headers=clean_headers, cookies=SOFA_COOKIES or None, timeout=timeout)
        if r.status_code == 200:
            return r.json()
        if r.status_code == 404:
            return None
        if r.status_code == 403:
            SOFA_BLOCKED_UNTIL = time.time() + 1800
            print("[Sofascore] Bloccato da Cloudflare (HTTP 403): messo in pausa 30 min per evitare rallentamenti.")
    except Exception as e:
        print(f"[Sofascore] Errore {path}: {e}")
    return None


def norm_text(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii").lower()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    if s in TEAM_ALIASES:
        return TEAM_ALIASES[s]
    s = re.sub(r"\b(fc|ac|as|us|ss|sc|cf|afc|ssc|fk|sk|nk|gnk|bk|ik|sv|vfb|vfl|tsg|pfc|calcio|club|de|del|la|le)\b", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return TEAM_ALIASES.get(s, s)


def teams_match(name_a: str, name_b: str) -> bool:
    a, b = norm_text(name_a), norm_text(name_b)
    if not a or not b:
        return False
    if a == b or a in b or b in a:
        return True
    wa = [w for w in a.split() if len(w) >= 4 and w not in GENERIC_WORDS]
    wb = set(b.split())
    return any(w in wb for w in wa)


def map_role(pos: str) -> str:
    p = (pos or "").lower()
    if any(k in p for k in ("goal", "keeper", "portier")) or p in ("g", "gk", "p"):
        return "P"
    if any(k in p for k in ("def", "back", "terzin")) or p in ("d", "cb", "lb", "rb", "lwb", "rwb"):
        return "D"
    if any(k in p for k in ("mid", "centr", "med")) or p in ("m", "c", "cm", "dm", "cdm", "am", "cam", "lm", "rm"):
        return "C"
    return "A"


def infer_zone_from_raw(pos_raw: str, role: str):
    p = (pos_raw or "").lower()
    if role == "D":
        if any(k in p for k in ("left back", "left-back", "left wing", "lwb", "lb")):
            return "DEF_L"
        if any(k in p for k in ("right back", "right-back", "right wing", "rwb", "rb")):
            return "DEF_R"
        if any(k in p for k in ("center", "centre", "central", "cb")):
            return "DEF_C"
    elif role == "C":
        if any(k in p for k in ("defensive", "holding", "cdm", "dm")):
            return "MID_D"
        if any(k in p for k in ("attacking", "cam", "am")):
            return "MID_A"
        if any(k in p for k in ("left", "lm")):
            return "MID_L"
        if any(k in p for k in ("right", "rm")):
            return "MID_R"
    elif role == "A":
        if any(k in p for k in ("left", "lw")):
            return "ATT_L"
        if any(k in p for k in ("right", "rw")):
            return "ATT_R"
        if any(k in p for k in ("striker", "center", "centre", "cf", "st")):
            return "ATT_C"
    return None


# --- 2. SYNC CALCIO (ANTI-429 + ID DIRETTI EUROPA LEAGUE + ARBITRO FD) ---
def sync_football_data(force: bool = False):
    global LAST_SYNC_TS
    now_ts = time.time()
    if not force and (now_ts - LAST_SYNC_TS) < SYNC_COOLDOWN:
        return {"skipped": True, "wait": int(SYNC_COOLDOWN - (now_ts - LAST_SYNC_TS))}

    LAST_SYNC_TS = now_ts
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Avvio sync Calcio...")
    conn = sqlite3.connect("quantbet.db")
    c = conn.cursor()

    now_utc = datetime.now(timezone.utc)
    limit_utc = now_utc + timedelta(days=10)
    tot_hist, tot_up = 0, 0

    has_token = FOOTBALL_DATA_TOKEN and "INCOLLA_QUI" not in FOOTBALL_DATA_TOKEN
    if has_token:
        fd_headers = {"X-Auth-Token": FOOTBALL_DATA_TOKEN}
        for code, (league_id, league_name) in FD_LEAGUES.items():
            try:
                r = requests.get(
                    f"https://api.football-data.org/v4/competitions/{code}/matches",
                    headers=fd_headers,
                    timeout=12,
                )
                if r.status_code == 429:
                    print(f"[!] Rate limit 429 su {code}: mantengo i dati salvati.")
                    continue
                if r.status_code != 200:
                    print(f"[!] Errore FD {code}: HTTP {r.status_code}")
                    continue

                c.execute("DELETE FROM v2_football_upcoming WHERE league_id = ?", (league_id,))
                for m in r.json().get("matches", []):
                    st = m.get("status")
                    ht, at = m.get("homeTeam", {}), m.get("awayTeam", {})
                    h_name = ht.get("shortName") or ht.get("name")
                    a_name = at.get("shortName") or at.get("name")
                    if not h_name or not a_name:
                        continue

                    if st == "FINISHED":
                        hg, ag = m["score"]["fullTime"]["home"], m["score"]["fullTime"]["away"]
                        if hg is not None and ag is not None:
                            c.execute(
                                "INSERT OR IGNORE INTO v2_football_history VALUES (?, ?, ?, ?, ?, ?, ?)",
                                (str(m["id"]), league_id, m["utcDate"], h_name, a_name, int(hg), int(ag)),
                            )
                            tot_hist += 1
                    elif st in ("SCHEDULED", "TIMED", "IN_PLAY", "PAUSED"):
                        md = datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00"))
                        if md <= limit_utc:
                            lbl = "LIVE" if st in ("IN_PLAY", "PAUSED") else md.astimezone().strftime("%d/%m %H:%M")
                            ref_name = ""
                            for rf in (m.get("referees") or []):
                                if rf.get("type") == "REFEREE" and rf.get("name"):
                                    ref_name = rf["name"]
                                    break
                            c.execute(
                                """
                                INSERT OR REPLACE INTO v2_football_upcoming
                                (fixture_id, league_id, league_name, date, home_team, away_team, status, home_id, away_id, espn_event_id, espn_home_id, espn_away_id, referee_name)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '', '', '', ?)
                                """,
                                (str(m["id"]), league_id, league_name, m["utcDate"], h_name, a_name, lbl, int(ht.get("id") or 0), int(at.get("id") or 0), ref_name),
                            )
                            tot_up += 1
            except Exception as e:
                print(f"[!] Errore sync {code}: {e}")

    # Europa League via ESPN (salva ID squadre e ID evento ESPN esatti)
    try:
        r_uel = requests.get("https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.europa/scoreboard", headers=HEADERS, timeout=10)
        if r_uel.status_code == 200:
            c.execute("DELETE FROM v2_football_upcoming WHERE league_id = 3")
            for ev in r_uel.json().get("events", []):
                comp = ev["competitions"][0]
                home = next(t for t in comp["competitors"] if t["homeAway"] == "home")
                away = next(t for t in comp["competitors"] if t["homeAway"] == "away")
                h_nm = home["team"].get("shortDisplayName") or home["team"].get("displayName", "Home")
                a_nm = away["team"].get("shortDisplayName") or away["team"].get("displayName", "Away")
                if comp["status"]["type"]["state"] == "post":
                    c.execute(
                        "INSERT OR IGNORE INTO v2_football_history VALUES (?, 3, ?, ?, ?, ?, ?)",
                        (str(ev["id"]), ev["date"], h_nm, a_nm, int(_to_float(home.get("score"))), int(_to_float(away.get("score")))),
                    )
                    tot_hist += 1
                    continue
                md = datetime.fromisoformat(ev["date"].replace("Z", "+00:00"))
                lbl = "LIVE" if comp["status"]["type"]["state"] == "in" else md.astimezone().strftime("%d/%m %H:%M")
                c.execute(
                    """
                    INSERT OR REPLACE INTO v2_football_upcoming
                    (fixture_id, league_id, league_name, date, home_team, away_team, status, home_id, away_id, espn_event_id, espn_home_id, espn_away_id, referee_name)
                    VALUES (?, 3, 'Europa League', ?, ?, ?, ?, 0, 0, ?, ?, ?, '')
                    """,
                    (str(ev["id"]), ev["date"], h_nm, a_nm, lbl, str(ev["id"]), str(home["team"].get("id") or ""), str(away["team"].get("id") or "")),
                )
                tot_up += 1
    except Exception as e:
        print(f"[!] Errore Europa League sync: {e}")

    conn.commit()
    conn.close()
    if tot_up > 0:
        cache_set("last_football_sync_ok", {"ts": time.time(), "upcoming": tot_up})
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Sync Calcio OK: {tot_hist} storiche, {tot_up} in programma.")
    return {"skipped": False, "history": tot_hist, "upcoming": tot_up}


# --- 3. STATISTICHE REALI SQUADRE ---
def compute_league_tiers(conn):
    rows = conn.execute("SELECT league_id, home_team, away_team, home_goals, away_goals FROM v2_football_history").fetchall()
    pts = {}
    for lid, h, a, hg, ag in rows:
        pts.setdefault(lid, {})
        pts[lid].setdefault(h, 0)
        pts[lid].setdefault(a, 0)
        if hg > ag:
            pts[lid][h] += 3
        elif hg < ag:
            pts[lid][a] += 3
        else:
            pts[lid][h] += 1
            pts[lid][a] += 1

    tiers = {}
    for lid, table in pts.items():
        ranked = sorted(table.items(), key=lambda x: x[1], reverse=True)
        n = max(len(ranked), 1)
        for idx, (team, _) in enumerate(ranked):
            ratio = idx / n
            tiers[team] = "Big" if ratio < 0.30 else ("Medie" if ratio < 0.70 else "Piccole")
    return tiers


def get_venue_splits(conn, team: str, venue: str, tiers: dict):
    if venue == "home":
        rows = conn.execute(
            "SELECT away_team, home_goals, away_goals FROM v2_football_history WHERE home_team = ?", (team,)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT home_team, away_goals, home_goals FROM v2_football_history WHERE away_team = ?", (team,)
        ).fetchall()

    buckets = {"Tutte": [], "Big": [], "Medie": [], "Piccole": []}
    for opp, gf, ga in rows:
        t = tiers.get(opp, "Medie")
        buckets["Tutte"].append((gf, ga))
        buckets[t].append((gf, ga))

    def summarize(lst, is_home):
        if not lst:
            return {"gf": 1.50 if is_home else 1.15, "ga": 1.10 if is_home else 1.45, "n": 0}
        gf = round(sum(x[0] for x in lst) / len(lst), 2)
        ga = round(sum(x[1] for x in lst) / len(lst), 2)
        return {"gf": gf, "ga": ga, "n": len(lst)}

    is_h = venue == "home"
    return {k: summarize(v, is_h) for k, v in buckets.items()}


# --- 4. SOFASCORE: EVENTO, ARBITRO (MEDIA GENERALE + COMPETIZIONE), STATS GIOCATORI & EX ---
def find_sofascore_event(match_date_iso: str, home_name: str, away_name: str):
    """Trova il match su Sofascore (calendario leggero + fallback ricerca diretta)."""
    try:
        dt = datetime.fromisoformat(match_date_iso.replace("Z", "+00:00"))
        dates_to_check = list(dict.fromkeys([dt.astimezone().strftime("%Y-%m-%d"), dt.strftime("%Y-%m-%d")]))
    except Exception:
        dates_to_check = [datetime.now().strftime("%Y-%m-%d")]

    for d_str in dates_to_check:
        ck = f"sofa_sched_v8_{d_str}"
        events = cache_get(ck, 7200)
        if events is None:
            data = sofascore_get(f"/sport/football/scheduled-events/{d_str}", timeout=12)
            raw_evs = (data or {}).get("events") or []
            events = [
                {
                    "event_id": ev.get("id"),
                    "h_name": (ev.get("homeTeam") or {}).get("name", ""),
                    "h_short": (ev.get("homeTeam") or {}).get("shortName", ""),
                    "home_id": (ev.get("homeTeam") or {}).get("id"),
                    "a_name": (ev.get("awayTeam") or {}).get("name", ""),
                    "a_short": (ev.get("awayTeam") or {}).get("shortName", ""),
                    "away_id": (ev.get("awayTeam") or {}).get("id"),
                    "ut_id": ((ev.get("tournament") or {}).get("uniqueTournament") or {}).get("id"),
                    "season_id": (ev.get("season") or {}).get("id"),
                    "tournament_name": (ev.get("tournament") or {}).get("name", ""),
                }
                for ev in raw_evs
            ]
            if events:
                cache_set(ck, events)

        for ev in (events or []):
            if (teams_match(home_name, ev["h_name"]) or teams_match(home_name, ev["h_short"])) and (
                teams_match(away_name, ev["a_name"]) or teams_match(away_name, ev["a_short"])
            ):
                print(f"[Sofascore] Match trovato: {ev['h_name']} vs {ev['a_name']} (ID {ev['event_id']})")
                return ev

    # Fallback: ricerca diretta se non trovato nel calendario del giorno
    sr = sofascore_get(f"/search/all?q={requests.utils.quote(home_name + ' ' + away_name)}", timeout=8)
    for res in ((sr or {}).get("results") or []):
        if res.get("type") == "event":
            ev = res.get("entity") or {}
            ht, at = ev.get("homeTeam") or {}, ev.get("awayTeam") or {}
            if teams_match(home_name, ht.get("name", "")) and teams_match(away_name, at.get("name", "")):
                return {
                    "event_id": ev.get("id"),
                    "home_id": ht.get("id"),
                    "away_id": at.get("id"),
                    "ut_id": ((ev.get("tournament") or {}).get("uniqueTournament") or {}).get("id"),
                    "season_id": (ev.get("season") or {}).get("id"),
                    "tournament_name": (ev.get("tournament") or {}).get("name", ""),
                }

    print(f"[Sofascore] Match non trovato: {home_name} vs {away_name}")
    return None


def _count_event_yellows_sofa(ev_id: int):
    """Conta i gialli reali estratti da una partita arbitrata su Sofascore (/incidents)."""
    data = sofascore_get(f"/event/{ev_id}/incidents", timeout=6)
    if not data:
        return None
    yc = 0
    for inc in (data.get("incidents") or []):
        if inc.get("incidentType") == "card" and inc.get("incidentClass") in ("yellow", "yellowRed"):
            yc += 1
    return yc

def find_referee_from_open_apis(fixture_id: str, league_id: int, dt_iso: str, home_name: str, away_name: str, espn_event_id: str):
    """Cerca l'arbitro ufficiale su API senza blocchi Cloudflare (Football-Data singolo match + ESPN)."""
    ck = f"open_ref_v9_{fixture_id}"
    cached = cache_get(ck, 7200)
    if cached is not None:
        return cached.get("name", "")

    ref_name = ""

    # 1) Football-Data.org singolo match (spesso ha l'arbitro anche se la lista generale non lo include)
    if league_id != 3 and FOOTBALL_DATA_TOKEN and "INCOLLA_QUI" not in FOOTBALL_DATA_TOKEN:
        try:
            r = requests.get(
                f"https://api.football-data.org/v4/matches/{fixture_id}",
                headers={"X-Auth-Token": FOOTBALL_DATA_TOKEN},
                timeout=7,
            )
            if r.status_code == 200:
                for rf in (r.json().get("referees") or []):
                    if rf.get("type") == "REFEREE" and rf.get("name"):
                        ref_name = rf["name"]
                        break
        except Exception:
            pass

    # 2) ESPN scoreboard + summary (copre anche Europa League e tutte le altre leghe)
    if not ref_name:
        slug = ESPN_SOCCER_SLUGS.get(league_id, "uefa.europa")
        ev_id = espn_event_id
        if not ev_id and dt_iso:
            try:
                d_str = datetime.fromisoformat(dt_iso.replace("Z", "+00:00")).strftime("%Y%m%d")
                rs = requests.get(
                    f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={d_str}",
                    headers=HEADERS,
                    timeout=7,
                )
                if rs.status_code == 200:
                    for ev in (rs.json().get("events") or []):
                        comps = (ev.get("competitions") or [{}])[0].get("competitors") or []
                        names = [c.get("team", {}).get("displayName", "") + " " + c.get("team", {}).get("shortDisplayName", "") for c in comps]
                        joined = " | ".join(names)
                        if teams_match(home_name, joined) and teams_match(away_name, joined):
                            ev_id = str(ev.get("id") or "")
                            break
            except Exception:
                pass

        if ev_id:
            try:
                r = requests.get(
                    f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/summary",
                    params={"event": ev_id},
                    headers=HEADERS,
                    timeout=7,
                )
                if r.status_code == 200:
                    offs = (r.json().get("gameInfo") or {}).get("officials") or []
                    if offs and offs[0].get("displayName"):
                        ref_name = offs[0]["displayName"]
            except Exception:
                pass

    cache_set(ck, {"name": ref_name})
    return ref_name


def get_referee_profile(league_id: int, league_name: str, sofa_ev: dict, fd_ref_name: str, espn_event_id: str):
    """Recupera arbitro, media gialli generale e media gialli reale nella competizione da Sofascore."""
    base_avg = LEAGUE_AVG_YELLOWS.get(league_id, 4.30)
    ref_name = (fd_ref_name or "").strip()
    ref_id = None
    overall_avg = None
    comp_avg = None
    overall_games = 0
    comp_games = 0
    source = "Media Competizione"

    # 1) Sofascore evento -> dati arbitro + media generale
    if sofa_ev and sofa_ev.get("event_id"):
        ck_ev = f"sofa_ev_detail_v8_{sofa_ev['event_id']}"
        ev_data = cache_get(ck_ev, 7200)
        if ev_data is None:
            ev_data = sofascore_get(f"/event/{sofa_ev['event_id']}", timeout=8)
            if ev_data:
                cache_set(ck_ev, ev_data)

        ref = (ev_data or {}).get("event", {}).get("referee") or {}
        if ref.get("name"):
            ref_name = ref["name"]
            ref_id = ref.get("id")
            g = int(ref.get("games") or 0)
            yc = int(ref.get("yellowCards") or 0)

            if g == 0 and ref_id:
                rdata = sofascore_get(f"/referee/{ref_id}", timeout=6)
                robj = (rdata or {}).get("referee") or {}
                g = int(robj.get("games") or 0)
                yc = int(robj.get("yellowCards") or 0)

            if g > 0:
                overall_avg = round(yc / g, 2)
                overall_games = g
                source = "Sofascore Live"
            print(f"[Sofascore] Arbitro: {ref_name} | Gen: {overall_avg} gialli/g ({g} gare)")

        # 2) Media gialli dell'arbitro nella COMPETIZIONE specifica (ultime gare dirette nello stesso torneo)
        if ref_id and sofa_ev.get("ut_id"):
            ck_rc = f"sofa_ref_comp_v8_{ref_id}_{sofa_ev['ut_id']}"
            rc_cached = cache_get(ck_rc, 86400 * 7)
            if rc_cached is not None:
                comp_avg = rc_cached.get("comp_avg")
                comp_games = rc_cached.get("comp_games", 0)
            else:
                ut_ids_matched = []
                for page in (0, 1):
                    ev_hist = sofascore_get(f"/referee/{ref_id}/events/last/{page}", timeout=7)
                    for e in ((ev_hist or {}).get("events") or []):
                        st_type = (e.get("status") or {}).get("type", "")
                        e_ut = ((e.get("tournament") or {}).get("uniqueTournament") or {}).get("id")
                        if st_type == "finished" and e_ut == sofa_ev["ut_id"] and e.get("id"):
                            ut_ids_matched.append(e["id"])
                    if len(ut_ids_matched) >= 6:
                        break

                if ut_ids_matched:
                    cards_list = []
                    with ThreadPoolExecutor(max_workers=4) as ex:
                        futs = [ex.submit(_count_event_yellows_sofa, eid) for eid in ut_ids_matched[:6]]
                        for f in futs:
                            val = f.result()
                            if val is not None:
                                cards_list.append(val)
                    if cards_list:
                        comp_avg = round(sum(cards_list) / len(cards_list), 2)
                        comp_games = len(cards_list)
                        print(f"[Sofascore] Arbitro {ref_name} in {league_name}: {comp_avg} gialli/g ({comp_games} gare)")
                cache_set(ck_rc, {"comp_avg": comp_avg, "comp_games": comp_games})

    # 3) Fallback ESPN summary se Sofascore non aveva l'arbitro
    if not ref_name and espn_event_id:
        slug = ESPN_SOCCER_SLUGS.get(league_id, "all")
        try:
            r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/summary", params={"event": espn_event_id}, headers=HEADERS, timeout=6)
            if r.status_code == 200:
                offs = (r.json().get("gameInfo") or {}).get("officials") or []
                if offs and offs[0].get("displayName"):
                    ref_name = offs[0]["displayName"]
        except Exception:
            pass

    # 4) Fallback Archivio Arbitri
    if ref_name and (overall_avg is None or comp_avg is None):
        rn = norm_text(ref_name)
        db_hit = REFEREE_DB.get(rn)
        if not db_hit:
            for k, v in REFEREE_DB.items():
                if k in rn or rn in k or (rn.split() and rn.split()[-1] in k.split()):
                    db_hit = v
                    break
        if db_hit:
            if overall_avg is None:
                overall_avg = db_hit["overall"]
                source = "Archivio Arbitri (Sofascore/UEFA)"
            if comp_avg is None:
                comp_avg = db_hit["uefa"] if league_id in (2, 3) else db_hit["dom"]

    if overall_avg is None:
        overall_avg = base_avg
    if comp_avg is None:
        comp_avg = round(0.65 * overall_avg + 0.35 * base_avg, 2)

    blended = round(0.60 * comp_avg + 0.40 * overall_avg, 2)
    ref_factor = round(max(0.80, min(1.30, blended / base_avg)), 3)
    severity = "SEVERO" if blended >= 4.90 else ("PERMISSIVO" if blended <= 3.85 else "NEUTRO")

    return {
        "name": ref_name or "Non ancora designato",
        "assigned": bool(ref_name),
        "league_name": league_name,
        "overall_avg": overall_avg,
        "overall_games": overall_games,
        "comp_avg": comp_avg,
        "comp_games": comp_games,
        "league_baseline": base_avg,
        "blended_avg": blended,
        "factor": ref_factor,
        "impact_pct": round((ref_factor - 1.0) * 100, 1),
        "severity": severity,
        "source": source if ref_name else "In attesa designazione (media competizione)",
    }


def fetch_sofascore_team_stats(sofa_team_id: int, ut_id: int, season_id: int, sofa_event_id: int = None, side: str = "home"):
    """Scarica da Sofascore probabili titolari + stats reali (falli fatti/subiti, gialli, tiri, parate)."""
    if not sofa_team_id:
        return {}, []
    ck = f"sofa_tstats_v8_{sofa_team_id}_{ut_id}_{season_id}"
    cached = cache_get(ck, 21600)
    if cached is not None:
        return cached["stats_by_name"], cached["lineup_names"]

    lineup_names = []
    candidate_ids = []

    if sofa_event_id:
        ln = sofascore_get(f"/event/{sofa_event_id}/lineups", timeout=6)
        side_blk = (ln or {}).get(side) or {}
        for pl in (side_blk.get("players") or []):
            if not pl.get("substitute"):
                pobj = pl.get("player") or {}
                if pobj.get("name") and pobj.get("id"):
                    lineup_names.append(pobj["name"])
                    candidate_ids.append((pobj["id"], pobj["name"], pobj.get("position", "")))

    if len(candidate_ids) < 11:
        pl_data = sofascore_get(f"/team/{sofa_team_id}/players", timeout=6)
        seen_ids = {x[0] for x in candidate_ids}
        for item in ((pl_data or {}).get("players") or []):
            pobj = item.get("player") or {}
            pid = pobj.get("id")
            if pid and pid not in seen_ids:
                candidate_ids.append((pid, pobj.get("name", ""), pobj.get("position", "")))
                seen_ids.add(pid)

    def pull_player_stat(pid, pname, ppos):
        st = None
        if ut_id and season_id:
            d = sofascore_get(f"/player/{pid}/unique-tournament/{ut_id}/season/{season_id}/statistics/overall", timeout=5)
            st = (d or {}).get("statistics")
        if not st or int(st.get("appearances") or 0) < 2:
            seasons = sofascore_get(f"/player/{pid}/statistics/seasons", timeout=5)
            for grp in ((seasons or {}).get("uniqueTournamentSeasons") or [])[:2]:
                u = (grp.get("uniqueTournament") or {}).get("id")
                ss = grp.get("seasons") or []
                if u and ss:
                    d2 = sofascore_get(f"/player/{pid}/unique-tournament/{u}/season/{ss[0].get('id')}/statistics/overall", timeout=5)
                    st2 = (d2 or {}).get("statistics")
                    if st2 and int(st2.get("appearances") or 0) > int((st or {}).get("appearances") or 0):
                        st = st2
                        if int(st.get("appearances") or 0) >= 4:
                            break
        if not st or int(st.get("appearances") or 0) == 0:
            return None
        apps = int(st.get("appearances") or 1)
        return {
            "sofa_id": pid,
            "name": pname,
            "surname": norm_text(pname.split()[-1]),
            "role": map_role(ppos),
            "apps": apps,
            "starts": int(st.get("matchesStarted") or apps),
            "goals": int(st.get("goals") or 0),
            "cards": int(st.get("yellowCards") or 0),
            "fouls": _to_float(st.get("fouls")),
            "fouls_drawn": _to_float(st.get("wasFouled")),
            "shots": _to_float(st.get("totalShots")),
            "sot": _to_float(st.get("shotsOnTarget")),
            "saves": _to_float(st.get("saves")),
            "goals_conceded": _to_float(st.get("goalsConceded")),
            "clean_sheets": int(st.get("cleanSheet") or 0),
        }

    stats_by_name = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(pull_player_stat, pid, nm, pos) for pid, nm, pos in candidate_ids[:16]]
        for f in futs:
            res = f.result()
            if res:
                stats_by_name[norm_text(res["name"])] = res
                stats_by_name[res["surname"]] = res

    if stats_by_name or lineup_names:
        cache_set(ck, {"stats_by_name": stats_by_name, "lineup_names": lineup_names})
    return stats_by_name, lineup_names


def check_player_is_ex(player_name: str, opp_team_name: str, sofa_pid=None) -> bool:
    """Verifica via Sofascore Transfer History se il giocatore è un ex della squadra avversaria (cache 30 giorni)."""
    p_key = norm_text(player_name)
    o_key = norm_text(opp_team_name)
    if not p_key or not o_key:
        return False

    ck = f"player_past_teams_v8_{p_key}"
    past_teams = cache_get(ck, 86400 * 30)

    if past_teams is None:
        past_teams = []
        pid = sofa_pid
        if not pid:
            sr = sofascore_get(f"/search/all?q={requests.utils.quote(player_name)}", timeout=5)
            for res in ((sr or {}).get("results") or []):
                if res.get("type") == "player":
                    ent = res.get("entity") or {}
                    if (ent.get("sport") or {}).get("slug") == "football":
                        pid = ent.get("id")
                        break
        if pid:
            th = sofascore_get(f"/player/{pid}/transfer-history", timeout=5)
            for tr in ((th or {}).get("transferHistory") or []):
                for side_k in ("transferFrom", "transferTo"):
                    tn = (tr.get(side_k) or {}).get("name")
                    if tn:
                        past_teams.append(tn)
        cache_set(ck, list(dict.fromkeys(past_teams)))

    return any(teams_match(t, opp_team_name) for t in (past_teams or []))


# --- 5. RICERCA SQUADRE & LOG PARTITA-PER-PARTITA ESPN (INCLUSA EUROPA LEAGUE + PORTIERI) ---
def get_espn_teams_for_league(slug: str):
    ck = f"espn_teams_v4_{slug}"
    cached = cache_get(ck, 86400 * 7)
    if cached is not None:
        return cached
    out = []
    try:
        r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams?limit=100", headers=HEADERS, timeout=8)
        if r.status_code == 200:
            for sp in r.json().get("sports", []):
                for lg in sp.get("leagues", []):
                    for item in lg.get("teams", []):
                        tm = item.get("team", {})
                        out.append({
                            "id": str(tm.get("id")),
                            "name": tm.get("displayName", ""),
                            "short": tm.get("shortDisplayName", ""),
                            "norm": norm_text(tm.get("displayName", "")),
                            "norm_short": norm_text(tm.get("shortDisplayName", "")),
                        })
        if out:
            cache_set(ck, out)
    except Exception:
        pass
    return out


def match_team_in_list(target: str, teams: list):
    if not target or not teams:
        return None
    for t in teams:
        if target == t["norm"] or target == t["norm_short"]:
            return t["id"]
    for t in teams:
        if target in t["norm"] or t["norm"] in target or target in t["norm_short"] or t["norm_short"] in target:
            return t["id"]
    t_words = [w for w in target.split() if len(w) >= 4 and w not in GENERIC_WORDS]
    if t_words:
        for t in teams:
            cand_words = set(t["norm"].split()) | set(t["norm_short"].split())
            if any(w in cand_words for w in t_words):
                return t["id"]
    return None


def search_espn_team_global(team_name: str):
    target = norm_text(team_name)
    ck = f"espn_search_v4_{target}"
    cached = cache_get(ck, 86400 * 14)
    if cached is not None:
        return cached.get("id"), cached.get("slug")

    for query in list(dict.fromkeys([target, team_name])):
        try:
            r = requests.get(
                "https://site.web.api.espn.com/apis/common/v3/search",
                params={"query": query, "limit": 6, "type": "team", "sport": "soccer"},
                headers=HEADERS,
                timeout=8,
            )
            if r.status_code != 200:
                continue
            for it in (r.json().get("items") or []):
                if it.get("sport") and it.get("sport") != "soccer":
                    continue
                tid = str(it.get("id") or "")
                slug = it.get("league") or ""
                if not slug:
                    for lk in it.get("links", []):
                        m = re.search(r"/league/([a-z0-9_.]+)", lk.get("href", ""))
                        if m:
                            slug = m.group(1)
                            break
                if tid:
                    cache_set(ck, {"id": tid, "slug": slug})
                    return tid, slug
        except Exception:
            continue
    return None, None


def get_team_domestic_slug(slug: str, team_id: str):
    ck = f"espn_domslug_v4_{team_id}"
    cached = cache_get(ck, 86400 * 14)
    if cached is not None:
        return cached.get("slug")
    dom = ""
    try:
        r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams/{team_id}", headers=HEADERS, timeout=7)
        if r.status_code == 200:
            dom = (r.json().get("team", {}).get("defaultLeague") or {}).get("slug", "")
    except Exception:
        pass
    cache_set(ck, {"slug": dom})
    return dom


def find_espn_team_sources(team_name: str, league_id: int, known_espn_id: str = ""):
    primary_slug = ESPN_SOCCER_SLUGS.get(league_id, "uefa.europa")
    tid = str(known_espn_id or "").strip() or None
    found_slug = primary_slug if tid else None

    if not tid:
        target = norm_text(team_name)
        tid = match_team_in_list(target, get_espn_teams_for_league(primary_slug))
        if tid:
            found_slug = primary_slug

    if not tid:
        target = norm_text(team_name)
        for s in ("uefa.europa", "uefa.champions", "uefa.europa.conf", "ita.1", "eng.1", "esp.1", "fra.1", "ger.1", "ned.1", "por.1", "tur.1", "bel.1", "gre.1", "sco.1"):
            if s == primary_slug:
                continue
            tid = match_team_in_list(target, get_espn_teams_for_league(s))
            if tid:
                found_slug = s
                break

    if not tid:
        tid, search_slug = search_espn_team_global(team_name)
        found_slug = search_slug or primary_slug

    if not tid:
        return None, []

    slugs = []
    if league_id == 2:
        slugs.append("uefa.champions")
    elif league_id == 3:
        slugs.extend(["uefa.europa", "uefa.europa.conf"])
    if found_slug and found_slug not in slugs:
        slugs.append(found_slug)

    dom_slug = get_team_domestic_slug(found_slug or primary_slug, tid)
    if dom_slug and dom_slug not in slugs:
        slugs.append(dom_slug)

    return tid, slugs[:4]


def fetch_event_boxscore(event_id: str, slug: str, team_id: str):
    """Scarica il tabellino Opta di una singola partita inclusi falli, tiri, gialli e statistiche portiere (cache 7 giorni)."""
    ck = f"espn_box_v6_{event_id}_{team_id}"
    cached = cache_get(ck, 86400 * 7)
    if cached is not None:
        return cached

    players = []
    try:
        r = requests.get(
            f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/summary",
            params={"event": event_id},
            headers=HEADERS,
            timeout=9,
        )
        if r.status_code != 200:
            r = requests.get(
                "https://site.api.espn.com/apis/site/v2/sports/soccer/all/summary",
                params={"event": event_id},
                headers=HEADERS,
                timeout=9,
            )
        if r.status_code != 200:
            return None

        data = r.json()

        team_ga = 0
        comps = (data.get("header") or {}).get("competitions") or []
        if comps:
            for c_item in (comps[0].get("competitors") or []):
                cid = str(c_item.get("id") or (c_item.get("team") or {}).get("id") or "")
                if cid and cid != str(team_id):
                    team_ga = int(_to_float(c_item.get("score")))

        ke_yc, ke_goals = {}, {}
        for ke in (data.get("keyEvents") or []):
            t_txt = ((ke.get("type") or {}).get("text") or "").lower()
            parts = ke.get("participants") or []
            if not parts:
                continue
            aid = str(((parts[0].get("athlete") or {}).get("id")) or "")
            if not aid:
                continue
            if "yellow card" in t_txt:
                ke_yc[aid] = ke_yc.get(aid, 0) + 1
            elif "goal" in t_txt and "own goal" not in t_txt:
                ke_goals[aid] = ke_goals.get(aid, 0) + 1

        target_roster = None
        for r_blk in (data.get("rosters") or []):
            if str((r_blk.get("team") or {}).get("id") or "") == str(team_id):
                target_roster = r_blk.get("roster") or []
                break

        if not target_roster:
            return None

        tot_f, tot_sh = 0.0, 0.0
        for pl in target_roster:
            ath = pl.get("athlete") or {}
            pid = str(ath.get("id") or "")
            name = ath.get("displayName") or ath.get("fullName") or ""
            if not name:
                continue

            starter = bool(pl.get("starter"))
            sub_in = pl.get("subbedIn")
            did_sub = bool(sub_in.get("didSub")) if isinstance(sub_in, dict) else bool(sub_in)
            dnp = bool(pl.get("didNotPlay"))

            pos_obj = pl.get("position") or ath.get("position") or {}
            pos_raw = pos_obj.get("displayName") or pos_obj.get("name") or pos_obj.get("abbreviation") or ""
            role = map_role(pos_obj.get("abbreviation") or pos_raw)

            st_by_name, st_by_abbr = {}, {}
            for s in (pl.get("stats") or []):
                v = _to_float(s.get("value"))
                nm = (s.get("name") or "").lower()
                ab = (s.get("abbreviation") or "").upper()
                if nm:
                    st_by_name[nm] = v
                if ab:
                    st_by_abbr[ab] = v

            fc = st_by_name.get("foulscommitted", st_by_name.get("fouls", st_by_abbr.get("FC", 0.0)))
            fs = st_by_name.get("foulssuffered", st_by_name.get("fouled", st_by_name.get("foulsdrawn", st_by_abbr.get("FS", 0.0))))
            sh = st_by_name.get("totalshots", st_by_name.get("shots", st_by_abbr.get("SH", 0.0)))
            sot = st_by_name.get("shotsontarget", st_by_abbr.get("ST", st_by_abbr.get("SOG", 0.0)))
            yc = int(st_by_name.get("yellowcards", st_by_abbr.get("YC", 0.0)))
            gl = int(st_by_name.get("totalgoals", st_by_name.get("goals", st_by_abbr.get("G", 0.0))))
            sv = st_by_name.get("saves", st_by_abbr.get("SV", 0.0))
            ga = st_by_name.get("goalsconceded", st_by_abbr.get("GA", float(team_ga) if (role == "P" and starter) else 0.0))

            if pid and yc == 0 and ke_yc.get(pid):
                yc = ke_yc[pid]
            if pid and gl == 0 and ke_goals.get(pid):
                gl = ke_goals[pid]

            any_act = (fc > 0 or fs > 0 or sh > 0 or sot > 0 or yc > 0 or gl > 0 or sv > 0)
            played = (not dnp) and (starter or did_sub or any_act)
            if not played:
                continue

            tot_f += fc + fs
            tot_sh += sh
            players.append({
                "pid": pid or norm_text(name),
                "name": name,
                "role": role,
                "pos_raw": pos_raw,
                "starter": starter,
                "fc": fc, "fs": fs, "sh": sh, "sot": sot, "yc": yc, "gl": gl,
                "sv": sv, "ga": ga,
            })

        res = {"event_id": event_id, "slug": slug, "has_fouls": tot_f > 0, "has_shots": tot_sh > 0, "players": players}
        if players:
            cache_set(ck, res)
            return res
    except Exception:
        pass
    return None


def fetch_raw_espn_roster(slug: str, team_id: str):
    ck = f"espn_roster_v4_{slug}_{team_id}"
    cached = cache_get(ck, 43200)
    if cached is not None:
        return cached

    players = []
    try:
        r = requests.get(
            f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams/{team_id}/roster",
            headers=HEADERS,
            timeout=9,
        )
        if r.status_code == 200:
            raw = r.json().get("athletes", [])
            flat = []
            for entry in raw:
                if isinstance(entry, dict) and "items" in entry:
                    flat.extend(entry["items"])
                elif isinstance(entry, dict):
                    flat.append(entry)

            for a in flat:
                name = a.get("displayName") or a.get("fullName")
                if not name:
                    continue
                pos_obj = a.get("position") or {}
                pos_raw = pos_obj.get("displayName") or pos_obj.get("name") or pos_obj.get("abbreviation") or ""
                role = map_role(pos_obj.get("abbreviation") or pos_raw)

                st_map = {}
                splits = (a.get("statistics") or {}).get("splits") or {}
                for cat in splits.get("categories", []):
                    for st in cat.get("stats", []):
                        st_map[st.get("name")] = _to_float(st.get("value"))

                apps = int(st_map.get("appearances") or st_map.get("gamesPlayed") or 0)
                starts = int(st_map.get("starts") or apps)
                players.append({
                    "pid": str(a.get("id") or norm_text(name)),
                    "name": name,
                    "role": role,
                    "pos_raw": pos_raw,
                    "apps": apps, "starts": starts,
                    "goals": int(st_map.get("totalGoals") or 0),
                    "shots": st_map.get("totalShots", 0.0),
                    "sot": st_map.get("shotsOnTarget", 0.0),
                    "fouls": st_map.get("foulsCommitted") or st_map.get("fouls") or 0.0,
                    "fouls_drawn": st_map.get("foulsSuffered") or st_map.get("fouled") or 0.0,
                    "cards": int(st_map.get("yellowCards") or 0),
                    "saves": st_map.get("saves", 0.0),
                    "goals_conceded": st_map.get("goalsConceded", 0.0),
                })
        if players:
            cache_set(ck, players)
    except Exception:
        pass
    return players


def get_team_player_analytics(team_name: str, league_id: int, known_espn_id: str = "", sofa_ev: dict = None, side: str = "home"):
    """Motore unificato ESPN Boxscore Opta + Sofascore Enrichment."""
    tid, slugs = find_espn_team_sources(team_name, league_id, known_espn_id)
    sofa_tid = (sofa_ev or {}).get(f"{side}_id") if sofa_ev else None

    ck = f"team_logs_v8_{tid or norm_text(team_name)}_{league_id}_{sofa_tid or 0}"
    cached = cache_get(ck, 21600)
    if cached is not None:
        return cached["players"], cached["source_lbl"], cached["sofa_lineup"]

    boxscores = []
    if tid:
        events_map = {}
        sched_slugs = list(dict.fromkeys(["all"] + slugs))
        for sl in sched_slugs:
            try:
                r = requests.get(
                    f"https://site.api.espn.com/apis/site/v2/sports/soccer/{sl}/teams/{tid}/schedule",
                    headers=HEADERS,
                    timeout=8,
                )
                if r.status_code != 200:
                    continue
                for ev in (r.json().get("events") or []):
                    ev_id = str(ev.get("id") or "")
                    if not ev_id or ev_id in events_map:
                        continue
                    comp = (ev.get("competitions") or [{}])[0]
                    st = (comp.get("status") or {}).get("type") or {}
                    if st.get("completed") is True or st.get("state") == "post":
                        ev_slug = (ev.get("league") or {}).get("slug") or (sl if sl != "all" else (slugs[0] if slugs else "uefa.europa"))
                        events_map[ev_id] = {"id": ev_id, "date": ev.get("date") or "", "slug": ev_slug}
            except Exception:
                continue

        all_evs = sorted(events_map.values(), key=lambda x: x["date"], reverse=True)
        euro_evs = [e for e in all_evs if "uefa." in e["slug"]][:6]
        other_evs = [e for e in all_evs if e not in euro_evs][:5]
        chosen_evs = sorted(euro_evs + other_evs, key=lambda x: x["date"], reverse=True)[:9]

        if chosen_evs:
            with ThreadPoolExecutor(max_workers=6) as ex:
                futs = [ex.submit(fetch_event_boxscore, e["id"], e["slug"], tid) for e in chosen_evs]
                for f in futs:
                    bx = f.result()
                    if bx:
                        boxscores.append(bx)

    p_map = {}
    for bx in boxscores:
        for pl in bx["players"]:
            pid = pl["pid"]
            if pid not in p_map:
                p_map[pid] = {
                    "pid": pid, "sofa_id": None, "name": pl["name"], "surname": norm_text(pl["name"].split()[-1]),
                    "role": pl["role"], "pos_raw": pl["pos_raw"], "logs": [],
                    "apps": 0, "starts": 0, "goals": 0, "cards": 0,
                    "fouls": 0.0, "fouls_drawn": 0.0, "fouls_apps": 0,
                    "shots": 0.0, "sot": 0.0, "shots_apps": 0,
                    "saves": 0.0, "goals_conceded": 0.0, "clean_sheets": 0,
                }
            cur = p_map[pid]
            if not cur["pos_raw"] and pl["pos_raw"]:
                cur["pos_raw"] = pl["pos_raw"]
            cur["apps"] += 1
            if pl["starter"]:
                cur["starts"] += 1
            cur["goals"] += pl["gl"]
            cur["cards"] += pl["yc"]
            cur["saves"] += pl.get("sv", 0.0)
            cur["goals_conceded"] += pl.get("ga", 0.0)
            if pl["role"] == "P" and pl["starter"] and pl.get("ga", 0.0) == 0:
                cur["clean_sheets"] += 1
            if bx["has_fouls"]:
                cur["fouls"] += pl["fc"]
                cur["fouls_drawn"] += pl["fs"]
                cur["fouls_apps"] += 1
            if bx["has_shots"]:
                cur["shots"] += pl["sh"]
                cur["sot"] += pl["sot"]
                cur["shots_apps"] += 1
            cur["logs"].append({
                "fc": pl["fc"], "fs": pl["fs"], "sh": pl["sh"], "sot": pl["sot"],
                "yc": pl["yc"], "gl": pl["gl"],
                "has_fouls": bx["has_fouls"], "has_shots": bx["has_shots"],
            })

    if tid:
        for sl in slugs[:2]:
            rf = fetch_raw_espn_roster(sl, tid)
            if rf:
                for rp in rf:
                    pid = rp["pid"]
                    if pid in p_map:
                        if not p_map[pid]["pos_raw"] and rp["pos_raw"]:
                            p_map[pid]["pos_raw"] = rp["pos_raw"]
                        if p_map[pid]["fouls_apps"] == 0 and rp["apps"] > 0 and (rp["fouls"] > 0 or rp["fouls_drawn"] > 0):
                            p_map[pid]["fouls"] = rp["fouls"]
                            p_map[pid]["fouls_drawn"] = rp["fouls_drawn"]
                            p_map[pid]["fouls_apps"] = rp["apps"]
                    elif rp["apps"] > 0:
                        p_map[pid] = {
                            "pid": pid, "sofa_id": None, "name": rp["name"], "surname": norm_text(rp["name"].split()[-1]),
                            "role": rp["role"], "pos_raw": rp["pos_raw"], "logs": [],
                            "apps": rp["apps"], "starts": rp["starts"], "goals": rp["goals"], "cards": rp["cards"],
                            "fouls": rp["fouls"], "fouls_drawn": rp["fouls_drawn"],
                            "fouls_apps": rp["apps"] if (rp["fouls"] > 0 or rp["fouls_drawn"] > 0) else 0,
                            "shots": rp["shots"], "sot": rp["sot"],
                            "shots_apps": rp["apps"] if rp["shots"] > 0 else 0,
                            "saves": rp.get("saves", 0.0), "goals_conceded": rp.get("goals_conceded", 0.0), "clean_sheets": 0,
                        }
                break

    tracked_f = sum(1 for b in boxscores if b["has_fouls"])
    sofa_lineup = []
    used_sofa = False
    if sofa_tid and (league_id == 3 or tracked_f < 2 or len(p_map) < 8):
        sofa_stats, sofa_lineup = fetch_sofascore_team_stats(
            sofa_tid,
            sofa_ev.get("ut_id"),
            sofa_ev.get("season_id"),
            sofa_ev.get("event_id"),
            side,
        )
        if sofa_stats:
            used_sofa = True
            matched_sids = set()
            for cur in p_map.values():
                s_hit = sofa_stats.get(norm_text(cur["name"])) or sofa_stats.get(cur["surname"])
                if s_hit:
                    cur["sofa_id"] = s_hit["sofa_id"]
                    matched_sids.add(s_hit["sofa_id"])
                    if cur["fouls_apps"] == 0 and (s_hit["fouls"] > 0 or s_hit["fouls_drawn"] > 0):
                        cur["fouls"] = s_hit["fouls"]
                        cur["fouls_drawn"] = s_hit["fouls_drawn"]
                        cur["fouls_apps"] = s_hit["apps"]
                    if cur["cards"] == 0 and s_hit["cards"] > 0:
                        cur["cards"] = s_hit["cards"]
                        cur["apps"] = max(cur["apps"], s_hit["apps"])
                    if cur["shots_apps"] == 0 and s_hit["shots"] > 0:
                        cur["shots"] = s_hit["shots"]
                        cur["sot"] = s_hit["sot"]
                        cur["shots_apps"] = s_hit["apps"]
                    if cur["role"] == "P" and cur["saves"] == 0 and s_hit["saves"] > 0:
                        cur["saves"] = s_hit["saves"]
                        cur["goals_conceded"] = s_hit["goals_conceded"]
                        cur["clean_sheets"] = s_hit["clean_sheets"]

            if len(p_map) < 8:
                for s_hit in sofa_stats.values():
                    if s_hit["sofa_id"] in matched_sids:
                        continue
                    matched_sids.add(s_hit["sofa_id"])
                    pid = f"sofa_{s_hit['sofa_id']}"
                    p_map[pid] = {
                        "pid": pid, "sofa_id": s_hit["sofa_id"], "name": s_hit["name"], "surname": s_hit["surname"],
                        "role": s_hit["role"], "pos_raw": "", "logs": [],
                        "apps": s_hit["apps"], "starts": s_hit["starts"], "goals": s_hit["goals"], "cards": s_hit["cards"],
                        "fouls": s_hit["fouls"], "fouls_drawn": s_hit["fouls_drawn"],
                        "fouls_apps": s_hit["apps"] if (s_hit["fouls"] > 0 or s_hit["fouls_drawn"] > 0) else 0,
                        "shots": s_hit["shots"], "sot": s_hit["sot"],
                        "shots_apps": s_hit["apps"] if s_hit["shots"] > 0 else 0,
                        "saves": s_hit["saves"], "goals_conceded": s_hit["goals_conceded"],
                        "clean_sheets": s_hit["clean_sheets"],
                    }

    def calc_streak(logs, pred_hit, require_key=None):
        streak = 0
        for g in logs:
            if require_key and not g.get(require_key):
                continue
            if pred_hit(g):
                break
            streak += 1
        return streak

    out = []
    for p in p_map.values():
        apps = p["apps"]
        div = max(apps, 1)
        f_div = max(p["fouls_apps"], 1)
        s_div = max(p["shots_apps"], 1)
        logs = p["logs"]
        recent_5 = logs[:5]
        rec_goals = sum(g["gl"] for g in recent_5)
        rec_sot = sum(g["sot"] for g in recent_5)

        out.append({
            "pid": p["pid"],
            "sofa_id": p.get("sofa_id"),
            "name": p["name"],
            "surname": p["surname"],
            "role": p["role"],
            "pos_raw": p["pos_raw"],
            "apps": apps,
            "starts": p["starts"],
            "goals": p["goals"],
            "cards": p["cards"],
            "goals_avg": round(p["goals"] / div, 2),
            "shots_avg": round(p["shots"] / s_div, 2) if p["shots_apps"] > 0 else 0.0,
            "sot_avg": round(p["sot"] / s_div, 2) if p["shots_apps"] > 0 else 0.0,
            "fouls_avg": round(p["fouls"] / f_div, 2) if p["fouls_apps"] > 0 else 0.0,
            "fouls_drawn_avg": round(p["fouls_drawn"] / f_div, 2) if p["fouls_apps"] > 0 else 0.0,
            "cards_avg": round(p["cards"] / div, 2),
            "saves_avg": round(p["saves"] / div, 2),
            "ga_avg": round(p["goals_conceded"] / div, 2),
            "clean_sheets": p["clean_sheets"],
            "recent_goals": rec_goals,
            "recent_sot": round(rec_sot, 1),
            "recent_games": len(recent_5),
            "fouls_tracked": p["fouls_apps"] > 0,
            "data_real": apps > 0,
            "probable": False,
            "delays": {
                "card": calc_streak(logs, lambda g: g["yc"] >= 1),
                "foul2": calc_streak(logs, lambda g: g["fc"] >= 2, "has_fouls"),
                "foul1": calc_streak(logs, lambda g: g["fc"] >= 1, "has_fouls"),
                "shot2": calc_streak(logs, lambda g: g["sh"] >= 2, "has_shots"),
                "sot1": calc_streak(logs, lambda g: g["sot"] >= 1, "has_shots"),
                "goal": calc_streak(logs, lambda g: g["gl"] >= 1),
                "log_games": len(logs),
                "foul_games": p["fouls_apps"],
                "shot_games": p["shots_apps"],
            },
        })

    parts = []
    if boxscores:
        parts.append(f"ESPN Opta ({len(boxscores)}g, {tracked_f} con falli)")
    if used_sofa:
        parts.append("Sofascore Stats")
    used_lbl = " + ".join(parts) if parts else "Roster ESPN"

    if out:
        cache_set(ck, {"players": out, "source_lbl": used_lbl, "sofa_lineup": sofa_lineup})
    return out, used_lbl, sofa_lineup


def scrape_online_probable_names(team_name: str, league_id: int):
    if league_id != 135:
        return [], None

    ck = "online_probabili_serie_a"
    html_blob = cache_get(ck, 10800)
    if html_blob is None:
        html_blob = {"fantacalcio": "", "sky": ""}
        for key, url in [
            ("fantacalcio", "https://www.fantacalcio.it/probabili-formazioni-serie-a"),
            ("sky", "https://sport.sky.it/calcio/serie-a/probabili-formazioni"),
        ]:
            try:
                r = requests.get(url, headers=HEADERS, timeout=6)
                if r.status_code == 200:
                    html_blob[key] = r.text
            except Exception:
                pass
        cache_set(ck, html_blob)

    t_norm = norm_text(team_name)
    for src_name, raw_html in [("Fantacalcio.it", html_blob.get("fantacalcio", "")), ("Sky Sport", html_blob.get("sky", ""))]:
        if not raw_html:
            continue
        clean = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw_html, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " | ", clean)
        idx = text.lower().find(t_norm)
        if idx != -1:
            window = text[idx: idx + 3500]
            tokens = [norm_text(x) for x in re.findall(r"[A-ZÀ-Ü][a-zà-ü']{2,18}", window)]
            return list(dict.fromkeys(tokens)), src_name
    return [], None


def select_probable_xi(roster: list, online_tokens: list, sofa_lineup: list = None):
    if not roster:
        return [], False

    tokens = list(online_tokens or [])
    if not tokens and sofa_lineup:
        for nm in sofa_lineup:
            tokens.append(norm_text(nm))
            tokens.append(norm_text(nm.split()[-1]))

    matched = []
    if tokens:
        token_set = set(tokens)
        for p in roster:
            if p["surname"] in token_set or norm_text(p["name"]) in token_set:
                cp = dict(p)
                cp["probable"] = True
                matched.append(cp)

    if len(matched) >= 6:
        matched.sort(key=lambda x: ({"P": 0, "D": 1, "C": 2, "A": 3}[x["role"]], -x["starts"], -x["apps"]))
        return matched[:11], True

    by_role = {"P": [], "D": [], "C": [], "A": []}
    for p in roster:
        by_role[p["role"]].append(p)
    for r in by_role:
        by_role[r].sort(key=lambda x: (x["starts"], x["apps"], x["goals"]), reverse=True)

    xi = []
    for r, count in [("P", 1), ("D", 4), ("C", 3), ("A", 3)]:
        for p in by_role[r][:count]:
            cp = dict(p)
            cp["probable"] = True
            xi.append(cp)

    if len(xi) < 11:
        used = {x["name"] for x in xi}
        rem = [p for p in sorted(roster, key=lambda x: (x["starts"], x["apps"]), reverse=True) if p["name"] not in used]
        for p in rem[: 11 - len(xi)]:
            cp = dict(p)
            cp["probable"] = True
            xi.append(cp)
    return xi, False


# --- 6. MOTORE TATTICO CARTELLINI (CON PESO ARBITRO), RITARDI & POSSIBILI MARCATORI ---
def assign_tactical_slots(starters: list):
    outfield = [dict(p) for p in starters if p["role"] != "P"]
    slot_pools = {
        "D": ["DEF_L", "DEF_C", "DEF_C", "DEF_R", "DEF_C", "DEF_L"],
        "C": ["MID_D", "MID_L", "MID_R", "MID_A", "MID_C", "MID_C"],
        "A": ["ATT_L", "ATT_C", "ATT_R", "ATT_C", "ATT_L"],
    }
    used = {"D": [], "C": [], "A": []}

    for p in outfield:
        z = infer_zone_from_raw(p.get("pos_raw", ""), p["role"])
        if z:
            p["zone"] = z
            used[p["role"]].append(z)
        else:
            p["zone"] = None

    for p in outfield:
        if not p["zone"]:
            pool = slot_pools.get(p["role"], ["MID_C"])
            chosen = next((s for s in pool if s not in used[p["role"]]), pool[min(len(used[p["role"]]), len(pool) - 1)])
            p["zone"] = chosen
            used[p["role"]].append(chosen)
        p["tactical_role"] = ZONE_LABELS.get(p["zone"], p["role"])
    return outfield


def build_card_analysis(home_name: str, away_name: str, h_xi: list, a_xi: list, xg_h: float, xg_a: float, referee: dict):
    h_out = assign_tactical_slots(h_xi)
    a_out = assign_tactical_slots(a_xi)
    ref_factor = referee.get("factor", 1.0)
    results = []

    def analyze_side(players, opponents, team_name, opp_team, side, own_xg, opp_xg):
        if not opponents:
            return
        pair_count = {}

        for p in players:
            priorities = MATCHUP_PRIORITY.get(p["zone"], ["MID_C", "DEF_C", "ATT_C"])
            opp = None
            for target_z in priorities:
                cands = [o for o in opponents if o["zone"] == target_z]
                if cands:
                    cands.sort(key=lambda o: (pair_count.get(o["name"], 0), -(o["fouls_avg"] + o["fouls_drawn_avg"] + o["shots_avg"])))
                    opp = cands[0]
                    break
            if not opp:
                opp = opponents[0]
            pair_count[opp["name"]] = pair_count.get(opp["name"], 0) + 1

            relation = "Deve marcare" if p["role"] == "D" else ("Marcato da" if p["role"] == "A" else "Duello tattico con")

            if p.get("data_real") and (p.get("fouls_tracked") or p["cards"] > 0):
                base_lam = 0.56 * p["cards_avg"] + 0.14 * p["fouls_avg"]
                if p["role"] in ("D", "C"):
                    matchup_boost = 0.08 * opp["fouls_drawn_avg"] + 0.03 * opp["shots_avg"] + 0.04 * opp["fouls_avg"]
                else:
                    matchup_boost = 0.06 * opp["fouls_avg"] + 0.04 * opp["cards_avg"]
                pressure = 1.0 + max(-0.12, min(0.18, (opp_xg - own_xg) * 0.10))
                raw_lam = max(0.05, (base_lam + matchup_boost) * pressure)
                lam = raw_lam * ref_factor
                risk_pct = round(min(72.0, max(6.0, (1.0 - math.exp(-lam)) * 100.0)), 1)
                base_risk_pct = round(min(70.0, max(6.0, (1.0 - math.exp(-raw_lam)) * 100.0)), 1)
            else:
                role_base = {"D": 21.0, "C": 23.0, "A": 13.0}.get(p["role"], 16.0)
                base_risk_pct = round(min(40.0, role_base + max(-3.0, min(6.0, (opp_xg - own_xg) * 4.0))), 1)
                risk_pct = round(min(52.0, max(7.0, base_risk_pct * ref_factor)), 1)

            risk_level = "ALTO" if risk_pct >= 29.0 else ("MEDIO" if risk_pct >= 18.0 else "BASSO")
            fair_odds = round(100.0 / max(risk_pct, 1.0), 2)
            gold_odds = round(fair_odds * 1.10, 2)

            ref_txt = ""
            if referee.get("severity") == "SEVERO":
                ref_txt = f" Arbitro severo ({referee['comp_avg']} gialli/g in coppa/lega) amplifica il rischio."
            elif referee.get("severity") == "PERMISSIVO":
                ref_txt = f" Arbitro permissivo ({referee['comp_avg']} gialli/g) frena leggermente la soglia gialli."

            if not p.get("fouls_tracked") and p["cards"] == 0:
                note = f"Stima basata su ruolo ({p['tactical_role']}) e pressione gara.{ref_txt}"
            elif p["role"] == "D" and (opp["fouls_drawn_avg"] >= 1.2 or opp["shots_avg"] >= 2.0):
                note = f"Fascia/zona calda: {opp['name']} subisce {opp['fouls_drawn_avg']} falli/g e tira {opp['shots_avg']} volte/g.{ref_txt}"
            elif opp["fouls_avg"] >= 1.3:
                note = f"Duello fisico ruvido: {opp['name']} commette {opp['fouls_avg']} falli/g, alta densità di contatti.{ref_txt}"
            elif p["cards_avg"] >= 0.25 or p["fouls_avg"] >= 1.4:
                note = f"Profilo caldo ({p['fouls_avg']} falli/g, {p['cards_avg']} gialli/g) contro {opp['tactical_role']}.{ref_txt}"
            else:
                note = f"Duello con {opp['name']} ({opp['fouls_avg']} falli fatti/g, {opp['fouls_drawn_avg']} subiti/g).{ref_txt}"

            results.append({
                "player": p["name"], "team": team_name, "side": side,
                "role": p["role"], "tactical_role": p["tactical_role"],
                "apps": p["apps"], "cards": p["cards"], "cards_avg": p["cards_avg"],
                "fouls_avg": p["fouls_avg"], "fouls_drawn_avg": p["fouls_drawn_avg"],
                "card_delay": (p.get("delays") or {}).get("card", 0),
                "duel_relation": relation,
                "opponent_name": opp["name"], "opponent_team": opp_team, "opponent_role": opp["tactical_role"],
                "opponent_fouls_avg": opp["fouls_avg"], "opponent_fouls_drawn_avg": opp["fouls_drawn_avg"],
                "opponent_cards_avg": opp["cards_avg"], "opponent_shots_avg": opp["shots_avg"],
                "base_risk_pct": base_risk_pct,
                "risk_pct": risk_pct, "risk_level": risk_level,
                "fair_odds": fair_odds, "gold_odds": gold_odds,
                "tactical_note": note, "data_real": bool(p.get("fouls_tracked") or p["cards"] > 0),
            })

    analyze_side(h_out, a_out, home_name, away_name, "home", xg_h, xg_a)
    analyze_side(a_out, h_out, away_name, home_name, "away", xg_a, xg_h)
    results.sort(key=lambda x: x["risk_pct"], reverse=True)
    return results


def build_goalkeeper_profile(xi: list, team_name: str, team_ga_venue: float):
    gks = [p for p in xi if p["role"] == "P"]
    if not gks:
        return {
            "name": f"Portiere {team_name}", "team": team_name,
            "apps": 0, "ga_avg": team_ga_venue, "saves_avg": 2.8, "save_pct": 69.0,
            "clean_sheets": 0, "rating_label": "NEUTRO", "factor": 1.0,
        }
    gk = sorted(gks, key=lambda x: (x["starts"], x["apps"]), reverse=True)[0]
    ga = gk["ga_avg"] if gk["apps"] > 0 else team_ga_venue
    sv = gk["saves_avg"] if gk["apps"] > 0 else 2.8
    save_pct = round((sv / max(sv + ga, 0.1)) * 100.0, 1) if (sv + ga) > 0 else 69.0

    if ga >= 1.45 or save_pct < 67.0:
        label, factor = "VULNERABILE", 1.11
    elif ga <= 0.85 and save_pct >= 76.0:
        label, factor = "MURO", 0.91
    else:
        label, factor = "NEUTRO", 1.00

    return {
        "name": gk["name"], "team": team_name, "apps": gk["apps"],
        "ga_avg": round(ga, 2), "saves_avg": round(sv, 2), "save_pct": save_pct,
        "clean_sheets": gk.get("clean_sheets", 0), "rating_label": label, "factor": factor,
    }


def build_scorers_analysis(
    home_name: str, away_name: str, h_xi: list, a_xi: list,
    xg_h: float, xg_a: float, h_ga: float, a_ga: float,
    h_tier: str, a_tier: str
):
    h_gk = build_goalkeeper_profile(h_xi, home_name, h_ga)
    a_gk = build_goalkeeper_profile(a_xi, away_name, a_ga)

    h_out = assign_tactical_slots(h_xi)
    a_out = assign_tactical_slots(a_xi)

    def pick_offensive(players):
        scored = sorted(
            players,
            key=lambda p: (
                2 if p["role"] == "A" else (1 if p["role"] == "C" else 0),
                p["goals_avg"] * 3 + p["sot_avg"] * 1.4 + p["shots_avg"] * 0.4,
            ),
            reverse=True,
        )
        return scored[:6]

    h_cands = pick_offensive(h_out)
    a_cands = pick_offensive(a_out)

    ex_map = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {}
        for p in h_cands:
            futs[ex.submit(check_player_is_ex, p["name"], away_name, p.get("sofa_id"))] = (p["name"], "home")
        for p in a_cands:
            futs[ex.submit(check_player_is_ex, p["name"], home_name, p.get("sofa_id"))] = (p["name"], "away")
        for f, key in futs.items():
            try:
                ex_map[key] = bool(f.result())
            except Exception:
                ex_map[key] = False

    scorers = []

    def evaluate_side(cands, team_name, opp_team, side, team_xg, opp_ga, opp_tier, opp_gk):
        for p in cands:
            is_ex = ex_map.get((p["name"], side), False)

            if p.get("data_real"):
                shot_xg = 0.27 * p["sot_avg"] + 0.05 * p["shots_avg"]
                base_lam = 0.58 * p["goals_avg"] + 0.42 * shot_xg
                if p["role"] == "A" and base_lam < 0.18:
                    base_lam = max(base_lam, 0.20)
            else:
                base_lam = 0.32 if p["role"] == "A" else (0.14 if p["role"] == "C" else 0.06)

            rec_g = p.get("recent_goals", 0)
            rec_n = p.get("recent_games", 0)
            g_delay = (p.get("delays") or {}).get("goal", 0)
            if rec_g >= 3:
                form_tag, form_mult = "🔥 IN GRAN FORMA", 1.20
            elif rec_g == 2:
                form_tag, form_mult = "🔥 IN FORMA", 1.12
            elif p["sot_avg"] >= 1.1 and g_delay >= 3:
                form_tag, form_mult = "🎯 CALDO AI TIRI (IN RITARDO)", 1.08
            elif rec_n >= 4 and rec_g == 0 and p["sot_avg"] < 0.6:
                form_tag, form_mult = "❄️ POCO INCISIVO", 0.88
            else:
                form_tag, form_mult = "⚖️ FORMA REGOLARE", 1.00

            def_mult = max(0.82, min(1.28, (team_xg / 1.35) * 0.65 + (opp_ga / 1.25) * 0.35))
            if opp_tier == "Piccole":
                def_mult *= 1.05
            elif opp_tier == "Big":
                def_mult *= 0.94

            gk_mult = opp_gk["factor"]
            ex_mult = 1.08 if is_ex else 1.00

            lam = max(0.06, base_lam * form_mult * def_mult * gk_mult * ex_mult)
            prob_pct = round(min(64.0, max(8.0, (1.0 - math.exp(-lam)) * 100.0)), 1)
            fair_odds = round(100.0 / max(prob_pct, 1.0), 2)
            gold_odds = round(fair_odds * 1.10, 2)

            reasons = []
            if is_ex:
                reasons.append(f"EX DELLA PARTITA contro {opp_team} (motivazione extra).")
            if rec_g >= 2:
                reasons.append(f"Arriva caldo con {rec_g} gol nelle ultime {rec_n} gare ({p['sot_avg']} tiri in porta/g).")
            elif p["sot_avg"] >= 0.9:
                reasons.append(f"Buon volume offensivo ({p['shots_avg']} tiri/g, {p['sot_avg']} in porta/g" + (f", a secco da {g_delay} gare)." if g_delay >= 2 else ")."))
            else:
                reasons.append(f"Media di {p['goals_avg']} gol/g su {p['apps']} presenze ({p['tactical_role']}).")

            if opp_gk["rating_label"] == "VULNERABILE":
                reasons.append(f"Portiere avversario ({opp_gk['name']}) vulnerabile: {opp_gk['ga_avg']} gol subiti/g ({opp_gk['save_pct']}% parate) e difesa {opp_team} da {opp_ga} GA/g.")
            elif opp_gk["rating_label"] == "MURO":
                reasons.append(f"Ostacolo duro: {opp_gk['name']} para il {opp_gk['save_pct']}% ({opp_gk['ga_avg']} GA/g).")
            else:
                reasons.append(f"Contro {opp_team} ({opp_tier}, {opp_ga} gol subiti/g) con {opp_gk['name']} tra i pali ({opp_gk['save_pct']}% parate).")

            scorers.append({
                "player": p["name"], "team": team_name, "side": side,
                "role": p["role"], "tactical_role": p["tactical_role"],
                "apps": p["apps"], "goals": p["goals"], "goals_avg": p["goals_avg"],
                "shots_avg": p["shots_avg"], "sot_avg": p["sot_avg"],
                "recent_goals": rec_g, "recent_games": rec_n, "goal_delay": g_delay,
                "form_tag": form_tag,
                "is_ex": is_ex, "ex_team": opp_team if is_ex else "",
                "opp_team": opp_team, "opp_tier": opp_tier, "opp_ga": opp_ga,
                "opp_gk_name": opp_gk["name"], "opp_gk_ga": opp_gk["ga_avg"],
                "opp_gk_save_pct": opp_gk["save_pct"], "opp_gk_label": opp_gk["rating_label"],
                "prob_pct": prob_pct, "fair_odds": fair_odds, "gold_odds": gold_odds,
                "reasoning": " ".join(reasons),
            })

    evaluate_side(h_cands, home_name, away_name, "home", xg_h, a_ga, a_tier, a_gk)
    evaluate_side(a_cands, away_name, home_name, "away", xg_a, h_ga, h_tier, h_gk)
    scorers.sort(key=lambda x: (x["prob_pct"], 1 if x["is_ex"] else 0), reverse=True)
    return {"home_gk": h_gk, "away_gk": a_gk, "candidates": scorers}


def build_player_delays(home_name: str, away_name: str, h_xi: list, a_xi: list):
    pool = [{**p, "team": home_name, "side": "home"} for p in h_xi if p["role"] != "P"] + \
           [{**p, "team": away_name, "side": "away"} for p in a_xi if p["role"] != "P"]

    items = []
    for p in pool:
        d = p.get("delays") or {}
        g_cnt = d.get("log_games", 0)
        if g_cnt < 2:
            continue

        if d.get("card", 0) >= 2 and (p["cards_avg"] >= 0.14 or p["fouls_avg"] >= 1.0):
            items.append({
                "player": p["name"], "team": p["team"], "side": p["side"], "role": p["role"],
                "category": "cartellino", "text": "Non prende cartellino da",
                "media": p["cards_avg"], "ritardo": d["card"], "sample": g_cnt,
                "score": round(max(p["cards_avg"], 0.12) * d["card"] * 2.5, 2),
            })

        if d.get("foul_games", 0) >= 2:
            if p["fouls_avg"] >= 1.2 and d.get("foul2", 0) >= 2:
                items.append({
                    "player": p["name"], "team": p["team"], "side": p["side"], "role": p["role"],
                    "category": "falli", "text": "Non fa 2+ falli da",
                    "media": p["fouls_avg"], "ritardo": d["foul2"], "sample": d["foul_games"],
                    "score": round(p["fouls_avg"] * d["foul2"], 2),
                })
            elif p["fouls_avg"] >= 0.65 and d.get("foul1", 0) >= 2:
                items.append({
                    "player": p["name"], "team": p["team"], "side": p["side"], "role": p["role"],
                    "category": "falli", "text": "Non commette fallo da",
                    "media": p["fouls_avg"], "ritardo": d["foul1"], "sample": d["foul_games"],
                    "score": round(p["fouls_avg"] * d["foul1"], 2),
                })

        if d.get("shot_games", 0) >= 2:
            if p["shots_avg"] >= 1.4 and d.get("shot2", 0) >= 2:
                items.append({
                    "player": p["name"], "team": p["team"], "side": p["side"], "role": p["role"],
                    "category": "tiri", "text": "Non fa 2+ tiri da",
                    "media": p["shots_avg"], "ritardo": d["shot2"], "sample": d["shot_games"],
                    "score": round(p["shots_avg"] * d["shot2"], 2),
                })
            if p["sot_avg"] >= 0.5 and d.get("sot1", 0) >= 2:
                items.append({
                    "player": p["name"], "team": p["team"], "side": p["side"], "role": p["role"],
                    "category": "tiri", "text": "Non tira in porta da",
                    "media": p["sot_avg"], "ritardo": d["sot1"], "sample": d["shot_games"],
                    "score": round(p["sot_avg"] * d["sot1"] * 1.4, 2),
                })

        if d.get("goal", 0) >= 2 and (p["goals_avg"] >= 0.20 or (p["role"] == "A" and p["shots_avg"] >= 1.2)):
            items.append({
                "player": p["name"], "team": p["team"], "side": p["side"], "role": p["role"],
                "category": "goal", "text": "Non segna da",
                "media": p["goals_avg"], "ritardo": d["goal"], "sample": g_cnt,
                "score": round(max(p["goals_avg"], 0.18) * d["goal"] * 2.0, 2),
            })

    items.sort(key=lambda x: (x["score"], x["ritardo"]), reverse=True)
    return items[:24]


# --- 7. ENDPOINT CALCIO ---
@app.get("/")
def serve_frontend():
    return FileResponse("index.html", headers={"Cache-Control": "no-store, no-cache, must-revalidate"})


@app.get("/api/sync")
def api_sync():
    res = sync_football_data(force=False)
    return {"status": "ok", **res}


@app.get("/api/football/upcoming")
def api_football_upcoming():
    conn = sqlite3.connect("quantbet.db")
    tiers = compute_league_tiers(conn)
    rows = conn.execute(
        "SELECT fixture_id, league_id, league_name, date, home_team, away_team, status, home_id, away_id FROM v2_football_upcoming ORDER BY date ASC"
    ).fetchall()

    matches = []
    for r in rows:
        fid, lid, lname, dt, h_name, a_name, st, hid, aid = r
        h_splits = get_venue_splits(conn, h_name, "home", tiers)
        a_splits = get_venue_splits(conn, a_name, "away", tiers)
        xg_h = round((h_splits["Tutte"]["gf"] + a_splits["Tutte"]["ga"]) / 2, 2)
        xg_a = round((a_splits["Tutte"]["gf"] + h_splits["Tutte"]["ga"]) / 2, 2)
        matches.append({
            "id": fid, "league_id": lid, "league_name": lname, "date": dt, "status": st,
            "home": h_name, "away": a_name, "home_id": hid, "away_id": aid,
            "home_tier": tiers.get(h_name, "Medie"), "away_tier": tiers.get(a_name, "Medie"),
            "xg_home": xg_h, "xg_away": xg_a,
            "sample_home": h_splits["Tutte"]["n"], "sample_away": a_splits["Tutte"]["n"],
            "splits": {"home": h_splits, "away": a_splits},
        })
    conn.close()
    return {"matches": matches}

@app.get("/api/referees")
def api_referees():
    return {
        "referees": [
            {"name": k.title(), "overall": v["overall"], "uefa": v["uefa"], "dom": v["dom"]}
            for k, v in sorted(REFEREE_DB.items())
        ]
    }


@app.get("/api/football/match/{fixture_id}/details")
def api_football_match_details(fixture_id: str):
    ck = f"match_details_v9_{fixture_id}"
    cached = cache_get(ck, 10800)
    if cached is not None:
        return cached

    conn = sqlite3.connect("quantbet.db")
    row = conn.execute(
        """
        SELECT league_id, league_name, date, home_team, away_team, home_id, away_id,
               espn_event_id, espn_home_id, espn_away_id, referee_name
        FROM v2_football_upcoming WHERE fixture_id = ?
        """,
        (fixture_id,),
    ).fetchone()
    if not row:
        conn.close()
        return {"error": "not_found", "home_starters": [], "away_starters": [], "delays": [], "card_analysis": [], "scorers": {"candidates": []}}

    lid, lname, dt_iso, h_name, a_name, hid, aid, espn_ev_id, espn_h_id, espn_a_id, fd_ref = row
    tiers = compute_league_tiers(conn)
    h_sp = get_venue_splits(conn, h_name, "home", tiers)["Tutte"]
    a_sp = get_venue_splits(conn, a_name, "away", tiers)["Tutte"]
    xg_h = round((h_sp["gf"] + a_sp["ga"]) / 2, 2)
    xg_a = round((a_sp["gf"] + h_sp["ga"]) / 2, 2)
    h_tier = tiers.get(h_name, "Medie")
    a_tier = tiers.get(a_name, "Medie")
    conn.close()

    # Cerca il match su Sofascore (arbitro + stats Europa League + lineups)
    sofa_ev = find_sofascore_event(dt_iso, h_name, a_name)
    if not fd_ref:
        fd_ref = find_referee_from_open_apis(fixture_id, lid, dt_iso, h_name, a_name, espn_ev_id)
    referee = get_referee_profile(lid, lname, sofa_ev, fd_ref, espn_ev_id)

    def load_side(team_name, fd_id, known_espn_id, side):
        roster, espn_lbl, sofa_lineup = get_team_player_analytics(team_name, lid, known_espn_id, sofa_ev, side)

        if not roster and fd_id and FOOTBALL_DATA_TOKEN and "INCOLLA_QUI" not in FOOTBALL_DATA_TOKEN:
            try:
                r = requests.get(f"https://api.football-data.org/v4/teams/{fd_id}", headers={"X-Auth-Token": FOOTBALL_DATA_TOKEN}, timeout=8)
                if r.status_code == 200:
                    for pl in r.json().get("squad", []):
                        nm = pl.get("name", "")
                        if nm:
                            pos_raw = pl.get("position", "")
                            roster.append({
                                "pid": norm_text(nm), "sofa_id": None,
                                "name": nm, "surname": norm_text(nm.split()[-1]), "role": map_role(pos_raw),
                                "pos_raw": pos_raw, "apps": 0, "starts": 0, "goals": 0, "cards": 0,
                                "goals_avg": 0.0, "shots_avg": 0.0, "sot_avg": 0.0,
                                "fouls_avg": 0.0, "fouls_drawn_avg": 0.0, "cards_avg": 0.0,
                                "saves_avg": 0.0, "ga_avg": 1.2, "clean_sheets": 0,
                                "recent_goals": 0, "recent_sot": 0.0, "recent_games": 0,
                                "fouls_tracked": False, "data_real": False, "probable": True, "delays": {},
                            })
            except Exception:
                pass

        online_tokens, online_src = scrape_online_probable_names(team_name, lid)
        xi, from_online = select_probable_xi(roster, online_tokens, sofa_lineup)
        if from_online and online_src:
            src_label = f"Probabili ({online_src}) + {espn_lbl}"
        elif from_online and sofa_lineup:
            src_label = f"Probabili (Sofascore) + {espn_lbl}"
        elif espn_lbl:
            src_label = f"Titolari Recenti + {espn_lbl}"
        else:
            src_label = "Rosa Ufficiale (Football-Data)"
        return xi, src_label

    with ThreadPoolExecutor(max_workers=2) as ex:
        f_h = ex.submit(load_side, h_name, hid, espn_h_id, "home")
        f_a = ex.submit(load_side, a_name, aid, espn_a_id, "away")
        h_xi, h_src = f_h.result()
        a_xi, a_src = f_a.result()

    card_analysis = build_card_analysis(h_name, a_name, h_xi, a_xi, xg_h, xg_a, referee)
    scorers = build_scorers_analysis(h_name, a_name, h_xi, a_xi, xg_h, xg_a, h_sp["ga"], a_sp["ga"], h_tier, a_tier)
    player_delays = build_player_delays(h_name, a_name, h_xi, a_xi)

    payload = {
        "fixture_id": fixture_id,
        "source_home": h_src,
        "source_away": a_src,
        "home_team": h_name,
        "away_team": a_name,
        "referee": referee,
        "home_starters": h_xi,
        "away_starters": a_xi,
        "card_analysis": card_analysis,
        "scorers": scorers,
        "delays": player_delays,
    }
    if h_xi or a_xi:
        cache_set(ck, payload)
    return payload


# --- 8. NBA REALE ---
def get_nba_team_stats(team_id: str):
    ck = f"nba_tstats_{team_id}"
    cached = cache_get(ck, 43200)
    if cached is not None:
        return cached
    stats = {"ppg": 113.5, "rpg": 43.8, "apg": 26.0, "tpm": 13.2}
    try:
        r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{team_id}/statistics", headers=HEADERS, timeout=7)
        if r.status_code == 200:
            cats = r.json().get("results", {}).get("stats", {}).get("categories", [])
            m = {}
            for cat in cats:
                for st in cat.get("stats", []):
                    m[st.get("name")] = _to_float(st.get("value"))
            if m.get("avgPoints"):
                stats = {
                    "ppg": round(m.get("avgPoints", 113.5), 1),
                    "rpg": round(m.get("avgRebounds", 43.8), 1),
                    "apg": round(m.get("avgAssists", 26.0), 1),
                    "tpm": round(m.get("avgThreePointFieldGoalsMade", 13.2), 1),
                }
                cache_set(ck, stats)
    except Exception:
        pass
    return stats


@app.get("/api/nba/today")
def api_nba_today():
    cached = cache_get("nba_board_v2", 600)
    if cached is not None:
        return cached

    dates = [(datetime.now() + timedelta(days=d)).strftime("%Y%m%d") for d in (0, 1, 2)]
    matches, seen = [], set()

    def pull_dates(dlist, allow_finished=False):
        for d in dlist:
            try:
                r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={d}", headers=HEADERS, timeout=8)
                if r.status_code != 200:
                    continue
                for ev in r.json().get("events", []):
                    gid = str(ev["id"])
                    if gid in seen:
                        continue
                    comp = ev["competitions"][0]
                    state = comp["status"]["type"]["state"]
                    if state == "post" and not allow_finished:
                        continue
                    seen.add(gid)
                    home = next(t for t in comp["competitors"] if t["homeAway"] == "home")
                    away = next(t for t in comp["competitors"] if t["homeAway"] == "away")
                    h_id, a_id = str(home["team"]["id"]), str(away["team"]["id"])
                    h_st, a_st = get_nba_team_stats(h_id), get_nba_team_stats(a_id)
                    h_rec = (home.get("records") or [{}])[0].get("summary", "-")
                    a_rec = (away.get("records") or [{}])[0].get("summary", "-")
                    exp_h, exp_a = round(h_st["ppg"] + 1.4, 1), round(a_st["ppg"] - 1.2, 1)
                    dt_it = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone().strftime("%d/%m %H:%M")

                    matches.append({
                        "game_id": gid,
                        "status": comp["status"]["type"].get("shortDetail") if state != "pre" else dt_it,
                        "live": state == "in", "finished": state == "post",
                        "home": home["team"]["shortDisplayName"], "away": away["team"]["shortDisplayName"],
                        "home_abbr": home["team"].get("abbreviation", "HOM"), "away_abbr": away["team"].get("abbreviation", "AWY"),
                        "home_id": h_id, "away_id": a_id,
                        "home_record": h_rec, "away_record": a_rec,
                        "home_score": int(home.get("score") or 0), "away_score": int(away.get("score") or 0),
                        "home_stats": h_st, "away_stats": a_st,
                        "expected": {"home_pts": exp_h, "away_pts": exp_a, "total": round(exp_h + exp_a, 1), "spread": round(exp_h - exp_a, 1)},
                    })
            except Exception as e:
                print(f"[!] Errore NBA {d}: {e}")

    pull_dates(dates, allow_finished=False)
    note = "Partite NBA in programma (stanotte e prossimi 2 giorni)"
    if not matches:
        pull_dates([(datetime.now() - timedelta(days=1)).strftime("%Y%m%d")], allow_finished=True)
        note = "Giorno di pausa NBA: mostrati gli ultimi risultati conclusi"

    res = {"note": note, "matches": matches[:12]}
    if matches:
        cache_set("nba_board_v2", res)
    return res


@app.get("/api/nba/match/{game_id}/details")
def api_nba_match_details(game_id: str):
    ck = f"nba_match_det_{game_id}"
    cached = cache_get(ck, 3600)
    if cached is not None:
        return cached

    injuries, leaders = [], []
    try:
        r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={game_id}", headers=HEADERS, timeout=8)
        if r.status_code == 200:
            data = r.json()
            for blk in data.get("injuries", []):
                tname = blk.get("team", {}).get("shortDisplayName", "")
                for inj in blk.get("injuries", []):
                    ath = inj.get("athlete", {})
                    injuries.append({
                        "team": tname, "player": ath.get("displayName", ""),
                        "status": inj.get("status", "Out"), "detail": (inj.get("details") or {}).get("type", ""),
                    })
            for blk in data.get("leaders", []):
                tname = blk.get("team", {}).get("shortDisplayName", "")
                for lcat in blk.get("leaders", []):
                    cat_name = lcat.get("displayName", "")
                    for entry in lcat.get("leaders", [])[:2]:
                        ath = entry.get("athlete", {})
                        leaders.append({
                            "team": tname, "player": ath.get("displayName", ""),
                            "pos": (ath.get("position") or {}).get("abbreviation", ""),
                            "category": cat_name, "value": entry.get("displayValue", ""),
                        })
    except Exception as e:
        print(f"[!] Errore NBA details {game_id}: {e}")

    res = {"game_id": game_id, "leaders": leaders, "injuries": injuries[:12]}
    cache_set(ck, res)
    return res


# --- 9. TENNIS ATP TOP 100 ---
@app.get("/api/tennis/today")
def api_tennis_today():
    cached = cache_get("tennis_board_v2", 1800)
    if cached is not None:
        return cached

    matches, off_season = [], False
    try:
        r = requests.get("https://site.api.espn.com/apis/site/v2/sports/tennis/atp/scoreboard", headers=HEADERS, timeout=8)
        if r.status_code == 200:
            for ev in r.json().get("events", []):
                tourney = ev.get("name", "ATP Tour")
                for grp in ev.get("groupings", []):
                    for comp in grp.get("competitions", []):
                        st = comp["status"]["type"]["state"]
                        pls = comp.get("competitors", [])
                        if len(pls) < 2:
                            continue
                        matches.append({
                            "id": str(comp.get("id")), "tournament": tourney, "surface": "Cemento",
                            "status": comp["status"]["type"].get("shortDetail", "ATP"),
                            "live": st == "in", "finished": st == "post",
                            "p1": (pls[0].get("athlete") or {}).get("displayName", "Player 1"),
                            "p2": (pls[1].get("athlete") or {}).get("displayName", "Player 2"),
                        })
    except Exception:
        pass

    if not matches:
        off_season = True
        for back in (2, 4, 6, 8):
            d = (datetime.now() - timedelta(days=back)).strftime("%Y%m%d")
            try:
                r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/tennis/atp/scoreboard?dates={d}", headers=HEADERS, timeout=6)
                if r.status_code == 200:
                    for ev in r.json().get("events", []):
                        tourney = ev.get("name", "ATP Tour")
                        for grp in ev.get("groupings", []):
                            for comp in grp.get("competitions", []):
                                pls = comp.get("competitors", [])
                                if len(pls) < 2:
                                    continue
                                p1 = (pls[0].get("athlete") or {}).get("displayName", "")
                                p2 = (pls[1].get("athlete") or {}).get("displayName", "")
                                if p1 and p2:
                                    matches.append({
                                        "id": str(comp.get("id")), "tournament": tourney, "surface": "Cemento",
                                        "status": "Concluso", "live": False, "finished": True, "p1": p1, "p2": p2,
                                    })
                    if matches:
                        break
            except Exception:
                pass

    msg = (
        "Circuito ATP Top 100 in pausa stagionale (fine novembre): usa il Simulatore Testa a Testa Top 100 qui sotto."
        if off_season else "Match ATP Top 100 attivi"
    )
    res = {"off_season": off_season, "status_msg": msg, "matches": matches[:10], "top_players": ATP_TOP_PLAYERS}
    cache_set("tennis_board_v2", res)
    return res


# --- AVVIO PROTETTO ANTI-429 ---
init_db()
if not cache_get("last_sync_v6_done", 1800):
    sync_football_data(force=True)
    cache_set("last_sync_v6_done", {"ts": time.time()})
else:
    print("[i] Dati calcio già aggiornati di recente. Avvio rapido anti-429.")

scheduler = BackgroundScheduler()
scheduler.add_job(sync_football_data, "cron", hour=7, minute=0)
scheduler.add_job(sync_football_data, "cron", hour=23, minute=30)
scheduler.start()