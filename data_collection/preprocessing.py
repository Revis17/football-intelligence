"""Cleaning / deduplication shared by importers and the UI."""
from __future__ import annotations

import pandas as pd

# Same-club name variants across provider files/seasons -> canonical name.
# (Discovered by token-skeleton clustering of the imported team names;
# applied on every import so history stays merged per club.)
TEAM_ALIASES = {'1.FC Slovácko': '1. FC Slovácko', '1899 Hoffenheim': 'TSG 1899 Hoffenheim', 'AEK': 'AEK Athen', 'AS Monaco': 'AS Monaco FC', 'AZ': 'AZ Alkmaar', 'Aberdeen': 'Aberdeen FC', 'Académico de Viseu FC': 'Académico de Viseu', 'Ajax Amsterdam': 'AFC Ajax', 'Alavés': 'Deportivo Alavés', 'Alverca': 'FC Alverca', 'Anderlecht': 'RSC Anderlecht', 'Angers': 'Angers SCO', 'Arouca': 'FC Arouca', 'Arsenal': 'Arsenal FC', 'Aston Villa': 'Aston Villa FC', 'Atalanta': 'Atalanta BC', 'Atiker Konyaspor': 'Konyaspor', 'Atlético Madrid': 'Club Atlético de Madrid', 'Atlético de Madrid': 'Club Atlético de Madrid', 'Auxerre': 'AJ Auxerre', 'Aytemiz Alanyaspor': 'Alanyaspor', 'Barcelona': 'FC Barcelona', 'Bayer Leverkusen': 'Bayer 04 Leverkusen', 'Benfica': 'Sport Lisboa e Benfica', 'Birmingham City': 'Birmingham City FC', 'Blackburn Rovers': 'Blackburn Rovers FC', 'Bohemians 1905': 'Bohemians Praha 1905', 'Bologna': 'Bologna FC 1909', 'Bolton Wanderers FC': 'Bolton Wanderers', 'Bournemouth': 'AFC Bournemouth', 'Braga': 'Sporting Clube de Braga', 'Brentford': 'Brentford FC', 'Brighton & Hove Albion': 'Brighton & Hove Albion FC', 'Bristol City': 'Bristol City FC', 'Burnley': 'Burnley FC', 'Cagliari': 'Cagliari Calcio', 'Cardiff City': 'Cardiff City FC', 'Casa Pia': 'Casa Pia AC', 'Celta Vigo': 'RC Celta de Vigo', 'Celtic': 'Celtic FC', 'Charlton Athletic': 'Charlton Athletic FC', 'Chelsea': 'Chelsea FC', 'Club Brugge': 'Club Brugge KV', 'Como': 'Como 1907', 'Coventry City': 'Coventry City FC', 'Cremonese': 'US Cremonese', 'Crvena Zvezda': 'FK Crvena Zvezda', 'Crystal Palace': 'Crystal Palace FC', 'Derby County': 'Derby County FC', 'Dundee': 'Dundee FC', 'Elche': 'Elche CF', 'Espanyol': 'RCD Espanyol de Barcelona', 'Estoril': 'GD Estoril Praia', 'Estrela': 'CF Estrela da Amadora', 'Everton': 'Everton FC', 'Excelsior': 'SBV Excelsior', 'FC Basel': 'FC Basel 1893', 'FC Blau Weiß Linz': 'Blau-Weiß Linz', 'FC Fastav Zlín': 'FC Zlín', 'FC Salzburg': 'RB Salzburg', "FC Twente '65": 'FC Twente', 'FC Universitatea Craiova': 'CS Universitatea Craiova', 'Falkirk': 'Falkirk FC', 'Feyenoord': 'Feyenoord Rotterdam', 'Fiorentina': 'ACF Fiorentina', 'Frosinone': 'Frosinone Calcio', 'Fulham': 'Fulham FC', 'GNK Dinamo Zagreb': 'Dinamo Zagreb', 'Galatasaray SK': 'Galatasaray', 'Genoa': 'Genoa CFC', 'Getafe': 'Getafe CF', 'Gil Vicente': 'Gil Vicente FC', 'Heerenveen': 'SC Heerenveen', 'Hellas Verona': 'Hellas Verona FC', 'Hibernian': 'Hibernian FC', 'Hull City': 'Hull City AFC', 'Internazionale': 'FC Internazionale Milano', 'Ipswich Town': 'Ipswich Town FC', 'Juventus': 'Juventus FC', 'Kilmarnock': 'Kilmarnock FC', 'LASK': 'LASK Linz', 'Lazio': 'SS Lazio', 'Le Havre': 'Le Havre AC', 'Le Mans': 'Le Mans FC', 'Lecce': 'US Lecce', 'Leeds United': 'Leeds United FC', 'Levante': 'Levante UD', 'Lille': 'Lille OSC', 'Lincoln City FC': 'Lincoln City', 'Liverpool': 'Liverpool FC', 'Lorient': 'FC Lorient', 'Lugano': 'FC Lugano', 'Mainz': '1. FSV Mainz 05', 'Manchester City': 'Manchester City FC', 'Manchester United': 'Manchester United FC', 'Marseille': 'Olympique de Marseille', 'Middlesbrough': 'Middlesbrough FC', 'Milan': 'AC Milan', 'Millwall': 'Millwall FC', 'Monza': 'AC Monza', 'Moreirense': 'Moreirense FC', 'Motherwell': 'Motherwell FC', 'Málaga': 'Málaga CF', 'NEC': 'NEC Nijmegen', 'Napoli': 'SSC Napoli', 'Newcastle United': 'Newcastle United FC', 'Nice': 'OGC Nice', 'Norwich City': 'Norwich City FC', 'Nottingham Forest': 'Nottingham Forest FC', 'OFI': 'OFI Crete', 'Olympique Marseille': 'Olympique de Marseille', 'Osasuna': 'CA Osasuna', 'PAOK': 'PAOK Saloniki', 'PSV': 'PSV Eindhoven', 'Paris Saint-Germain': 'Paris Saint-Germain FC', 'Parma': 'Parma Calcio 1913', 'Pisa': 'Pisa SC', 'Portsmouth': 'Portsmouth FC', 'Preston North End': 'Preston North End FC', 'Qarabağ Ağdam FK': 'Qarabağ FK', 'Queens Park Rangers': 'Queens Park Rangers FC', 'RC Celta': 'RC Celta de Vigo', 'RC Deportivo La Coruña': 'Deportivo La Coruña', 'RC Lens': 'Lens', 'RCD Espanyol': 'RCD Espanyol de Barcelona', 'Racing Santander': 'Real Racing Club de Santander', 'Rangers': 'Rangers FC', 'Rayo Vallecano': 'Rayo Vallecano de Madrid', 'Real Betis': 'Real Betis Balompié', 'Real Madrid': 'Real Madrid CF', 'Real Madrid C.F.': 'Real Madrid CF', 'Real Sociedad': 'Real Sociedad B', 'Real Valladolid': 'Real Valladolid CF', 'Rio Ave': 'Rio Ave FC', 'SC Cambuur-Leeuwarden': 'SC Cambuur', 'SV 07 Elversberg': 'SV Elversberg', 'Santa Clara': 'CD Santa Clara', 'Sassuolo': 'US Sassuolo Calcio', 'Sassuolo Calcio': 'US Sassuolo Calcio', 'Schalke 04': 'FC Schalke 04', 'Sevilla': 'Sevilla FC', 'Shakhtar Donetsk': 'FK Shakhtar Donetsk', 'Sheffield United': 'Sheffield United FC', 'Slavia Praha': 'SK Slavia Praha', 'Slovan Bratislava': 'ŠK Slovan Bratislava', 'Southampton': 'Southampton FC', 'Sparta Praha': 'AC Sparta Praha', 'Sporting Braga': 'Sporting Clube de Braga', 'St. Mirren': 'St. Mirren FC', 'St. Pauli': 'FC St. Pauli', 'Stade Brestois': 'Stade Brestois 29', 'Stade Rennais': 'Stade Rennais FC 1901', 'Stoke City': 'Stoke City FC', 'Strasbourg': 'RC Strasbourg Alsace', 'Sturm Graz': 'SK Sturm Graz', 'Sunderland AFC': 'Sunderland', 'Swansea City': 'Swansea City AFC', 'TSG Hoffenheim': 'TSG 1899 Hoffenheim', 'Telstar': 'Telstar 1963', 'Torino': 'Torino FC', 'Tottenham Hotspur': 'Tottenham Hotspur FC', 'Toulouse': 'Toulouse FC', 'Troyes': 'ESTAC Troyes', 'Udinese': 'Udinese Calcio', 'Union Berlin': '1. FC Union Berlin', 'Union Saint-Gilloise': 'Royale Union Saint-Gilloise', 'Valencia': 'Valencia CF', 'Venezia': 'Venezia FC', 'VfL Bochum': 'VfL Bochum 1848', 'Villarreal': 'Villarreal CF', 'Volos': 'Volos NFC', 'Watford': 'Watford FC', 'Werder Bremen': 'SV Werder Bremen', 'West Bromwich Albion': 'West Bromwich Albion FC', 'West Ham United': 'West Ham United FC', 'Willem II': 'Willem II Tilburg', 'Wolfsburg': 'VfL Wolfsburg', 'Wolverhampton Wanderers': 'Wolverhampton Wanderers FC', 'Wrexham': 'Wrexham AFC', 'Young Boys': 'BSC Young Boys', 'a.e.t. (2-2, 1-1) Brescia Calcio': 'Brescia Calcio'}


