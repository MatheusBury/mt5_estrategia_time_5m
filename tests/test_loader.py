import pandas as pd
import pytest

from src.data.loader import validate_m5_schema


def _make_m5_df():
    idx = pd.date_range("2024-01-01", periods=10, freq="5min", tz="UTC")
    df = pd.DataFrame(
        {
            "Open": [10.0] * 10,
            "High": [11.0] * 10,
            "Low": [9.0] * 10,
            "Close": [10.5] * 10,
            "Tick_volume": [100] * 10,
        },
        index=idx,
    )
    df.index.name = "time"
    return df


def test_validate_valid_m5():
    df = _make_m5_df()
    validate_m5_schema(df)


def test_validate_missing_columns():
    df = _make_m5_df().drop(columns=["High"])
    with pytest.raises(ValueError, match="Colunas ausentes"):
        validate_m5_schema(df)


def test_validate_no_timezone():
    df = _make_m5_df()
    df.index = df.index.tz_localize(None)
    with pytest.raises(ValueError, match="timezone-aware"):
        validate_m5_schema(df)


def test_validate_bad_index_name():
    df = _make_m5_df()
    df.index.name = "date"
    with pytest.raises(ValueError, match="Index deve ser 'time'"):
        validate_m5_schema(df)


def test_list_available_nonexistent():
    from src.data.loader import list_available

    result = list_available("nonexistent_universe")
    assert result == []
