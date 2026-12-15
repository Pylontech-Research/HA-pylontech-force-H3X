"""Tests for the persisted daily and monthly energy views."""

from __future__ import annotations

import importlib
import sys
import types
import unittest
from datetime import datetime, timedelta

from _ha_stub import StubStore, install_home_assistant_stubs
from _helpers import COMPONENT_PATH

PACKAGE_NAME = "fh3x_period_stats_test_package"
ENTRY_ID = "entry-1"
START = datetime(2026, 3, 1, 12, 0)
STORAGE_KEY = f"pylontech_fh3x.periods.{ENTRY_ID}"
BATTERY_CHARGE = "battery_charge_energy"
DAILY_BATTERY_CHARGE = "daily_battery_charge_energy"
MONTHLY_BATTERY_CHARGE = "monthly_battery_charge_energy"

STUBS = install_home_assistant_stubs(START)

_package = types.ModuleType(PACKAGE_NAME)
_package.__path__ = [str(COMPONENT_PATH)]
sys.modules[PACKAGE_NAME] = _package
PERIOD_STATS = importlib.import_module(f"{PACKAGE_NAME}.period_stats")


class TestPeriodEnergyTracker(unittest.IsolatedAsyncioTestCase):
    """Verify the persisted period baselines and the derived values."""

    def _tracker(self):
        STUBS.clock.now = START
        tracker = PERIOD_STATS.PeriodEnergyTracker(object(), ENTRY_ID)
        store: StubStore = STUBS.stores[-1]
        self.assertEqual(store.key, STORAGE_KEY)
        return tracker, store

    async def test_first_sample_publishes_zero_deltas(self) -> None:
        tracker, _ = self._tracker()
        values = {BATTERY_CHARGE: 1000.0}

        await tracker.async_update(values)

        self.assertEqual(values[DAILY_BATTERY_CHARGE], 0.0)
        self.assertEqual(values[MONTHLY_BATTERY_CHARGE], 0.0)

    async def test_later_sample_publishes_the_counter_difference(self) -> None:
        tracker, _ = self._tracker()
        await tracker.async_update({BATTERY_CHARGE: 1000.0})
        STUBS.clock.now = START + timedelta(minutes=10)
        values = {BATTERY_CHARGE: 1004.5}

        await tracker.async_update(values)

        self.assertEqual(values[DAILY_BATTERY_CHARGE], 4.5)
        self.assertEqual(values[MONTHLY_BATTERY_CHARGE], 4.5)

    async def test_missing_counter_is_not_published(self) -> None:
        tracker, _ = self._tracker()
        await tracker.async_update({BATTERY_CHARGE: 1000.0})
        STUBS.clock.now = START + timedelta(minutes=10)
        values: dict[str, float] = {}

        await tracker.async_update(values)

        self.assertNotIn(DAILY_BATTERY_CHARGE, values)

    async def test_new_day_resets_the_daily_baseline(self) -> None:
        tracker, _ = self._tracker()
        await tracker.async_update({BATTERY_CHARGE: 1000.0})
        STUBS.clock.now = START + timedelta(days=1)
        values = {BATTERY_CHARGE: 1010.0}

        await tracker.async_update(values)

        self.assertEqual(values[DAILY_BATTERY_CHARGE], 0.0)
        self.assertEqual(values[MONTHLY_BATTERY_CHARGE], 10.0)

    async def test_new_month_resets_the_monthly_baseline(self) -> None:
        tracker, _ = self._tracker()
        await tracker.async_update({BATTERY_CHARGE: 1000.0})
        STUBS.clock.now = datetime(2026, 4, 1, 0, 5)
        values = {BATTERY_CHARGE: 1010.0}

        await tracker.async_update(values)

        self.assertEqual(values[DAILY_BATTERY_CHARGE], 0.0)
        self.assertEqual(values[MONTHLY_BATTERY_CHARGE], 0.0)

    async def test_unconfirmed_jump_is_ignored(self) -> None:
        tracker, _ = self._tracker()
        await tracker.async_update({BATTERY_CHARGE: 1000.0})

        STUBS.clock.now = START + timedelta(minutes=10)
        first_sample = {BATTERY_CHARGE: 1500.0}
        await tracker.async_update(first_sample)
        self.assertEqual(first_sample[DAILY_BATTERY_CHARGE], 0.0)

        STUBS.clock.now = START + timedelta(minutes=20)
        second_sample = {BATTERY_CHARGE: 1500.0}
        await tracker.async_update(second_sample)
        self.assertEqual(second_sample[DAILY_BATTERY_CHARGE], 500.0)

    async def test_unconfirmed_regression_is_ignored(self) -> None:
        tracker, _ = self._tracker()
        await tracker.async_update({BATTERY_CHARGE: 1000.0})
        STUBS.clock.now = START + timedelta(minutes=10)
        values = {BATTERY_CHARGE: 900.0}

        await tracker.async_update(values)

        self.assertEqual(values[DAILY_BATTERY_CHARGE], 0.0)

    async def test_inverter_consumption_is_integrated_from_ac_power(self) -> None:
        tracker, _ = self._tracker()
        await tracker.async_update({"ac_total_power": -1000.0})
        STUBS.clock.now = START + timedelta(seconds=30)
        values: dict[str, float] = {"ac_total_power": -1000.0}

        await tracker.async_update(values)

        self.assertAlmostEqual(values["inverter_consumption_energy"], 0.008, places=3)
        self.assertAlmostEqual(
            values["daily_inverter_consumption_energy"], 0.008, places=3
        )

    async def test_state_is_saved_after_each_update(self) -> None:
        tracker, store = self._tracker()

        await tracker.async_update({BATTERY_CHARGE: 1000.0})

        self.assertEqual(len(store.saved), 1)
        self.assertEqual(store.saved[0]["day"]["id"], "2026-03-01")
        self.assertEqual(store.saved[0]["month"]["id"], "2026-03")

    async def test_a_stored_baseline_survives_a_restart(self) -> None:
        tracker, store = self._tracker()
        store.loaded = {
            "day": {
                "id": "2026-03-01",
                "baseline": {BATTERY_CHARGE: 990.0},
                "values": {},
            },
            "month": {
                "id": "2026-03",
                "baseline": {BATTERY_CHARGE: 900.0},
                "values": {},
            },
            "last_counters": {BATTERY_CHARGE: 990.0},
        }
        values = {BATTERY_CHARGE: 1000.0}

        await tracker.async_update(values)

        self.assertEqual(values[DAILY_BATTERY_CHARGE], 10.0)
        self.assertEqual(values[MONTHLY_BATTERY_CHARGE], 100.0)


if __name__ == "__main__":
    unittest.main()
