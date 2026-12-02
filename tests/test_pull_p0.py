"""P0 checks of the BigQuery TRON tables (plan 8.6 step 7). No network."""

from datetime import date

import pytest

from frostline.bq import QueryRefused
from frostline.pull.p0 import (
    DELAY_SQL,
    DOWNLOAD_SQL,
    SIZING_SQL,
    delay_window,
    expected_sample,
    shape,
    sizing_window,
)

USDT = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"


@pytest.mark.parametrize(
    "value",
    [USDT, USDT.lower(), "41a614f803b6fd780986a42c78ec9c7f77e6ded13c", "0x" + "ab" * 20],
)
def test_shape_describes_an_address_without_repeating_it(value):
    described = shape(value)
    assert value not in str(described)
    assert value[4:] not in str(described)
    assert described["length"] == len(value)


def test_shape_tells_the_address_formats_apart():
    assert shape(USDT)["charset"] == "base58"
    assert shape(USDT)["case"] == "mixed"
    assert shape(USDT.lower())["case"] == "lower"
    assert shape("41a614f803b6fd780986a42c78ec9c7f77e6ded13c")["charset"] == "hex"
    assert shape("0x" + "ab" * 20)["prefix"] == "0x"


def test_shape_walks_json_and_records_without_values():
    described = shape('{"from": "' + USDT + '", "value": "1000000"}')
    assert set(described["json_keys"]) == {"from", "value"}
    assert USDT not in str(described)
    record = shape({"to": USDT, "amount": 5})
    assert set(record["keys"]) == {"to", "amount"}


def test_shape_of_a_json_list_of_addresses_hides_them():
    hex_address = "0x" + "ab" * 20
    described = shape('["' + hex_address + '", "' + hex_address + '", "5"]')
    assert described["type"] == "json_list"
    assert hex_address not in str(described)


def test_sizing_month_is_one_whole_month_before_the_held_out_period():
    assert sizing_window("2025-09") == (date(2025, 9, 1), date(2025, 10, 1))
    assert sizing_window("2026-10") == (date(2026, 10, 1), date(2026, 11, 1))
    with pytest.raises(QueryRefused):
        sizing_window("2026-11")
    with pytest.raises(ValueError):
        sizing_window("September")


def test_sizing_reads_only_usdt_events_of_the_month_and_returns_aggregates():
    assert "address = @usdt" in SIZING_SQL
    assert "block_timestamp >= @start AND block_timestamp < @end" in SIZING_SQL
    final_select = SIZING_SQL.split("\nSELECT\n")[1]
    for raw in ("sender,", "receiver,", "wallet,"):
        assert raw not in final_select.replace("COUNT(DISTINCT sender)", "")


def test_the_download_test_returns_a_hashed_key_not_the_address():
    final_select = DOWNLOAD_SQL.split("\nSELECT ")[1]
    assert final_select.startswith("FARM_FINGERPRINT(s.wallet) AS wallet_key")
    assert "s.wallet," not in final_select.split("FROM")[0]


def test_expected_sample_scales_by_the_hash_rate():
    out = expected_sample(2_000_000, 50_000_000, 30_000_000, 0.005)
    assert out["sampled_wallets_per_month"] == 10_000
    assert out["sample_rows_before_guard_per_month"] == 250_000
    assert out["sample_rows_after_guard_per_month"] == 150_000
    assert out["sample_rows_before_guard_34_months_if_alike"] == 8_500_000


def test_the_delay_check_reads_timestamps_only():
    select = DELAY_SQL.split("FROM")[0]
    assert "MAX(block_timestamp)" in select
    assert select.replace("MAX(block_timestamp) AS latest", "").strip() == "SELECT"


def test_the_delay_window_starts_at_a_month_start_and_never_reads_wallet_data():
    start, end = delay_window(date(2026, 12, 2))
    assert start == date(2026, 12, 1)
    assert end == date(2026, 12, 3)
    start, end = delay_window(date(2026, 12, 2), months_back=1)
    assert start == date(2026, 11, 1)


def test_the_delay_window_is_refused_without_the_timestamps_only_exception():
    from frostline.bq import check_window

    start, end = delay_window(date(2026, 12, 2))
    with pytest.raises(QueryRefused):
        check_window(start, end)
