# ControlSim3D Agent Handoff

This document is durable context for future coding agents. Read it before
editing the simulation, scenario schema, or viewer.

## Project Purpose

ControlSim3D is a deterministic Python 3D pursuit simulation with:

- a target entity following configurable guidance,
- a friendly pursuer that tracks foe observations,
- static and entity-local sensors,
- a TCP observer protocol for live viewers,
- CSV telemetry plus JSON sidecar metadata for replay,
- a legacy Tk viewer and an in-progress Open3D viewer migration.

The simulation is intentionally separated into truth, sensing, guidance, entity
dynamics, host/protocol, and viewer concerns. Preserve that separation.
  
## Directory Map

```text
config/
  flight-pathing.json       Shared flight-path guidance profiles.
  .gitkeep                  Reserved for non-scenario application config.

scenario/
  default_scenario.json                     Current default host scenario.
  default_preset_waypoint_mission.json      Preset waypoint example.
  Ground_follow_basic.json                  Ground-follow example.
  top_down_attack.json                      Top-down example.
  RK4-Weakness-Scenario.json                Guidance test scenario.
  RK4_Only_Success_OP_Pursuer.json          Recorded/strong pursuer scenario.

controllers/
  base.py                    Shared records, vector math, acceleration helpers.
  direct_pursuit.py          Direct pursuer guidance.
  rk4_intercept.py           RK4-style predicted-intercept pursuer guidance.
  ground_follow.py           Shared altitude/ground-follow desired velocity.
  ground_follow_pursuit.py  Pursuer ground-follow controller.
  target_waypoint.py         Preset waypoint target guidance.
  target_randomized_waypoint.py
  target_top_down.py         Climb-in / level-in / terminal-dive target guidance.
  target_ground_follow.py    Target ground-follow guidance.
  __init__.py                Pursuer and target controller factories.

entities/
  base.py                    Immutable EntityState, StepContext, EntityResult.
  pursuer.py                 Track selection and pursuer integration.
  target.py                  Target controller delegation and route events.

simhost/
  model.py                   Scenario parsing, configs, World/Simulation.
  sensor_network.py          Track, observation, range seeker/radar behavior.
  host.py                    Realtime/batch lifecycle and observer TCP server.
  observer_protocol.py       Viewer-neutral records: MISSION/STATE/RUN/etc.
  telemetry.py               CSV telemetry and sidecar JSON metadata.
  replay.py                  CSV -> canonical STATE records.
  web_server.py              Lightweight state endpoint.
  __main__.py                CLI entry point.

viewer/
  app.py                     Legacy Tk implementation; current entry switch.
  session.py                 UI-neutral live/replay session state.
  open3d_scene.py            Earlier broad Open3D prototype; retain, do not delete.
  open3d_live.py             Current minimal live-only Open3D baseline.

tests/
  Unit, host, replay, sensor, controller, camera, and viewer coverage.

runs/
  Generated telemetry CSVs and adjacent JSON metadata. Do not treat as source.
```

## Running The Project

Run from the project root:

```powershell
python -m simhost --mode realtime
python -m viewer.app
python -m unittest discover -s tests -v
```

The host default scenario is:

```text
scenario/default_scenario.json
```

Use `--mode`, not `-mode`.

### Open3D Environment

The old Anaconda 2021 Python 3.8 base environment installed Open3D but could
not load its native DLL. A user-level Conda environment was created:

```text
controlsim-open3d
Python 3.10
Open3D 0.20.0
Matplotlib installed
```

Activation did not persist reliably in the terminal integration. Use explicit
commands when needed:

```powershell
conda run -n controlsim-open3d python -m simhost --mode realtime
conda run -n controlsim-open3d python -m viewer.app
conda run -n controlsim-open3d python -m unittest discover -s tests -v
```

The configured corporate proxy can intercept loopback HTTP requests. For the
web-server test in the Open3D environment, set:

```powershell
$env:NO_PROXY = "localhost,127.0.0.1"
$env:no_proxy = "localhost,127.0.0.1"
```

Do not install `pybind` or `pybind11` to fix Open3D. `open3d.cpu.pybind` is
Open3D's compiled internal extension and is unrelated to the PyPI `pybind`
package.

## Scenario Schema

The modular schema is required. Legacy root-level `pursuer`/`target` schema and
string-only controller selection were intentionally removed.

