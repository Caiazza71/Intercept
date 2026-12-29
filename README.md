# ControlSim3D

ControlSim3D is a 3D simulation test bed for learning and
experimenting with feedback control, guidance, estimation, and pursuit
problems. Turning textbook problems and examples into visual, learning experience for myself. 

It serves to help me expand not only my coding skills, but my AI Agent skills as well. My day-to-day job as a software engineer sees me using almost none of these tools, so I created this lofty project as a goal to help me learn in as many ways as possible.

Rather than treating a guidance law as a black box, a scenario can
make its target path, sensor error, observation delay, vehicle limits, and
resulting telemetry visible. The goal is to be able to build intuition by changing parameters and observing why the behavior changes.

## Screenshots

### Panda3D Viewer (current)

The Panda3D viewer, showing the control panel, mission route, and objective:

![Panda3D viewer with control panel](resources/screenshots/panda3d-viewer.png)

A closer look at the scene in the preset waypoint scenario:

![Waypoint route and objective](resources/screenshots/waypoint-route.png)

### Tk Viewer (legacy, reference only)

Live mode:

![Tk viewer in live mode](resources/screenshots/tk-live.png)

Replay mode, with playback controls and a timeline:

![Tk viewer in replay mode](resources/screenshots/tk-replay.png)

Replay graphs, with a cursor linked to the timeline:

![Tk replay graphs](resources/screenshots/tk-graphs.png)

## AI Agent Usage and Contributions
Firstly, **AI Agents have been, and will continue to be used when working on this project**

However, with that out of the way I can get into some more detail about that statement. I am using AI agents like Devin-Fed and Claude to help accellerate learning. It is helping to build the simulation, complete mass changes, reworks, add features, and expand existing program structure. But, it is not being used in planning the project, directing project code architecture, or in any of the core controller ideas and implementations. That is what I aim to learn myself. ***AI in this project is accellerating my learning, not learning for me.***

## Learning Test Bed

My main references and textbooks that I am currently working through and learning from are listed here. This is not a hardened regiment of learning for me, it is more reference material to go off of when implementing new solutions or concepts.