def clean_matches(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or len(df) == 0:
        return df
    d = df.copy()
    if "league" in d.columns:
        from data_collection.european_leagues import normalize_league
        d["league"] = d["league"].apply(normalize_league)
    d["date"] = pd.to_datetime(d["date"], errors="coerce")
    d = d.dropna(subset=["date", "home_team", "away_team", "home_goals", "away_goals"])
    d["home_team"] = d["home_team"].astype(str).str.strip().replace(TEAM_ALIASES)
    d["away_team"] = d["away_team"].astype(str).str.strip().replace(TEAM_ALIASES)
    d = d[d["home_team"].str.lower() != d["away_team"].str.lower()]
    d["home_goals"] = d["home_goals"].astype(int)
    d["away_goals"] = d["away_goals"].astype(int)
    # Impossible half-time values (HT > FT) are source errors: treat the HT
    # value as missing rather than inventing a correction. Full-time stands.
    for ht_col, ft_col in [("home_ht_goals", "home_goals"), ("away_ht_goals", "away_goals")]:
        if ht_col in d.columns:
            d[ht_col] = pd.to_numeric(d[ht_col], errors="coerce")
            d.loc[d[ht_col] > d[ft_col], ht_col] = pd.NA
    d = d.sort_values("date").drop_duplicates(
        subset=["date", "home_team", "away_team", "league"], keep="first")
    return d.reset_index(drop=True)


def team_list(df: pd.DataFrame) -> list[str]:
    if df is None or len(df) == 0:
        return []
    return sorted(set(df["home_team"].astype(str)) | set(df["away_team"].astype(str)))


def league_list(df: pd.DataFrame) -> list[str]:
    if df is None or len(df) == 0 or "league" not in df.columns:
        return []
    return sorted(df["league"].astype(str).unique())
