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
- a legacy Tk viewer and an in-progress Panda3D viewer migration.

The simulation is intentionally separated into truth, sensing, guidance, entity
dynamics, host/protocol, and viewer concerns. Preserve that separation.

Favor modular, data-driven extension points over role-specific branches. New
entities, sensors, controllers, and visuals should be described by their
records and rendered or processed by iteration where possible; do not add
special-case pursuer/target logic merely because those are the first current
programs. The current World remains pursuer/target-specific, so evolve that
orchestrator deliberately before claiming general multi-entity simulation.
  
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
  app.py                     Legacy Tk implementation; launches Panda3D.
  panda3d_live.py            Current Panda3D live-viewer baseline.
  orbit_camera.py            UI-neutral orbit/pan/zoom camera math.
  live_connection.py         UI-neutral live host socket and record queue.
  entity_layer.py            Panda3D entity markers, labels, velocity vectors.
  sensor_layer.py            Panda3D sensor-range spheres.
  mission_overlay.py         Panda3D route/objective rendering from MISSION.
  session.py                 UI-neutral live/replay session state.
  open3d Deprecated/         Superseded Open3D prototypes; retain for reference.

tests/
  Unit, host, replay, sensor, controller, camera, and viewer coverage.

resources/screenshots/
  Viewer screenshots used by README.md.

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

### Panda3D Environment

The active Linux development environment is:

```text
controlsim
Python 3.10
Panda3D installed from conda-forge
```

Use explicit commands when needed:

```bash
conda run -n controlsim python -m simhost --mode realtime
conda run -n controlsim python -m viewer.app
conda run -n controlsim python -m unittest discover -s tests -v
```

The desktop viewer needs an active X display. Over SSH, connect from Windows
with X11 forwarding and a running local X server. The X11 transport is
functional but can be laggy; do not mistake that display latency for simulation
or Panda3D behavior.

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
      "id": "0001",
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
      "id": "0002",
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

- `World`/`Simulation` owns tick sequencing.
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
- Pursuer currently selects the closest known `foe` track.
- The pursuer does not launch without at least one target track.
- Local seeker tracks take priority over external tracks.

### Sensors

- Static sensors live in `sensors.static`.
- Dynamic/moving sensors are reserved in `sensors.dynamic`.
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

- `MISSION`: generic entity metadata, sensor metadata, route, target objective,
  route visibility, and optional altitude plane.
- `STATE`: generic per-entity authoritative position/velocity plus legacy
  pursuer/target compatibility fields and run status.
- `RUN`: exact completed telemetry CSV path.
- `EVENT`, `TIMING`: supplementary notifications.

The viewer must not derive authoritative replay state from raw CSV rows. Use
`simhost.replay.load_state_records()` or `ViewerSession`.

Telemetry:

- CSV contains canonical state frames.
- Adjacent JSON contains run metadata: resolved seed, mission data, static
  sensor metadata, route visibility, and other viewer aids.

## Viewer Migration Status

### Current Active Entry Path

```text
viewer.app -> viewer.panda3d_live
```

`viewer/app.py` retains the legacy Tk classes for feature reference and
regression comparison, but its `main()` function launches the Panda3D viewer.
Do not delete the legacy Tk implementation until Panda3D has feature parity and
regression coverage.

`viewer/panda3d_live.py` is intentionally an incremental live-only baseline:

- ground and positive X/Y/Z axes;
- Connect Live and Start controls;
- dynamic entity markers, labels, and velocity vectors;
- dynamic static-sensor and entity-local sensor-range visualization;
- mission route, waypoint, objective, and altitude-plane rendering;
- entity drop lines, fixed-sensor range labels, keyboard camera controls, and
  Reset View;
- entity and sensor rendering driven by `MISSION.entities`, `MISSION.sensors`,
  and `STATE.entities` loops rather than pursuer/target field names.

The host World remains pursuer/target-specific. Generic viewer records make
the rendering path extensible, but they do not mean arbitrary multi-entity
simulation orchestration is complete.

The prior Open3D prototype files are retained under `viewer/open3d Deprecated/`
for historical reference. Do not delete them without explicit user approval.

The legacy Tk viewer is reference only and is not used going forward. It may keep
the old pursuer/target field names.

### Recommended Restoration Order

Add only one visual/control feature at a time and manually test after each:

1. Confirm Panda3D live connect/start and moving generic entity markers.
2. (Done) Target objective and mission-route rendering from MISSION records.
3. Render seeker field-of-view/cone and aim-point diagnostics generically.
4. Add scenario file chooser / `LOAD_SCENARIO`.
5. Restore replay CSV loading and stepping through a UI-neutral session model.
6. Restore timeline, playback speed, and graph support.
7. (Done) Keyboard camera controls and reset view.
8. Remove/retire Tk only after parity and regression coverage.

## Testing Guidance

Run the full suite after model/controller/protocol changes:

```powershell
python -m unittest discover -s tests -v
```

In the Panda3D environment:

```bash
conda run -n controlsim python -m unittest discover -s tests -v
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
- Do not use destructive deletion commands because the permissions of the org
  do not allow it.
- The user specifically requested that existing viewer prototypes not be
  deleted. Keep legacy Tk and deprecated Open3D files while Panda3D reaches
  feature parity.
- Avoid broad package-install or Conda commands unless explicitly requested.
  The user often runs package/environment commands personally to monitor them.
- Do not mistake a `KeyboardInterrupt` from the host/viewer for a simulation
  bug when the user intentionally closed it.
- Use scenario-level `seed` as the only random seed authority.
- Keep paths ASCII and use absolute paths in automated edits.
- The user favors incremental, visually testable changes over large rewrites.
