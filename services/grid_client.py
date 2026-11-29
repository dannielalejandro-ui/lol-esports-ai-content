"""Client for the GRID esports Open Access GraphQL APIs."""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

import pandas as pd
import requests

try:
    from config.constants import (
        GRID_ENDPOINT,
        SERIES_STATE_ENDPOINT,
        RATE_LIMIT_DELAY,
    )
except ImportError:  # pragma: no cover - fallback for non-package execution
    GRID_ENDPOINT = "https://api-op.grid.gg/central-data/graphql"
    SERIES_STATE_ENDPOINT = "https://api-op.grid.gg/live-data-feed/series-state/graphql"
    RATE_LIMIT_DELAY = 3.5


class GridEsportsClient:
    """Thin wrapper around the GRID Open Access GraphQL endpoints."""

    def __init__(self, api_key: Optional[str] = None) -> None:
        self.api_key = api_key if api_key is not None else os.getenv("GRID_API_KEY")
        self.headers: Dict[str, str] = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key or "",
        }

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #
    def _post(
        self,
        url: str,
        query: str,
        variables: Optional[Dict[str, Any]] = None,
        max_retries: int = 5,
    ) -> requests.Response:
        """POST a GraphQL query, retrying automatically on HTTP 429."""
        payload: Dict[str, Any] = {"query": query}
        if variables is not None:
            payload["variables"] = variables

        for _ in range(max_retries):
            response = requests.post(
                url, json=payload, headers=self.headers, timeout=30
            )
            if response.status_code == 429:
                retry_after = None
                headers = getattr(response, "headers", None)
                if headers is not None and hasattr(headers, "get"):
                    retry_after = headers.get("Retry-After")
                try:
                    delay = float(retry_after)  # type: ignore[arg-type]
                except (TypeError, ValueError):
                    delay = RATE_LIMIT_DELAY
                time.sleep(delay)
                continue

            response.raise_for_status()
            return response

        raise requests.HTTPError(
            "Max retries exceeded due to rate limiting (HTTP 429)."
        )

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    def fetch_series_details(self, series_id: str) -> Dict[str, Any]:
        """Fetch tournament metadata and teams for a given series id."""
        query = """
        query SeriesDetails($seriesId: ID!) {
            allSeries(filter: { id: { equals: $seriesId } }) {
                edges {
                    node {
                        id
                        tournament {
                            id
                            name
                        }
                        teams {
                            baseInfo {
                                id
                                name
                            }
                        }
                    }
                }
            }
        }
        """
        response = self._post(
            GRID_ENDPOINT, query, {"seriesId": series_id}
        )
        return response.json()

    def fetch_series_state(self, series_id: str) -> Dict[str, Any]:
        """Fetch the series state, including final score and game ids."""
        query = """
        query SeriesState($seriesId: ID!) {
            seriesState(id: $seriesId) {
                id
                finished
                teams {
                    id
                    name
                    score
                    won
                }
                games {
                    id
                    sequenceNumber
                    finished
                    teams {
                        id
                        name
                        score
                        won
                        players {
                            id
                            name
                            kills
                            deaths
                            assists
                            killAssistsGiven
                            money
                            goldEarned
                            totalDamageDealtToChampions
                        }
                    }
                }
            }
        }
        """
        response = self._post(
            SERIES_STATE_ENDPOINT, query, {"seriesId": series_id}
        )
        return response.json()

    # ------------------------------------------------------------------ #
    # Parsing helpers
    # ------------------------------------------------------------------ #
    @staticmethod
    def _first_present(mapping: Dict[str, Any], *keys: str) -> Any:
        for key in keys:
            if key in mapping and mapping[key] is not None:
                return mapping[key]
        return None

    @staticmethod
    def _extract_series_state(state_data: Any) -> Dict[str, Any]:
        if isinstance(state_data, list):
            return {"games": state_data}
        if not isinstance(state_data, dict):
            return {}

        if "seriesState" in state_data and isinstance(
            state_data["seriesState"], dict
        ):
            return state_data["seriesState"]

        data = state_data.get("data")
        if isinstance(data, dict):
            if "seriesState" in data and isinstance(data["seriesState"], dict):
                return data["seriesState"]
            # Handle double-nested wrappers (data.data.seriesState).
            nested = data.get("data")
            if isinstance(nested, dict):
                if "seriesState" in nested and isinstance(
                    nested["seriesState"], dict
                ):
                    return nested["seriesState"]
                if "games" in nested or "teams" in nested:
                    return nested
            if "games" in data or "teams" in data:
                return data

        if "games" in state_data or "teams" in state_data:
            return state_data

        return state_data

    @staticmethod
    def extract_player_stats(state_data: Any) -> pd.DataFrame:
        """Extract per-player stats from a Series State response.

        Returns a DataFrame with the columns: ``player_name``, ``team``,
        ``kills``, ``deaths``, ``assists``, ``gold_earned`` and
        ``total_damage_dealt_to_champions``. Missing values become ``None``.
        """
        columns = [
            "player_name",
            "team",
            "kills",
            "deaths",
            "assists",
            "gold_earned",
            "total_damage_dealt_to_champions",
        ]

        series_state = GridEsportsClient._extract_series_state(state_data)
        games: List[Any]
        if isinstance(series_state, dict):
            games = series_state.get("games") or []
        else:
            games = []

        if not games and isinstance(series_state, dict) and "teams" in series_state:
            # Allow a single game-like object without a "games" key.
            games = [series_state]

        rows: List[Dict[str, Any]] = []
        for game in games:
            if not isinstance(game, dict):
                continue
            for team in game.get("teams", []) or []:
                if not isinstance(team, dict):
                    continue
                team_name = GridEsportsClient._first_present(
                    team, "name", "teamName", "team_name"
                )
                # Fall back to baseInfo.name when present.
                if team_name is None and isinstance(team.get("baseInfo"), dict):
                    team_name = team["baseInfo"].get("name")

                for player in team.get("players", []) or []:
                    if not isinstance(player, dict):
                        continue
                    player_name = GridEsportsClient._first_present(
                        player,
                        "player_name",
                        "playerName",
                        "name",
                        "nickname",
                        "summonerName",
                    )
                    if player_name is None and isinstance(player.get("baseInfo"), dict):
                        player_name = player["baseInfo"].get("name")

                    # Prefer an explicit team on the player when available.
                    resolved_team = team_name
                    if resolved_team is None:
                        resolved_team = GridEsportsClient._first_present(
                            player, "team", "teamName", "team_name"
                        )

                    rows.append(
                        {
                            "player_name": player_name,
                            "team": resolved_team,
                            "kills": GridEsportsClient._first_present(player, "kills"),
                            "deaths": GridEsportsClient._first_present(player, "deaths"),
                            "assists": GridEsportsClient._first_present(
                                player,
                                "assists",
                                "killAssistsGiven",
                                "kill_assists_given",
                                "assistsCount",
                            ),
                            "gold_earned": GridEsportsClient._first_present(
                                player,
                                "gold_earned",
                                "goldEarned",
                                "gold",
                                "money",
                                "totalGold",
                            ),
                            "total_damage_dealt_to_champions": GridEsportsClient._first_present(
                                player,
                                "total_damage_dealt_to_champions",
                                "totalDamageDealtToChampions",
                                "damageDealtToChampions",
                                "totalDamageDealt",
                            ),
                        }
                    )

        return pd.DataFrame(rows, columns=columns)

# Re-export analysis helpers for convenience.
try:
    from .content_service import calculate_match_highlights, generate_social_thread  # noqa: E402
except ImportError:  # pragma: no cover
    try:
        from content_service import calculate_match_highlights, generate_social_thread  # noqa: E402
    except ImportError:
        pass
