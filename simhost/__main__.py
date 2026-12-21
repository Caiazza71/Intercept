"""Run the ControlSim3D host."""
import argparse

from simhost.host import Host
from simhost.model import Scenario


def main():
    parser = argparse.ArgumentParser(description="ControlSim3D host")
    parser.add_argument("--scenario", default="config/default_scenario.json")
    parser.add_argument("--observer-port", type=int, default=50202)
    parser.add_argument("--output", default="runs")
    parser.add_argument("--mode", choices=("realtime", "batch"), default="realtime")
    parser.add_argument("--controller", choices=("rk4", "direct"), default="rk4")
    args = parser.parse_args()
    host = Host(Scenario.from_file(args.scenario), args.observer_port,
                wait_for_connection=args.mode == "realtime",
                output_directory=args.output,
                controller_name=args.controller)
    state = host.run(args.mode)
    print("run ended: {} at {:.2f}s".format(state.status, state.time_s))
    print("telemetry: {}".format(host.telemetry.csv_path))


if __name__ == "__main__":
    main()
