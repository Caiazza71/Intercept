#!/usr/bin/env bash
# Start the realtime host and desktop viewer from the configured Conda environment.
set -euo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
CONDA_ENV="${CONTROLSIM_CONDA_ENV:-controlsim}"

if ! command -v conda >/dev/null 2>&1; then
    echo "error: conda is not available on PATH." >&2
    exit 1
fi

if [[ -z "${DISPLAY:-}" ]]; then
    echo "error: DISPLAY is unset. Connect with X11 forwarding before launching the viewer." >&2
    exit 1
fi

cd "$PROJECT_ROOT"

cleanup() {
    if [[ -n "${host_pid:-}" ]] && kill -0 "$host_pid" 2>/dev/null; then
        kill "$host_pid" 2>/dev/null || true
        wait "$host_pid" 2>/dev/null || true
    fi
}
trap cleanup EXIT INT TERM

echo "Starting ControlSim3D host with Conda environment: $CONDA_ENV"
conda run -n "$CONDA_ENV" python -m simhost --mode realtime &
host_pid=$!

echo "Starting viewer. Select Connect Live, then Start in the viewer window."
conda run -n "$CONDA_ENV" python -m viewer.app