- [Underactuated Robotics](https://underactuated.csail.mit.edu/) by Russ
  Tedrake;
- Paul Zarchan's *Tactical and Strategic Missile Guidance*;
- feedback-control analysis and design practice-problem texts, including
  *Feedback Control Systems Analysis and Design*.

It is very much worth noting that this simulator ***is not*** a high-fidelity or certification-grade flight model. I chose to instead go for a more clear, deterministic behavior profile so that it makes new ideas easy to implement and revise as the learning exercises become more advanced.

## Core Ideas

- **Separate Components.** Central truth state simulation, modular entities, modular sensors and sensor fusion network, externalized TCP connected Viewer app, and interchangable core guidance controllers. Ensure expandable program structure and classes so adding features or testing new control methods is **easy and quick.**
- **Scenario Based Experiments.** Scenario JSON defines entities, controller
  parameters, sensor behavior, timing, and terminal conditions. This makes a
  case reviewable without embedding every experiment in code. Also allows batch testing and randomization of waypoints and behavior so solutions are not optimized for one mission profile.
- **Keep runs repeatable.** A scenario seed controls randomized behavior. Each
  run writes CSV telemetry and JSON metadata so a result can be replayed in the viewer and analyzed. 
- **Controlling Information Exposure.** Radar latency, measurement noise, seeker
  range/FOV/slew limits, and track selection are modelled explicitly in the sim through a sensor network. Adds another layer or reaction the control systems have to deal with

<br><br>

## Current Capabilities

- 3D target and pursuer entities with acceleration and slowdown limits;
- waypoint, randomized-waypoint, top-down, and ground-follow target guidance;
- direct-pursuit, predicted-intercept, and ground-follow pursuer guidance;
- static radar and entity-local seeker observations with delay, noise, field of
  view, range, and gimbal-slew behavior;
- realtime or batch simulation, TCP observer records, telemetry, and replay;
- a desktop viewer for live state and replay inspection.

- Core Sim:
  - Stepped truth state simulation
  - Expose Port for TCP Viewer connection
  - Run Batch tests 
  - WIP WIP WIP WIP
- Viewer:
  - Connected Live View mode to see simulation playing out in realtime
  - WIP WIP WIP
- Entities
  - WIP WIP WIP
- Sensors
  - WIP WIP WIP
- Scenarios
  - Top Down
    - Direct Path to target -> Climb to target alt -> Dive at minimum range
  - Ground Follow
    - Direct Path to target -> Adjust to desired Altitude above ground level -> Parabolic Dive at min distance away. 
  - Direct Path
    - Path Directly From current location to target location
  - Waypoint Mission
    - Randomized Waypoint missions
    - Pre-determined Waypoint mission

<br><br>

## Project Milestones

While working through this project I have a LOT of ideas on where this should go, so this sections serves both to show me what i want to do and also document how far its come.

### v0.1 - 3D Viewer Foundation (complete)

- After starting with ControlSim2D, I knew that the jump to 3d needed to happen early before too many features got involved so I kept the original 2D `ControlSim` project independent while creating this separate 3D learning environment.
- Established a 3D coordinate convention, ground reference, camera controls,
  entity markers, route display, and target objective visualization.
- Completed regression testing to ensure forward movement of project feature set when transitioning to 3D from 2D

### v0.2 - Deterministic Simulation and Replay Expansion (complete)

- Added scenario-driven world state, pursuer and target entities, realtime and
  batch host modes, observer records, CSV telemetry, and JSON sidecar metadata.
- Made seeded runs reproducible and replayable without reconstructing state
  from raw telemetry rows in the viewer.
- Implemented sensor network feature to control information being sent to each entity.
- Added modular controller configuration and target/pursuer guidance options over hardcoded code.

### v0.2.1 - Sensing, and Scenario Experiments Expansion (complete)

- Added delayed and noisy ground-radar observations plus entity-local seeker
  behavior, including range, field-of-view, cueing, and slew constraints.
- Added shared flight-path profiles and extrememly rudimentary example scenarios for waypoint, top-down, ground-follow, and intercept experiments.

### v0.3 - Viewer Rewrite (in progress)

- Preserve the working legacy Tk viewer while the new viewer is restored in
  small, manually verifiable increments.
- Move from TK based 3d viewer to something more suited to the workflow this project is starting to take on. 
- Use Panda3D as the new viewer implementation, with dynamic rendering driven
  by generic protocol entity and sensor records.
- Perform regression testing on the new Panda3D viewer to support old features.

### v0.4 -  Debugging Views and Expansion of Entity Simulation Constraints :
- Add more debugging views and live graphing of simulation during runs.
- Add Expanded flight constraints and simulations of things like turn rate, simulated roll and pitch, smiulated actuator limits etc

### Next Milestones
- **v0.5 - Sensing Sensing Sensing:** Add more sensor types, moving sensors, and expand track simulation logic to support foe entities preforming evasive manuvers.

- **v0.6 - Taking Evasive Manuvers:** Add in dynamic logic for foe enemies to take evasive manuvers and attempt to outsmart incoming friendly interception

- **v0.7 - Hardware-In-the-Loop :** Integrate the support to have control logic performed by hardware in the testing loop. Starting with UART or USB Serial connections to basic ESP32 or Arduino boards.

- **v1.0 - Software and HIL testing platfom:** Stable release with support for hardware, and software implementations of controllers, fully formed sensor network, true 3d environment viewer, support for advanced foe behavior, and much more.

<br><br>



## Running

Run commands from the repository root. On Linux, `scripts/run_linux.sh` starts
both the realtime host and viewer from the `controlsim` Conda environment:

```bash
bash scripts/run_linux.sh
```

The viewer requires an active X display. To use a differently named Conda
environment, set `CONTROLSIM_CONDA_ENV` before launching the script:

```bash
CONTROLSIM_CONDA_ENV=my-environment bash scripts/run_linux.sh
```

To launch the host and viewer separately:

```bash
python -m simhost --mode realtime
python -m viewer.app
```

In realtime mode, start the host, select **Connect Live** in the viewer, and
then select **Start**. Batch mode starts immediately and is suitable for
headless or automated runs:

```bash
python -m simhost --mode batch
```

The host also serves the browser viewer at `http://127.0.0.1:50203/`.

## Experiments

The default scenario is `scenario/default_scenario.json`. It defines a
friendly pursuer, a foe target, a static ground radar, and an entity-local
seeker. Controller selection and all controller-specific values live in the
entity's `controller` object:

```json
"controller": {
  "type": "rk4",
  "parameters": {}
}
```

Use the supplied scenarios as focused starting points, then copy and modify one
variable at a time: sensor latency, target route, controller parameters,
acceleration authority, seeker limits, or the scenario seed. Run output is
written under `runs/` and includes a CSV state history plus adjacent JSON
metadata.

## Verification

Run the test suite after changes to the model, controllers, scenario schema, or
observer protocol:

```bash
python -m unittest discover -s tests -v
```

For architecture notes, scenario-schema details, and the Panda3D migration
status, see `AGENTS.md`.
