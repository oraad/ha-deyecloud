"""Tests for integration setup."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

pytest.importorskip("homeassistant")
pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from custom_components.deyecloud import PLATFORMS
from custom_components.deyecloud.const import (
    DOMAIN,
    LEGACY_ISSUE_IDS,
    STALE_DEVICE_MISSING_POLLS,
)
from custom_components.deyecloud.exceptions import (
    DeyeCloudAuthError,
    DeyeCloudConnectionError,
)
from tests.conftest import setup_config_entry


async def test_first_install_creates_entities_without_reload(
    hass, mock_config_entry, mock_api_client
) -> None:
    """First setup creates subentries and entities without scheduling reload."""
    mock_config_entry.add_to_hass(hass)

    with patch.object(
        hass.config_entries,
        "async_schedule_reload",
    ) as schedule_reload:
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)

    await hass.async_block_till_done()
    schedule_reload.assert_not_called()

    entry = hass.config_entries.async_get_entry(mock_config_entry.entry_id)
    assert entry is not None
    assert entry.state is ConfigEntryState.LOADED
    assert entry.subentries

    registry = er.async_get(hass)
    entities = [
        entity
        for entity in registry.entities.values()
        if entity.config_entry_id == mock_config_entry.entry_id
    ]
    assert entities


async def test_setup_schedules_reload_when_subentries_change(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Runtime structural subentry changes schedule a reload."""
    from types import MappingProxyType

    from homeassistant.config_entries import ConfigSubentry

    from custom_components.deyecloud.const import CONF_STATION_ID, SUBENTRY_TYPE_STATION

    mock_config_entry.add_to_hass(hass)
    entry = hass.config_entries.async_get_entry(mock_config_entry.entry_id)
    assert entry is not None
    hass.config_entries.async_add_subentry(
        entry,
        ConfigSubentry(
            data=MappingProxyType({CONF_STATION_ID: "999"}),
            subentry_type=SUBENTRY_TYPE_STATION,
            title="Stale Station",
            unique_id="999",
        ),
    )

    with patch.object(
        hass.config_entries,
        "async_schedule_reload",
    ) as schedule_reload:
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)

    schedule_reload.assert_called_once_with(mock_config_entry.entry_id)


async def test_setup_and_unload(hass, mock_config_entry, mock_api_client) -> None:
    """Test setup creates entities and unloads cleanly."""
    await setup_config_entry(hass, mock_config_entry)

    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert mock_config_entry.runtime_data.coordinator is not None

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    entry = hass.config_entries.async_get_entry(mock_config_entry.entry_id)
    assert entry is not None
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_auth_failed_starts_reauth_without_issue(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Auth failure starts reauth; no repair issue is created."""
    mock_config_entry.add_to_hass(hass)
    mock_api_client.async_get_stations.side_effect = DeyeCloudAuthError()

    assert not await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.SETUP_ERROR
    assert any(
        flow["context"]["source"] == "reauth"
        for flow in hass.config_entries.flow.async_progress()
    )
    assert not [i for i in ir.async_get(hass).issues if i[0] == DOMAIN]


async def test_setup_api_unavailable_retries_without_issue(
    hass, mock_config_entry, mock_api_client
) -> None:
    """A connection failure retries setup; no repair issue is created."""
    mock_config_entry.add_to_hass(hass)
    mock_api_client.async_get_stations.side_effect = DeyeCloudConnectionError()

    assert not await hass.config_entries.async_setup(mock_config_entry.entry_id)

    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY
    assert not [i for i in ir.async_get(hass).issues if i[0] == DOMAIN]


async def test_setup_clears_legacy_issues(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Issues left by older releases are removed on setup."""
    for issue_id in LEGACY_ISSUE_IDS:
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=issue_id,
        )

    await setup_config_entry(hass, mock_config_entry)

    assert not [i for i in ir.async_get(hass).issues if i[0] == DOMAIN]