```json
{
  "name": "Example",
  "dt_s": 0.05,
  "seed": 0,
  "max_time_s": 45.0,
  "hit_radius_m": 20.0,
  "sensors": {
    "static": [],
    "dynamic": []
  },
  "entities": [
    {
      "id": "pursuer-1",
      "title": "Pursuer",
      "designation": "friendly",
      "program": "pursuer",
      "position_m": [0.0, 0.0, 35.0],
      "speed_m_s": 120.0,
      "controller": {
        "type": "rk4",
        "parameters": {}
      },
      "sensors": []
    },
    {
      "id": "target-1",
      "title": "Target",
      "designation": "foe",
      "program": "target",
      "position_m": [1000.0, 400.0, 800.0],
      "speed_m_s": 70.0,
      "final_target_m": [100.0, 100.0, 0.0],
      "controller": {
        "type": "top-down",
        "parameters": {
          "flight_pathing_profile": "top-down-attack"
        }
      },
      "sensors": []
    }
  ]
}
```

Every controller must be an object:

```json
"controller": {
  "type": "controller-name",
  "parameters": {}
}
```

Controller-specific configuration belongs in `parameters`, not on the entity:

```json
"controller": {
  "type": "waypoint",
  "parameters": {
    "waypoints": [[800.0, 300.0, 600.0]],
    "waypoint_radius_m": 15.0
  }
}
```

`seed: 0` is a deliberate request for a newly generated nonzero run seed.
The resolved seed is written to telemetry sidecar JSON so the run can be
reproduced.

## Simulation Architecture

### World and Entities

- `World`/`Simulation` owns tick sequencing and RK4 integration.
- Entity contracts in `entities/base.py` are immutable.
- Controllers decide desired acceleration/velocity; entity dynamics applies
  acceleration/slowdown limits.
- Future turn-rate / bank / heading constraints belong in entity dynamics, not
  the World and not controller logic.
- The world implementation is still mostly pursuer/target-specific despite
  modular scenario entries. Do not claim arbitrary multi-entity orchestration
  is complete without refactoring World state/observer schemas.

### Designations and Tracking

- Entities use `designation`: `friendly` or `foe`.
- Pursuer selects the closest known `foe` track.
- The pursuer does not launch/guidance-step without at least one target track.
- Local seeker tracks take priority over external tracks.

### Sensors

- Static sensors live in `sensors.static`.
- Dynamic sensors are reserved in `sensors.dynamic`.
- Entity-local sensors live in each entity's `sensors` array.
- The default static source is a noisy, delayed ground radar.
- Radar delay is one simulation tick (`0.05 s` in default scenarios).
- Radar noise and randomized waypoint behavior use the single resolved global
  scenario seed.

The pursuer seeker currently supports:

- range,
- optical field of view,
- gimbal slew envelope,
- external-radar cueing before local acquisition,
- boresight publication for viewers.

The seeker affects observation/lock, not the pursuer controller's desired
intercept direction.

## Controller Details

### Pursuer Controllers

- `direct`: aim at observed target position.
- `rk4`: predict intercept against target velocity.
- `ground-follow`: RK4 predicted intercept with shared ground-follow path
  shaping. It requires:

```json
"controller": {
  "type": "ground-follow",
  "parameters": {
    "flight_pathing_profile": "ground-follow"
  }
}
```

### Target Controllers

- `waypoint`: uses supplied waypoint array.
- `randomized-waypoint`: generates deterministic intermediate waypoints using
  the global scenario seed.
- `top-down`: climbs toward the target while moving in x/y, levels in, then
  terminal-dives.
- `ground-follow`: moves toward final target at ground clearance and descends
  near terminal range.

### Flight Profiles

`config/flight-pathing.json` stores shared profiles:

- `top-down-attack`
  - `climb_altitude_m`
  - `max_climb_rate_m_s`
  - `dive_horizontal_range_m`
  - `altitude_tolerance_m`
- `ground-follow`
  - `ground_altitude_m` (currently flat world ground at zero)
  - `cruise_height_m`
  - `descent_start_range_m`
  - `max_altitude_change_rate_m_s`
  - `altitude_hold_gain_s_inv`

Ground-follow uses rate-limited altitude velocity concurrently with horizontal
travel. The proportional hold gain was added to prevent bang-bang oscillation
around the desired clearance.

Top-down terminal entry is based on x/y range only. Once inside
`dive_horizontal_range_m`, it must remain in terminal guidance regardless of
altitude. This prevents oscillation between climb/level/dive.

## Host And Viewer Protocol

The host sends newline-delimited JSON records over TCP observer port `50202`.
Important records:

- `MISSION`: route, target objective, radar/seeker metadata, route visibility,
  and optional altitude plane.
- `STATE`: authoritative per-tick position/velocity/status state.
- `RUN`: exact completed telemetry CSV path.
- `EVENT`, `TIMING`: supplementary notifications.

