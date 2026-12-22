<img src="https://raw.githubusercontent.com/FluxOpenHome/ripple-ha-integration/main/custom_components/ripple_irrigation/brand/logo%402x.png" alt="Ripple" height="72">

# Ripple — Home Assistant Integration

Connect your **Ripple** account and get **native, controllable Home Assistant entities** for all your devices — zones, schedules, weather, moisture, and the LoRa network (magpi gateways, pidgn extenders, gophr probes). No add-on or MQTT broker required.

## Install

**Home Assistant 2026.11 and later** (the Marketplace, which replaced HACS):

1. Settings → **Marketplace** → **Add from link** (upper right) → enter `FluxOpenHome/ripple-ha-integration` → **Add**. Home Assistant asks you to connect a GitHub account the first time you add a link.
2. Open **Ripple** in the Marketplace → **Install**.
3. Settings → Devices & Services → **Add Integration** → **Ripple** → choose **Link code**.

**Home Assistant 2026.10 and earlier** (HACS): HACS → Integrations → ⋮ → Custom repositories → add `https://github.com/FluxOpenHome/ripple-ha-integration` (type: Integration), install **Ripple**, restart Home Assistant, then step 3 above.

**Updating:** a new version shows under Settings → **Updates**; restart Home Assistant after it installs. The Marketplace looks for new versions of a linked repository about every two days. To get one sooner, open **Ripple** in the Marketplace → ⋮ → **Install another version**, pick it, and restart. After the restart, reload the Home Assistant page in your browser (or reopen the phone app) before adding or reconfiguring Ripple: a page left open from before the update still shows the old version's text, and the two connection choices appear as unlabeled arrows (the first is Link code, the second is Email and password).

Then get a code in the Ripple app (Settings → Home Assistant) or in the Ripple portal (Profile → Home Assistant) and type it into Home Assistant. A code lasts 10 minutes and works once.

### Link code or password

- **Link code (recommended, since 0.5.0)** works for every account, including one made with Sign in with Apple or Google, which has no password to type. Home Assistant stores a connection token, never your password.
- **Email and password** still works for an account that has a password.
- To sign Home Assistant out, press **Disconnect** on the same Home Assistant screen in the Ripple app or portal. Home Assistant then asks for a new code.
- Entries made with an earlier version keep working; nothing has to be set up again.

## What you get

- Native entities grouped per device: `sensor` (moisture/battery/RSSI/…), `binary_sensor` (online/awake), `switch` (schedule/zone enables), `number` (durations/thresholds), `select` (modes/roles), `text` & `time` (schedule start times), `button` (quick actions).
- Since 0.4.0, with units and device classes sent by Ripple itself:
  - **keepr**: rain (sensor or gauge), rain hold, rain today / last hour / last 7 days, and per measured zone the valve's current and its health (`good`, `going_bad`, `bad`, `missing`, `learning`).
  - **magpi / pidgn**: battery; a solar magpi also reports panel power and energy today.
  - **gophr**: charging and charging time today.
  - **frogg**: temperature and humidity include the offsets you set in Ripple, so they match the portal and the app.
- Since 0.5.2, a zone, keepr or probe renamed in Ripple is renamed in Home Assistant within a minute (entity ids, and any name you typed in Home Assistant yourself, stay as they are).
- Since 0.5.1, everything needed to run a keepr day to day (the entities come from Ripple, so most appear without updating; 0.5.1 adds the number ranges, long-term statistics and Ripple's own words when a command is refused):
  - **Run a zone**: one switch per watering zone, named as you named it. On starts it, off stops it. The switch turns on when the keepr itself reports the zone running, so allow a few seconds.
  - **Manual Run Minutes**: how long a zone runs when you turn its switch on (1 to 240). 0 means the zone's own schedule run time.
  - **Stop All**, **System Off** (everything stops and nothing automatic starts until you turn it back on), **Pause** (holds the running zone for an hour, off resumes it), **Clear Rain Hold**.
  - **Running Zone** and **Time Remaining** sensors, and **Online**.
  - **Automatic Watering** per zone that has a probe mapped to it.
  - Schedule: on/off, days, four start times, each zone's schedule run time (0 to 120 min) and whether the zone is in the schedule.
  - A pump start relay, a master valve and an output set to Not used get no run switch and no run time.
  - Setup stays in the Ripple app and portal: adding devices, naming zones, mapping probes, calibration, alert settings, crops, transformer size.
- New devices and entities appear automatically between polls; removed ones are pruned — no HA restart needed.
- Control flows back through the Ripple cloud to the device. Manual zone starts always fire.

## Upgrading from ≤ 0.2.0

v0.3.0 renamed the integration domain from `ripple` to `ripple_irrigation`. After updating: remove the old integration entry in Settings → Devices & Services, restart HA, and add **Ripple** again.
