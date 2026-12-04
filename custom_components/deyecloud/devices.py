"""Station device registration for DeyeCloud."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers import device_registry as dr

from .const import DOMAIN
from .subentry_sync import build_station_subentry_map, normalize_station_id

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import DeyeCloudConfigEntry


def station_identifier(station_id: str) -> tuple[str, str]:
    """Return the device registry identifier of a station device."""
    return (DOMAIN, f"station_{station_id}")


def device_belongs_to_entry(device: dr.DeviceEntry, entry_id: str) -> bool:
    """Return whether a registry device is owned by the config entry."""
    if hasattr(device, "config_entry_id"):
        return bool(device.config_entry_id == entry_id)
    # Home Assistant before the single config entry per device registry.
    return entry_id in device.config_entries


def supports_via_device_id() -> bool:
    """
    Return whether the installed Home Assistant accepts ``via_device_id``.

    Older releases only know the identifier based ``via_device`` link. Newer
    ones deprecate it in favour of the registry id of the parent device.
    """
    return "via_device_id" in getattr(dr.DeviceInfo, "__annotations__", {})


def async_register_station_devices(
    hass: HomeAssistant,
    entry: DeyeCloudConfigEntry,
) -> dict[str, str]:
    """
    Register one device per station subentry and return station_id -> device id.

    Child devices (inverters, batteries, optimizers) link to these registry ids
    so they never depend on identifier lookups. Registration is idempotent and
    also refreshes the station name.
    """
    station_map = build_station_subentry_map(entry)
    registry = dr.async_get(hass)
    device_ids: dict[str, str] = {}
    for station_id, station in (entry.runtime_data.coordinator.data or {}).items():
        norm_id = normalize_station_id(station_id) or str(station_id)
        subentry_id = station_map.get(norm_id)
        if subentry_id is None:
            continue
        device = registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            config_subentry_id=subentry_id,
            identifiers={station_identifier(norm_id)},
            name=station.info.name,
            manufacturer="Deye",
            model="Station",
            entry_type=dr.DeviceEntryType.SERVICE,
        )
        device_ids[norm_id] = device.id
    return device_ids


def async_is_device_gone(
    entry: DeyeCloudConfigEntry,
    device: dr.DeviceEntry,
) -> bool:
    """Return whether no identifier of the device is reported by the cloud."""
    coordinator_data = entry.runtime_data.coordinator.data or {}
    active_stations = {
        normalize_station_id(station_id) or str(station_id)
        for station_id in coordinator_data
    }
    active_serials = {
        item.device_sn
        for station in coordinator_data.values()
        for item in station.devices
    }
    for domain, identifier in device.identifiers:
        if domain != DOMAIN:
            continue
        if identifier.startswith("station_"):
            if identifier.removeprefix("station_") in active_stations:
                return False
        elif identifier in active_serials:
            return False
    return True
