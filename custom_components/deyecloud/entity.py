"""Base entity for DeyeCloud."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, device_type_label
from .coordinator import DeyeCloudCoordinator
from .devices import station_identifier, supports_via_device_id

if TYPE_CHECKING:
    from .api_types import Device, StationCoordinatorData


class DeyeCloudEntity(CoordinatorEntity[DeyeCloudCoordinator]):
    """Base DeyeCloud entity."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: DeyeCloudCoordinator,
        *,
        station_id: str,
        unique_id: str,
        subentry_id: str,
        device: Device | None = None,
    ) -> None:
        """Initialize base entity."""
        super().__init__(coordinator)
        self._station_id = station_id
        self._subentry_id = subentry_id
        self._device = device
        self._attr_unique_id = unique_id
        self._attr_device_info = self._build_device_info()

    def _station_data(self) -> StationCoordinatorData | None:
        return self.coordinator.data.get(self._station_id)

    def _child_device_name(self, label: str) -> str:
        """Return type-only name, with serial when types duplicate in the station."""
        if self._device is None:
            return label
        station_data = self._station_data()
        if not station_data:
            return label
        same_type_count = sum(
            1
            for device in station_data.devices
            if device_type_label(device.device_type) == label
        )
        if same_type_count > 1:
            return f"{label} {self._device.device_sn}"
        return label

    def _station_device_id(self) -> str | None:
        """Return the registry id of the parent station device, if usable."""
        if not supports_via_device_id():
            return None
        runtime = getattr(self.coordinator.config_entry, "runtime_data", None)
        device_ids = getattr(runtime, "station_device_ids", None) or {}
        return device_ids.get(self._station_id)

    def _build_device_info(self) -> DeviceInfo:
        station_data = self._station_data()
        station_name = (
            station_data.info.name if station_data else f"Station {self._station_id}"
        )

        if self._device is not None:
            label = device_type_label(self._device.device_type)
            station_device_id = self._station_device_id()
            if station_device_id is not None:
                return DeviceInfo(
                    identifiers={(DOMAIN, self._device.device_sn)},
                    name=self._child_device_name(label),
                    manufacturer="Deye",
                    model=label,
                    serial_number=self._device.device_sn,
                    via_device_id=station_device_id,  # type: ignore[typeddict-unknown-key, call-arg, unused-ignore]
                )
            return DeviceInfo(
                identifiers={(DOMAIN, self._device.device_sn)},
                name=self._child_device_name(label),
                manufacturer="Deye",
                model=label,
                serial_number=self._device.device_sn,
                via_device=station_identifier(self._station_id),  # type: ignore[typeddict-unknown-key, call-arg, unused-ignore]
            )

        return DeviceInfo(
            identifiers={station_identifier(self._station_id)},
            name=station_name,
            manufacturer="Deye",
            model="Station",
        )
