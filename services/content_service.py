"""Match analysis and AI content generation helpers."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional

import pandas as pd


def _numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def _kda(kills: Any, deaths: Any, assists: Any) -> float:
    k = 0 if pd.isna(kills) else float(kills)
    d = 0 if pd.isna(deaths) else float(deaths)
    a = 0 if pd.isna(assists) else float(assists)
    if d == 0:
        return float(k + a)
    return (k + a) / d


def calculate_match_highlights(player_stats_df: pd.DataFrame) -> Dict[str, Any]:
    """Identify MVP, top damage player and winning team from player stats."""
    if player_stats_df is None or player_stats_df.empty:
        return {
            "mvp": None,
            "mvp_name": None,
            "mvp_player": None,
            "mvp_kda": None,
            "mvp_stats": None,
            "most_damage": None,
            "most_damage_player": None,
            "top_damage": None,
            "top_damage_player": None,
            "top_damage_stats": None,
            "winning_team": None,
            "winner": None,
        }

    df = player_stats_df.copy()

    kills = _numeric(df.get("kills", pd.Series([0] * len(df))))
    deaths = _numeric(df.get("deaths", pd.Series([0] * len(df))))
    assists = _numeric(df.get("assists", pd.Series([0] * len(df))))
    damage = _numeric(
        df.get(
            "total_damage_dealt_to_champions",
            pd.Series([0] * len(df)),
        )
    )

    df["_kills"] = kills.fillna(0)
    df["_deaths"] = deaths.fillna(0)
    df["_assists"] = assists.fillna(0)
    df["_damage"] = damage.fillna(0)
    df["_kda"] = [
        _kda(k, d, a)
        for k, d, a in zip(df["_kills"], df["_deaths"], df["_assists"])
    ]

    mvp_idx = df["_kda"].idxmax()
    damage_idx = df["_damage"].idxmax()

    mvp_row = df.loc[mvp_idx]
    damage_row = df.loc[damage_idx]

    # Determine winning team. Prefer explicit result columns when present.
    winning_team = None
    result_columns = [
        "won",
        "win",
        "winner",
        "is_winner",
        "team_won",
        "result",
        "team_result",
    ]
    for col in result_columns:
        if col in df.columns:
            truthy = df[col].astype(str).str.lower().isin(
                {"true", "1", "yes", "win", "won", "victory"}
            )
            if truthy.any():
                winning_team = df.loc[truthy.idxmax(), "team"] if "team" in df.columns else None
                # Prefer the team with the most winning players.
                if "team" in df.columns:
                    winners = df.loc[truthy, "team"]
                    if not winners.empty:
                        winning_team = winners.mode().iloc[0]
                break

    if winning_team is None and "team" in df.columns:
        team_kills = df.groupby("team")["_kills"].sum()
        if not team_kills.empty:
            winning_team = team_kills.idxmax()

    mvp_name = mvp_row.get("player_name")
    damage_name = damage_row.get("player_name")

    mvp_stats = {
        "player_name": mvp_name,
        "team": mvp_row.get("team"),
        "kills": _to_none(mvp_row.get("kills")),
        "deaths": _to_none(mvp_row.get("deaths")),
        "assists": _to_none(mvp_row.get("assists")),
        "kda": float(mvp_row["_kda"]),
    }
    damage_stats = {
        "player_name": damage_name,
        "team": damage_row.get("team"),
        "total_damage_dealt_to_champions": _to_none(
            damage_row.get("total_damage_dealt_to_champions")
        ),
    }

    return {
        "mvp": mvp_name,
        "mvp_name": mvp_name,
        "mvp_player": mvp_name,
        "mvp_kda": float(mvp_row["_kda"]),
        "mvp_stats": mvp_stats,
        "most_damage": damage_name,
        "most_damage_player": damage_name,
        "top_damage": damage_name,
        "top_damage_player": damage_name,
        "top_damage_stats": damage_stats,
        "total_damage_dealt_to_champions": _to_none(
            damage_row.get("total_damage_dealt_to_champions")
        ),
        "winning_team": winning_team,
        "winner": winning_team,
        "winning_team_name": winning_team,
    }


def _to_none(value: Any) -> Any:
    if pd.isna(value):
        return None
    return value


SYSTEM_PROMPT = (
    "Eres un periodista experto en esports de League of Legends. Escribe un hilo "
    "de Twitter/X en español, con tono emocionante y analítico. Usa los datos "
    "proporcionados. REGLA ESTRICTA: No inventes estadísticas que no estén en "
    "los datos. No menciones apuestas ni cuotas. Incluye hashtags como "
    "#LoLEsports #Worlds2026 y atribuye los datos a GRID."
)


def _parse_tweets(content: str) -> List[str]:
    content = content.strip()
    # Try JSON first.
    try:
        parsed = json.loads(content)
        if isinstance(parsed, list):
            tweets = [str(x).strip() for x in parsed if str(x).strip()]
            if tweets:
                return tweets
    except json.JSONDecodeError:
        pass

    # Try to extract a JSON array embedded in the text.
    match = re.search(r"\[.*\]", content, re.DOTALL)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, list):
                tweets = [str(x).strip() for x in parsed if str(x).strip()]
                if tweets:
                    return tweets
        except json.JSONDecodeError:
            pass

    # Fallback: split by blank lines or numbered lines.
    lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
    tweets: List[str] = []
    current: List[str] = []
    for ln in lines:
        if re.match(r"^\d+[\.\)]\s*", ln):
            if current:
                tweets.append(" ".join(current).strip())
                current = []
            current.append(re.sub(r"^\d+[\.\)]\s*", "", ln))
        else:
            current.append(ln)
    if current:
        tweets.append(" ".join(current).strip())

    if not tweets:
        tweets = [content]

    # Remove common "Tweet 1:" prefixes.
    cleaned = []
    for t in tweets:
        t = re.sub(r"^(tuit|tweet)\s*\d+\s*[:\-]\s*", "", t, flags=re.I)
        cleaned.append(t.strip())
    return cleaned


def generate_social_thread(
    highlights: Dict[str, Any],
    match_metadata: Dict[str, Any],
    llm_client: Any,
) -> List[str]:
    """Generate a 3-4 tweet thread using an OpenAI-compatible client."""
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    user_prompt = (
        "Genera un hilo de 3 a 4 tuits en español. Cada tuit debe tener máximo "
        "280 caracteres. Devuelve únicamente un array JSON de strings, sin texto "
        "adicional.\n\n"
        f"Highlights: {json.dumps(highlights, ensure_ascii=False, default=str)}\n"
        f"Match metadata: {json.dumps(match_metadata, ensure_ascii=False, default=str)}\n"
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    response = llm_client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0.7,
    )

    content = ""
    try:
        content = response.choices[0].message.content or ""
    except Exception:
        try:
            content = response["choices"][0]["message"]["content"] or ""
        except Exception:
            content = str(response)

    tweets = _parse_tweets(content)
    # Keep within 3-4 tweets when possible.
    if len(tweets) > 4:
        tweets = tweets[:4]
    # Truncate to 280 chars.
    tweets = [t[:280] for t in tweets]
    return tweets