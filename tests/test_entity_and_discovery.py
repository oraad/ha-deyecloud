"""Tests for entity helpers and runtime discovery."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

from custom_components.deyecloud.api_types import Device
from custom_components.deyecloud.const import DOMAIN, device_type_label
from custom_components.deyecloud.discovery import async_discover_all_entities
from tests.conftest import device_info_value, setup_config_entry


def test_device_type_label() -> None:
    """Return friendly labels for known and unknown device types."""
    assert device_type_label("INVERTER") == "Inverter"
    assert device_type_label("COLLECTOR") == "Collector"
    assert device_type_label(None) == "Device"
    assert device_type_label("CUSTOM_TYPE") == "Custom Type"


async def test_binary_sensor_runtime_discovery(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Runtime discovery adds online binary sensors for new devices."""
    await setup_config_entry(hass, mock_config_entry)
    runtime = mock_config_entry.runtime_data
    station = runtime.coordinator.data["101"]
    station.devices.append(
        Device(
            device_sn="NEW789",
            device_type="METER",
            station_id="101",
            device_state=1,
            connect_status=1,
        )
    )

    await async_discover_all_entities(hass, mock_config_entry)
    await hass.async_block_till_done()

    assert any(
        unique_id.endswith("_online") and "NEW789" in unique_id
        for unique_id in runtime.known_binary_unique_ids
    )