async def test_coordinator_listener_discovers_new_sensor(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Runtime discovery adds sensors when coordinator data expands."""
    from custom_components.deyecloud.api_types import (
        DataPoint,
        DeviceData,
        MeasurePoint,
    )

    await setup_config_entry(hass, mock_config_entry)

    runtime = mock_config_entry.runtime_data
    station = runtime.coordinator.data["101"]
    station.device_data["INV123"] = DeviceData(
        device_sn="INV123",
        device_type="INVERTER",
        device_state=1,
        data_list=[
            *station.device_data["INV123"].data_list,
            DataPoint(key="BatteryPower", value="500", unit="W"),
        ],
    )
    station.measure_points["INV123"] = [
        *station.measure_points.get("INV123", []),
        MeasurePoint(key="BatteryPower", name="Battery power", unit="W"),
    ]

    from custom_components.deyecloud import _async_coordinator_listener

    await _async_coordinator_listener(hass, mock_config_entry)
    await hass.async_block_till_done()

    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(hass)
    assert any(
        entity.unique_id and entity.unique_id.endswith("_battery_power")
        for entity in registry.entities.values()
        if entity.config_entry_id == mock_config_entry.entry_id
    )


async def test_platforms_list() -> None:
    """Test expected platforms are registered."""
    from homeassistant.const import Platform

    assert Platform.SENSOR in PLATFORMS
    assert Platform.BINARY_SENSOR in PLATFORMS


async def test_listener_queues_trailing_pass_when_polls_overlap(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Overlapping listener calls schedule a trailing maintenance pass."""
    from custom_components.deyecloud import _async_coordinator_listener

    await setup_config_entry(hass, mock_config_entry)
    runtime = mock_config_entry.runtime_data
    call_count = 0

    async def slow_sync(*args: object, **kwargs: object) -> tuple[dict, bool, bool]:
        nonlocal call_count
        call_count += 1
        await asyncio.sleep(0.05)
        return {}, False, False

    with patch(
        "custom_components.deyecloud.subentry_sync.async_sync_station_subentries",
        side_effect=slow_sync,
    ):
        first = asyncio.create_task(
            _async_coordinator_listener(hass, mock_config_entry)
        )
        await asyncio.sleep(0.01)
        await _async_coordinator_listener(hass, mock_config_entry)
        assert runtime.listener_pending is True
        await first

    assert call_count >= 2


async def test_listener_removes_stale_when_coordinator_data_empty(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Stale entity removal runs even when coordinator data is empty."""
    from custom_components.deyecloud import _async_coordinator_listener

    await setup_config_entry(hass, mock_config_entry)
    runtime = mock_config_entry.runtime_data
    registry = er.async_get(hass)
    inv_entities_before = [
        entity
        for entity in registry.entities.values()
        if entity.config_entry_id == mock_config_entry.entry_id
        and entity.unique_id
        and "INV123" in entity.unique_id
    ]
    assert inv_entities_before

    runtime.coordinator.data = {}
    for _ in range(STALE_DEVICE_MISSING_POLLS):
        await _async_coordinator_listener(hass, mock_config_entry)

    inv_entities_after = [
        entity
        for entity in registry.entities.values()
        if entity.config_entry_id == mock_config_entry.entry_id
        and entity.unique_id
        and "INV123" in entity.unique_id
    ]
    assert not inv_entities_after


async def test_migrate_entry_renames_plant_subentries_and_entities(hass) -> None:
    """v1 entries migrate subentry type, options key, and entity unique ids."""
    from types import MappingProxyType

    from homeassistant.config_entries import ConfigSubentry
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    from custom_components.deyecloud.const import (
        CONF_SELECTED_STATIONS,
        CONF_STATION_ID,
        DOMAIN,
    )
    from custom_components.deyecloud.migration import async_migrate_entry

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"username": "user@example.com"},
        options={"selected_plants": ["101"]},
        version=1,
    )
    entry.add_to_hass(hass)
    current = hass.config_entries.async_get_entry(entry.entry_id)
    assert current is not None
    hass.config_entries.async_add_subentry(
        current,
        ConfigSubentry(
            data=MappingProxyType({CONF_STATION_ID: "101"}),
            subentry_type="plant",
            title="Home Plant",
            unique_id="101",
        ),
    )

    registry = er.async_get(hass)
    registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "plant_101_dev_INV123_soc",
        config_entry=entry,
    )
    registry.async_get_or_create(
        "binary_sensor",
        DOMAIN,
        "already_station_101_dev_INV123_online",
        config_entry=entry,
    )

    assert await async_migrate_entry(hass, entry)

    migrated = hass.config_entries.async_get_entry(entry.entry_id)
    assert migrated is not None
    assert migrated.version == 2
    assert migrated.options[CONF_SELECTED_STATIONS] == ["101"]
    assert "selected_plants" not in migrated.options
    assert len(migrated.subentries) == 1
    subentry = next(iter(migrated.subentries.values()))
    assert subentry.subentry_type == "station"
    assert subentry.data[CONF_STATION_ID] == "101"

    entity = registry.async_get("sensor.deyecloud_plant_101_dev_inv123_soc")
    assert entity is not None
    assert entity.unique_id == "station_101_dev_INV123_soc"


async def test_migrate_entry_v2_is_noop(hass, mock_config_entry) -> None:
    """Already migrated entries are left unchanged."""
    from custom_components.deyecloud.migration import async_migrate_entry

    mock_config_entry.add_to_hass(hass)
    assert await async_migrate_entry(hass, mock_config_entry)
    entry = hass.config_entries.async_get_entry(mock_config_entry.entry_id)
    assert entry is not None
    assert entry.version == 2


async def test_station_rename_updates_device_without_reload(
    hass, mock_config_entry, mock_api_client
) -> None:
    """A renamed station refreshes its device name and does not reload."""
    from homeassistant.helpers import device_registry as dr

    from custom_components.deyecloud import _async_run_coordinator_listener

    await setup_config_entry(hass, mock_config_entry)
    runtime = mock_config_entry.runtime_data
    runtime.coordinator.data["101"].info.name = "Renamed Plant"

    with (
        patch(
            "custom_components.deyecloud.subentry_sync.async_sync_station_subentries",
            AsyncMock(return_value=({}, False, True)),
        ),
        patch.object(hass.config_entries, "async_schedule_reload") as schedule_reload,
    ):
        await _async_run_coordinator_listener(hass, mock_config_entry)

    schedule_reload.assert_not_called()
    station_device = dr.async_get(hass).async_get(runtime.station_device_ids["101"])
    assert station_device is not None
    assert station_device.name == "Renamed Plant"
