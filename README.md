# ControlSim3D

ControlSim3D is an independent, viewer-first fork of `ControlSim`. It keeps the
existing 2D project unchanged while establishing a standard-library 3D visual
foundation for a later simulation model.

## First Milestone

- perspective `x` / `y` ground plane with `z` altitude;
- orbit, pan, and dolly camera controls;
- altitude stems, ground grid, entity markers, waypoint route, and final target;
- a deterministic sample scene only -- no shared protocol, controller, or
  physics model yet.

Run it from this directory:

```powershell
python -m viewer.app
python -m unittest discover -s tests -v
```


For live simulation data, start the host and then select **Connect live** in
the viewer:

```powershell
python -m simhost --mode realtime
```

The browser viewer is served by the host at `http://127.0.0.1:50203/`.
The existing Tk viewer remains available as the lightweight debug client.

The realtime host waits for the viewer to connect, then remains paused until
you select **Play**. Batch mode starts immediately without requiring a viewer,
which makes it suitable for automated or headless testing.

## Controls

- Drag with the left mouse button to orbit.
- Drag with the right mouse button to pan the camera focus.
- Use the mouse wheel to dolly in or out.
- Select **Reset view** to restore the initial camera.

## Next Milestone

Extend the current position-only model with velocity vectors and vehicle
dynamics. The viewer now consumes the host's JSON-lines `MISSION` and `STATE`
records over local TCP; it retains the sample scene until a live connection is
made. The 2D `ControlSim` folder remains the stable baseline throughout that
work.

## Controllers

Pursuer guidance is selected independently from the authoritative host through
`--controller rk4` (default) or `--controller direct`. Controller modules in
`controllers/` receive a sensor snapshot and return a three-axis acceleration
command. The shared RK4 integration primitive also lives there, making new
guidance implementations self-contained and easy to swap.
