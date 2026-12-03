"""Tests for stale entity removal."""

from __future__ import annotations

from custom_components.deyecloud.const import STALE_DEVICE_MISSING_POLLS
from custom_components.deyecloud.stale_entities import (
    _device_sn_from_unique_id,
    async_remove_stale_entities,
)
from tests.conftest import setup_config_entry


def test_device_sn_from_unique_id() -> None:
    """Parse device serial numbers from entity unique ids."""
    assert _device_sn_from_unique_id("station_101_dev_INV123_soc", "sensor") == "INV123"
    assert (
        _device_sn_from_unique_id("station_101_dev_INV123_online", "binary_sensor")
        == "INV123"
    )
    assert _device_sn_from_unique_id("station_101_station_generation", "sensor") is None


def test_device_sn_from_optimizer_unique_id() -> None:
    """Optimizer history entities expose their serial for stale cleanup."""
    for field in ("production_today", "production_month", "average_power"):
        assert (
            _device_sn_from_unique_id(f"station_101_opt_OPT123_{field}", "sensor")
            == "OPT123"
        )


def test_device_sn_from_optimizer_online_unique_id() -> None:
    """The optimizer connectivity sensor still uses the _dev_ prefix."""
    assert (
        _device_sn_from_unique_id("station_101_dev_OPT123_online", "binary_sensor")
        == "OPT123"
    )


async def test_stale_removal_after_three_polls(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Missing devices are removed after exactly three coordinator polls."""
    from homeassistant.helpers import entity_registry as er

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

    runtime.coordinator.data["101"].devices = []

    for poll in range(1, STALE_DEVICE_MISSING_POLLS):
        await async_remove_stale_entities(hass, mock_config_entry)
        assert runtime.missing_device_polls.get("INV123") == poll
        assert [
            entity
            for entity in registry.entities.values()
            if entity.config_entry_id == mock_config_entry.entry_id
            and entity.unique_id
            and "INV123" in entity.unique_id
        ]

    await async_remove_stale_entities(hass, mock_config_entry)
    inv_entities_after = [
        entity
        for entity in registry.entities.values()
        if entity.config_entry_id == mock_config_entry.entry_id
        and entity.unique_id
        and "INV123" in entity.unique_id
    ]
    assert not inv_entities_after


def _devices_by_identifier(hass, entry):
    from homeassistant.helpers import device_registry as dr

    return {
        identifier[1]: device
        for device in dr.async_entries_for_config_entry(
            dr.async_get(hass), entry.entry_id
        )
        for identifier in device.identifiers
    }


async def test_stale_removal_also_removes_empty_device(
    hass, mock_config_entry, mock_api_client
) -> None:
    """The registry device goes away with the last entity of a gone inverter."""
    await setup_config_entry(hass, mock_config_entry)
    runtime = mock_config_entry.runtime_data
    assert "INV123" in _devices_by_identifier(hass, mock_config_entry)

    runtime.coordinator.data["101"].devices = []
    for _ in range(STALE_DEVICE_MISSING_POLLS):
        await async_remove_stale_entities(hass, mock_config_entry)

    remaining = _devices_by_identifier(hass, mock_config_entry)
    assert "INV123" not in remaining
    assert "station_101" in remaining


async def test_stale_removal_keeps_device_with_other_entities(
    hass, mock_config_entry, mock_api_client
) -> None:
    """A device that still has an entity of this entry is not removed."""
    from homeassistant.helpers import entity_registry as er

    await setup_config_entry(hass, mock_config_entry)
    runtime = mock_config_entry.runtime_data
    registry = er.async_get(hass)
    inv_entities = [
        entity
        for entity in registry.entities.values()
        if entity.config_entry_id == mock_config_entry.entry_id
        and entity.unique_id
        and "INV123" in entity.unique_id
    ]
    # Give the device an entity the stale scan does not recognise.
    foreign = registry.async_get_or_create(
        "sensor",
        "deyecloud",
        "unrelated_unique_id",
        config_entry=mock_config_entry,
        device_id=inv_entities[0].device_id,
    )
    assert foreign.device_id == inv_entities[0].device_id

    runtime.coordinator.data["101"].devices = []
    for _ in range(STALE_DEVICE_MISSING_POLLS):
        await async_remove_stale_entities(hass, mock_config_entry)

    assert "INV123" in _devices_by_identifier(hass, mock_config_entry)


async def test_remove_config_entry_device(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Only devices gone from the cloud can be deleted from the UI."""
    from custom_components.deyecloud import async_remove_config_entry_device

    await setup_config_entry(hass, mock_config_entry)
    runtime = mock_config_entry.runtime_data
    devices = _devices_by_identifier(hass, mock_config_entry)

    assert not await async_remove_config_entry_device(
        hass, mock_config_entry, devices["INV123"]
    )
    assert not await async_remove_config_entry_device(
        hass, mock_config_entry, devices["station_101"]
    )

    runtime.coordinator.data["101"].devices = []
    assert await async_remove_config_entry_device(
        hass, mock_config_entry, devices["INV123"]
    )
    # The station itself is still reported by the cloud.
    assert not await async_remove_config_entry_device(
        hass, mock_config_entry, devices["station_101"]
    )

    runtime.coordinator.data.clear()
    assert await async_remove_config_entry_device(
        hass, mock_config_entry, devices["station_101"]
    )


async def test_remove_config_entry_device_rejects_foreign_device(
    hass, mock_config_entry, mock_api_client
) -> None:
    """A device of another entry is never removable through this entry."""
    from homeassistant.helpers import device_registry as dr
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    from custom_components.deyecloud import async_remove_config_entry_device

    await setup_config_entry(hass, mock_config_entry)
    other = MockConfigEntry(domain="other")
    other.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id, identifiers={("deyecloud", "GONE999")}
    )

    assert not await async_remove_config_entry_device(hass, mock_config_entry, device)
