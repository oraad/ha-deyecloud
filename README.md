# DeyeCloud Home Assistant Integration

The DeyeCloud integration monitors your solar and storage systems in Home Assistant through the official [DeyeCloud](https://www.deyecloud.com/) OpenAPI. Each DeyeCloud station is added as a station sub-entry, with its inverters, batteries and other devices grouped under it. For example, you can follow your solar generation, battery state of charge and household consumption on the Energy dashboard.

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=oraad&repository=ha-deyecloud&category=integration)
[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=deyecloud)
[![homeassistant](https://img.shields.io/badge/Home%20Assistant-2026.7.0+-blue.svg)](https://www.home-assistant.io/)

## Installation

Requires Home Assistant 2026.7.0 or newer.

1. **Marketplace (Home Assistant 2026.11 and newer, recommended)**
   1. Open the repository in the Marketplace with this link: [![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=oraad&repository=ha-deyecloud&category=integration). Alternatively, go to **Settings > Marketplace**, and add `oraad/ha-deyecloud` as a repository of category **Integration** if it is not listed.
   2. Select **DeyeCloud** and install it.
   3. Restart Home Assistant if asked.
2. **HACS (Home Assistant older than 2026.11)**
   1. Make sure [HACS](https://hacs.xyz/) is installed.
   2. Open the repository in HACS with the first badge above, or go to **HACS > Integrations >** ⋮ **> Custom repositories**, add `https://github.com/oraad/ha-deyecloud` with type **Integration**.
   3. Install **DeyeCloud** and restart Home Assistant.
3. **Manual**
   1. Download the latest `deyecloud-x.y.z.zip` release asset.
   2. Extract it into your Home Assistant `config` directory so the path becomes `config/custom_components/deyecloud/`.
   3. Restart Home Assistant.

Then follow the steps in [Configuration](#configuration).
<!-- ha-marketplace:exclude-end -->

## Supported devices

The integration supports these DeyeCloud device types:

- Inverters (`INVERTER`)
- Micro inverters (`MICRO_INVERTER`)
- Batteries (`BATTERY`)
- Collectors (`COLLECTOR`)
- Meters (`METER`)
- Optimizers (`OPTIMIZER`)
- PV modules (`PV_MODULE`)
- `MECD` and `RELAY_BOX` devices

Inverters provide full telemetry. Most other device types provide an **Online** binary sensor only, because DeyeCloud often answers `device not supported` when asked for their measure points.

## Prerequisites

1. Have a DeyeCloud account with at least one station.
2. Create a DeyeCloud developer application at [developer.deyecloud.com](https://developer.deyecloud.com/app).
3. Note the **App ID** and **App Secret** of the application.
4. Note which API region your account uses (Europe/Asia-Pacific or Americas).
5. If you use an installer or business account, note your company ID.

## Configuration

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=deyecloud)

To add the integration to your Home Assistant instance, use this My button or go to **Settings > Devices & services > Add integration** and search for **DeyeCloud**.

The integration asks for the following:

- **Username or email**: The username or email address of your DeyeCloud account.
- **Password**: The password of your DeyeCloud account.
- **App ID**: The App ID of your DeyeCloud developer application.
- **App Secret**: The App Secret of your DeyeCloud developer application.
- **API region**: The DeyeCloud region of your account: Europe/Asia-Pacific or Americas.
- **Company ID (optional)**: Only needed for installer or business accounts.

The integration validates the credentials and then asks which **Stations** to load. One station sub-entry is created per selected station. An account that is already configured cannot be added twice.

## Configuration options

After setup, select **Configure** on the integration to open the options:

- **Select stations**: Change which stations are loaded. Stations that are already selected stay selected.
- **Update credentials**: Change the username, password, App ID, App Secret, API region or company ID.

You can also add another station with **Add station** on the integration page, or change a station with **Reconfigure station**. **Reconfigure** on the integration updates the account credentials. Reconfiguring and re-authenticating only accept the account that was originally configured (same username and company ID).

## Supported functionality

Entity unique IDs are stable and names are translated where a translation exists, with the DeyeCloud catalog name as fallback. A child device is named after its type (for example `Inverter`). If several devices of one type exist in a station, the serial number is appended (for example `Battery 05403000CA180191`). Devices are linked to their station device. Some diagnostic measure points are disabled by default to reduce entity noise.

### Sensors

**Inverter sensors**

- Description: Telemetry values of the inverter, for example power, voltage, current, energy and temperature.
- Available for: Inverters (and micro inverters with a measure point catalog).
- Remarks: The set of sensors follows the DeyeCloud measure point catalog and the latest telemetry of each device. Sensors expose a `collection_time` attribute when DeyeCloud provides it. Some diagnostic sensors are disabled by default.

**Station sensors**

- Description: Station level values such as `generationPower`, `consumptionPower` and `batterySOC`.
- Available for: Stations, when DeyeCloud returns these fields for the station.
- Remarks: Taken from the station's latest data.

**Optimizer sensors**

- Description: Telemetry of optimizers.
- Available for: Optimizers.
- Remarks: Refreshed every 15 minutes.

### Binary sensors

**Online**

- Description: Whether the device is connected to DeyeCloud.
- Available for: Every device.
- Remarks: Often the only entity of batteries, collectors, optimizers and meters.

## Data updates

The integration polls the DeyeCloud cloud API every 180 seconds (3 minutes); optimizer data is polled every 15 minutes. DeyeCloud itself usually updates telemetry every 3 to 5 minutes. If DeyeCloud limits the request rate or cannot be reached, the integration retries on the next poll and the entities show as unavailable meanwhile.

## Known limitations

- `/device/latest` accepts up to 10 device serial numbers per request.
- `/device/measurePoints` is not available for all device types. Permanent failures are cached and logged at debug level.
- The integration only reads data. It does not control devices.

## Troubleshooting

<details>
<summary>Authentication failed</summary>

**Symptom**: Setup fails with "Authentication failed. Check your credentials and app keys."

**Description**: DeyeCloud rejected the credentials.

**Resolution**: Verify the username/password, the App ID and App Secret, and the API region (Europe/Asia-Pacific vs Americas). An expired login shows a **Reauthenticate** prompt on the integration; enter the credentials of the same account.

</details>

<details>
<summary>Authentication succeeded but no stations were found</summary>

**Symptom**: Setup stops with "Authentication succeeded but no stations were found."

**Description**: The account has no stations visible to the API.

**Resolution**: Confirm the account has stations. For installer or business accounts, set the company ID.

</details>

<details>
<summary>Stations appear but no devices or entities</summary>

**Symptom**: A station exists, but it has no devices or entities.

**Description**: After first install, the station sub-entries must finish syncing before entities are created.

**Resolution**: Reload the integration and check **Diagnostics** for `device_counts`.

</details>

<details>
<summary>Entities are unavailable</summary>

**Symptom**: Entities show as unavailable.

**Description**: DeyeCloud cannot be reached, limits the request rate, or the login expired.

**Resolution**: Check the integration status on the Devices & services page and the Home Assistant log. Download the diagnostics when asking for help; account and station identifiers and credentials are redacted.

</details>

<details>
<summary>Missing station-level sensors</summary>

**Symptom**: Device sensors exist, but station sensors such as battery state of charge do not.

**Description**: The station sensors depend on the fields DeyeCloud returns.

**Resolution**: Confirm in the DeyeCloud app that the station reports `generationPower` and `batterySOC`.

</details>

<details>
<summary>Measure point catalog warnings in the log</summary>

**Symptom**: Messages such as `device not supported` or `no upload records found`.

**Description**: Expected for batteries, collectors and optimizers.

**Resolution**: None needed. Inverter telemetry still appears.

</details>

## Removing the integration

This integration follows standard integration removal. To remove it:

1. Go to **Settings > Devices & services** and select **DeyeCloud**.
2. Select the three dots and then **Delete**.
3. If you installed it manually, remove `custom_components/deyecloud` and restart Home Assistant.

Devices that no longer exist in DeyeCloud can be deleted from the device page.

<!-- ha-marketplace:exclude-start -->

## Development

Requires **Docker** (recommended), **Python 3.14** inside the container (see [`.python-version`](.python-version)), and **Home Assistant 2026.7.0+**.

### Docker (recommended)

Works the same on Windows (Git Bash or WSL), Linux, and macOS.

```bash
scripts/docker setup      # build dev image
scripts/docker develop    # Home Assistant on http://localhost:8123
scripts/docker lint
scripts/docker test
scripts/docker mypy
scripts/build_zip 1.0.0   # release zip artifact
python3 scripts/generate_brand_assets.py   # requires cairosvg; outputs integration brand PNGs
```

Equivalent compose commands:

```bash
docker compose build dev
docker compose up homeassistant
docker compose run --rm dev python3 -m pytest
```

### VS Code dev container

Reopen the repository in a container (uses `docker-compose.yml`). Then run `scripts/develop` inside the container, or `docker compose up homeassistant` from the host.

### Local Python (fallback)

Only if Docker is unavailable:

```bash
scripts/setup && scripts/develop   # inside a dev container shell
scripts/test                       # via Docker when available
python3 -m pytest                  # direct host Python
```

## License

MIT
<!-- ha-marketplace:exclude-end -->