The viewer must not derive authoritative replay state from raw CSV rows. Use
`simhost.replay.load_state_records()` or `ViewerSession`.

Telemetry:

- CSV contains canonical state frames.
- Adjacent JSON contains run metadata: resolved seed, mission data, static
  sensor metadata, route visibility, and other viewer aids.

## Legacy Tk Viewer

`viewer/app.py` contains the prior fully featured Tk implementation:

- live host connection,
- scenario loading,
- replay loading and timeline,
- graphs and numeric readouts,
- 3D Canvas projection,
- radar sphere, seeker cone, route/target aid visuals,
- keyboard controls.

The `main()` function currently launches the minimal Open3D viewer. A commented
line exists for switching back during development:

```python
# Viewer3D().mainloop()  # Legacy Tk viewer development switch.
```

Do not delete the legacy implementation until Open3D has feature parity and
regression coverage.

## Open3D Migration Status

### Current Active Entry Path

```text
viewer.app -> viewer.open3d_live
```

`viewer/open3d_live.py` is intentionally minimal:

- solid 100 km x 100 km ground surface (not a flat LineSet),
- positive X/Y/Z axis lines,
- pursuer and target sphere meshes from live `STATE` records,
- Connect Live and Start buttons,
- a status label,
- initial camera focus `(200, 200, 20)`,
- initial eye `(-800, -800, 1000)`,
- camera Z clamp at `z >= 1`.

The broad first Open3D prototype remains in `viewer/open3d_scene.py`. Do not
delete it without explicit user approval; it has replay/session/mission
experiments but was culled from the active path after Open3D AABB failures.

`viewer/session.py` is UI-neutral and should become the common state source for
Open3D live/replay support. It supports mission records, live records, replay
CSV loading, metadata loading, and replay stepping.

### Important Open3D Constraints

- A perfectly flat `LineSet` at `z = 0` has an empty AABB in this Open3D 0.20
  Windows/Vulkan setup and can crash scene creation.
- Use a thin solid ground mesh for floors.
- A combined X/Y/Z `LineSet` is safe because the Z line gives it nonzero
  three-dimensional bounds.
- The current viewer can show a Vulkan postcondition warning/error on close:

```text
Please explicitly call terminate() while the VkDevice is still alive.
```

`Application.terminate()` does not exist in this Open3D build; the code calls
`quit()`. Treat shutdown handling as a known platform/library issue to resolve
after stable feature restoration.
- Verify GUI behavior manually. Headless/unit checks cannot validate the native
  Open3D window or Vulkan lifecycle.

### Recommended Restoration Order

Add only one visual/control feature at a time and manually test after each:

1. Confirm minimal live connect/start and moving entity markers.
2. Add entity labels and velocity vectors.
3. Add target objective marker.
4. Add static ground radar visualization.
5. Add seeker cone and aim point.
6. Add scenario file chooser / `LOAD_SCENARIO`.
7. Restore replay CSV loading and stepping through `ViewerSession`.
8. Restore timeline and playback speed.
9. Restore Matplotlib replay graph window.
10. Restore keyboard camera controls and camera state preservation.
11. Remove/retire Tk only after parity.

## Testing Guidance

Run the full suite after model/controller/protocol changes:

```powershell
python -m unittest discover -s tests -v
```

In the Open3D environment:

```powershell
$env:NO_PROXY = "localhost,127.0.0.1"
$env:no_proxy = "localhost,127.0.0.1"
conda run -n controlsim-open3d python -m unittest discover -s tests -v
```

Useful focused tests:

```powershell
python -m unittest tests.test_controllers -v
python -m unittest tests.test_sensor_network -v
python -m unittest tests.test_target_entity -v
python -m unittest tests.test_viewer_replay -v
```

Generated verification output directories are disposable. Examples created
during previous work include `*_check/` directories at project root. Do not
delete user data or `runs/` without explicit permission.

## Agent Working Rules For This Project

- Preserve user changes and do not revert unrelated edits.
- Do not use destructive deletion commands without explicit permission.
- The user specifically requested that existing Open3D prototype files not be
  deleted. Add new modules or update files in place instead.
- Avoid broad package-install or Conda commands unless explicitly requested.
  The user often runs package/environment commands personally to monitor them.
- Do not mistake a `KeyboardInterrupt` from the host/viewer for a simulation
  bug when the user intentionally closed it.
- Use scenario-level `seed` as the only random seed authority.
- Keep paths ASCII and use absolute paths in automated edits.
- The user favors incremental, visually testable changes over large rewrites.