async def test_unified_discovery_skips_when_in_progress(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Unified discovery is skipped while another pass is running."""
    await setup_config_entry(hass, mock_config_entry)
    runtime = mock_config_entry.runtime_data
    before = set(runtime.known_sensor_unique_ids)
    runtime.discovery_in_progress = True

    await async_discover_all_entities(hass, mock_config_entry)
    assert runtime.known_sensor_unique_ids == before

    runtime.discovery_in_progress = False


async def test_coordinator_listener_sets_pending_when_lock_held(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Coordinator listener queues a trailing pass when the lock is held."""
    from custom_components.deyecloud import _async_coordinator_listener

    await setup_config_entry(hass, mock_config_entry)
    runtime = mock_config_entry.runtime_data

    async def slow_sync(*args: object, **kwargs: object) -> tuple[dict, bool, bool]:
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

    runtime.discovery_in_progress = False


async def test_child_device_name_type_only(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Single device type uses label-only DeviceInfo name."""
    from custom_components.deyecloud.binary_sensor import DeyeCloudOnlineBinarySensor
    from custom_components.deyecloud.coordinator import DeyeCloudCoordinator
    from custom_components.deyecloud.data import DeyeCloudRuntimeData

    mock_config_entry.add_to_hass(hass)
    coordinator = DeyeCloudCoordinator(hass, mock_config_entry)
    mock_config_entry.runtime_data = DeyeCloudRuntimeData(
        client=mock_api_client,
        coordinator=coordinator,
    )
    await coordinator.async_refresh()

    entity = DeyeCloudOnlineBinarySensor(
        coordinator,
        station_id="101",
        subentry_id="sub-101",
        device=coordinator.data["101"].devices[0],
    )
    assert entity.device_info is not None
    assert device_info_value(entity.device_info, "name") == "Inverter"
    assert device_info_value(entity.device_info, "serial_number") == "INV123"


async def test_child_device_name_appends_sn_for_duplicate_types(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Duplicate device types append serial to DeviceInfo name."""
    from custom_components.deyecloud.api_types import Device, StationCoordinatorData
    from custom_components.deyecloud.binary_sensor import DeyeCloudOnlineBinarySensor
    from custom_components.deyecloud.coordinator import DeyeCloudCoordinator
    from custom_components.deyecloud.data import DeyeCloudRuntimeData

    mock_config_entry.add_to_hass(hass)
    coordinator = DeyeCloudCoordinator(hass, mock_config_entry)
    mock_config_entry.runtime_data = DeyeCloudRuntimeData(
        client=mock_api_client,
        coordinator=coordinator,
    )
    await coordinator.async_refresh()

    station_data = coordinator.data["101"]
    station_data.devices.append(
        Device(
            device_sn="BAT002",
            device_type="BATTERY",
            station_id="101",
            device_state=1,
            connect_status=1,
        )
    )
    station_data.devices.append(
        Device(
            device_sn="BAT003",
            device_type="BATTERY",
            station_id="101",
            device_state=1,
            connect_status=1,
        )
    )
    coordinator.data["101"] = StationCoordinatorData(
        info=station_data.info,
        devices=station_data.devices,
        device_data=station_data.device_data,
        measure_points=station_data.measure_points,
        station_latest=station_data.station_latest,
    )

    bat002 = DeyeCloudOnlineBinarySensor(
        coordinator,
        station_id="101",
        subentry_id="sub-101",
        device=station_data.devices[-2],
    )
    bat003 = DeyeCloudOnlineBinarySensor(
        coordinator,
        station_id="101",
        subentry_id="sub-101",
        device=station_data.devices[-1],
    )
    assert bat002.device_info is not None
    assert bat003.device_info is not None
    assert device_info_value(bat002.device_info, "name") == "Battery BAT002"
    assert device_info_value(bat003.device_info, "name") == "Battery BAT003"


async def test_station_hub_device_model(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Station hub device uses Station model label."""
    from custom_components.deyecloud.coordinator import DeyeCloudCoordinator
    from custom_components.deyecloud.data import DeyeCloudRuntimeData
    from custom_components.deyecloud.sensor import DeyeCloudStationSensor

    mock_config_entry.add_to_hass(hass)
    coordinator = DeyeCloudCoordinator(hass, mock_config_entry)
    mock_config_entry.runtime_data = DeyeCloudRuntimeData(
        client=mock_api_client,
        coordinator=coordinator,
    )
    await coordinator.async_refresh()

    entity = DeyeCloudStationSensor(
        coordinator,
        station_id="101",
        subentry_id="sub-101",
        metric_key="generationPower",
    )
    assert entity.device_info is not None
    assert device_info_value(entity.device_info, "model") == "Station"
    assert device_info_value(entity.device_info, "name") == "Home Plant"


async def test_child_device_name_without_station_data(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Device name falls back to label when station data is unavailable."""
    from custom_components.deyecloud.api_types import Device
    from custom_components.deyecloud.binary_sensor import DeyeCloudOnlineBinarySensor
    from custom_components.deyecloud.coordinator import DeyeCloudCoordinator
    from custom_components.deyecloud.data import DeyeCloudRuntimeData

    mock_config_entry.add_to_hass(hass)
    coordinator = DeyeCloudCoordinator(hass, mock_config_entry)
    mock_config_entry.runtime_data = DeyeCloudRuntimeData(
        client=mock_api_client,
        coordinator=coordinator,
    )
    coordinator.data = {}

    entity = DeyeCloudOnlineBinarySensor(
        coordinator,
        station_id="101",
        subentry_id="sub-101",
        device=Device(
            device_sn="INV123",
            device_type="INVERTER",
            station_id="101",
        ),
    )
    assert entity.device_info is not None
    assert device_info_value(entity.device_info, "name") == "Inverter"


async def _build_inverter_entity(hass, mock_config_entry, mock_api_client, device_ids):
    """Return an online sensor for the first station device."""
    from custom_components.deyecloud.binary_sensor import DeyeCloudOnlineBinarySensor
    from custom_components.deyecloud.coordinator import DeyeCloudCoordinator
    from custom_components.deyecloud.data import DeyeCloudRuntimeData

    mock_config_entry.add_to_hass(hass)
    coordinator = DeyeCloudCoordinator(hass, mock_config_entry)
    mock_config_entry.runtime_data = DeyeCloudRuntimeData(
        client=mock_api_client,
        coordinator=coordinator,
        station_device_ids=device_ids,
    )
    await coordinator.async_refresh()
    return DeyeCloudOnlineBinarySensor(
        coordinator,
        station_id="101",
        subentry_id="sub-101",
        device=coordinator.data["101"].devices[0],
    )


async def test_child_device_links_via_device_id(
    hass, mock_config_entry, mock_api_client
) -> None:
    """With a newer device registry the child links to the station device id."""
    with patch(
        "custom_components.deyecloud.entity.supports_via_device_id",
        return_value=True,
    ):
        entity = await _build_inverter_entity(
            hass, mock_config_entry, mock_api_client, {"101": "station-dev-id"}
        )
    assert device_info_value(entity.device_info, "via_device_id") == "station-dev-id"
    assert device_info_value(entity.device_info, "via_device") is None


async def test_child_device_falls_back_to_via_device(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Without via_device_id support the identifier link is kept."""
    with patch(
        "custom_components.deyecloud.entity.supports_via_device_id",
        return_value=False,
    ):
        entity = await _build_inverter_entity(
            hass, mock_config_entry, mock_api_client, {"101": "station-dev-id"}
        )
    assert device_info_value(entity.device_info, "via_device") == (
        DOMAIN,
        "station_101",
    )
    assert device_info_value(entity.device_info, "via_device_id") is None


async def test_child_device_without_registered_station_uses_via_device(
    hass, mock_config_entry, mock_api_client
) -> None:
    """A station that was not pre-registered still links by identifier."""
    with patch(
        "custom_components.deyecloud.entity.supports_via_device_id",
        return_value=True,
    ):
        entity = await _build_inverter_entity(
            hass, mock_config_entry, mock_api_client, {}
        )
    assert device_info_value(entity.device_info, "via_device") == (
        DOMAIN,
        "station_101",
    )


async def test_setup_links_devices_to_station_device(
    hass, mock_config_entry, mock_api_client
) -> None:
    """Registry devices end up parented to the pre-registered station device."""
    from homeassistant.helpers import device_registry as dr

    await setup_config_entry(hass, mock_config_entry)
    registry = dr.async_get(hass)
    devices = {
        identifier[1]: device
        for device in dr.async_entries_for_config_entry(
            registry, mock_config_entry.entry_id
        )
        for identifier in device.identifiers
    }
    station = devices.get("station_101")
    inverter = devices.get("INV123")
    assert station is not None
    assert station.entry_type is dr.DeviceEntryType.SERVICE
    if hasattr(station, "config_subentry_id"):
        assert station.config_subentry_id is not None
    else:  # Home Assistant before the single-entry device registry
        assert station.config_entries_subentries[mock_config_entry.entry_id] != {None}
    assert inverter is not None
    assert inverter.via_device_id == station.id
    assert mock_config_entry.runtime_data.station_device_ids == {"101": station.id}
