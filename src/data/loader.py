import logging
from pathlib import Path

import pandas as pd

from src.common.types import DATA_SOURCE, M5_COLUMNS

logger = logging.getLogger(__name__)

M5_BASE = Path(DATA_SOURCE) / "intraday"

UNIVERSE_PATHS = {
    "avista": M5_BASE / "avista" / "M5",
    "bmf_cont": M5_BASE / "bmf_cont" / "M5",
    "indices": M5_BASE / "indices" / "M5",
}


def validate_m5_schema(df: pd.DataFrame) -> None:
    missing = M5_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Colunas ausentes no schema M5: {missing}")
    if df.index.name != "time":
        raise ValueError("Index deve ser 'time' (datetime)")
    if df.index.tz is None:
        raise ValueError("Index time deve ser timezone-aware (UTC)")


def load_symbol(universe: str, symbol: str) -> pd.DataFrame:
    path = UNIVERSE_PATHS[universe] / f"{symbol}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"Dado não encontrado: {path}")
    df = pd.read_parquet(path)
    if df.index.tz is None:
        df.index = df.index.tz_localize("UTC")
    validate_m5_schema(df)
    df = df.sort_index()
    logger.info(
        "Carregado %s/%s M5: %d linhas, %s a %s",
        universe,
        symbol,
        len(df),
        df.index[0],
        df.index[-1],
    )
    return df


def load_symbols(universe: str, symbols: list[str]) -> dict[str, pd.DataFrame]:
    return {s: load_symbol(universe, s) for s in symbols}


def list_available(universe: str) -> list[str]:
    p = UNIVERSE_PATHS.get(universe)
    if p is None or not p.exists():
        return []
    return [f.stem for f in sorted(p.glob("*.parquet"))]
