"""Run the native Nodus post circuit and save an inspectable tracking trace."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--products", type=Path,
                        help="verified products from an earlier native compile")
    parser.add_argument("--output", type=Path, required=True,
                        help="directory for the CSV and PNG tracking evidence")
    parser.add_argument("--nodus-root", type=Path, default=Path("C:/dev/Powershell/nodus"))
    parser.add_argument("--turing-root", type=Path, default=Path("C:/dev/Powershell/turing"))
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    for path in (Path(__file__).resolve().parent, args.nodus_root, args.turing_root):
        sys.path.insert(0, str(path))

    # Load MachineSim's tensor dependency before the native build, as Studio does.
    from light_table_parts import post_mount
    from nodus_graph import Graph
    from post_nodus_canvas import (StudioPostCircuitCanvas, compile_post_circuit,
                                   load_post_circuit)

    post_mount()
    graph = Graph()
    loaded_ids = ()
    try:
        definitions, loaded_ids = (
            load_post_circuit(graph, args.products, nodus_root=args.nodus_root)
            if args.products else compile_post_circuit(
                graph, args.output / "products", nodus_root=args.nodus_root,
                turing_root=args.turing_root))
        canvas = StudioPostCircuitCanvas(definitions, graph=graph)
        moving = canvas.add_post("tracking")
        held = canvas.add_post("held")
        first_target = min(moving.high_m - 0.002, moving.height_m + 0.010)
        second_target = max(moving.low_m + 0.002, moving.height_m - 0.005)
        canvas.set_target("tracking", first_target)
        rows = []
        for tick in range(1200):
            if tick == 600:
                canvas.set_target("tracking", second_target)
            readings = canvas.step(0.005)
            state = readings["tracking"]
            rows.append({
                "time_s": state["time_s"], "target_m": state["target_m"],
                "height_m": state["height_m"], "error_m": state["error_m"],
                "current_a": state["current_a"], "force_n": state["force_n"],
                "jointHeightM": state["jointHeightM"],
                "held_height_m": readings["held"]["height_m"],
            })
        csv_path = args.output / "post_tracking.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=tuple(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib import pyplot as plt

        fig, axes = plt.subplots(2, 1, figsize=(9, 6), sharex=True,
                                 gridspec_kw={"height_ratios": [2, 1]})
        time = [row["time_s"] for row in rows]
        axes[0].plot(time, [1000 * row["target_m"] for row in rows],
                     label="Assigned height", linewidth=2)
        axes[0].plot(time, [1000 * row["height_m"] for row in rows],
                     label="Machine post height", linewidth=2)
        axes[0].set_ylabel("Fixture height (mm)")
        axes[0].legend()
        axes[0].grid(alpha=0.25)
        axes[1].plot(time, [1000 * row["error_m"] for row in rows],
                     color="tab:red", label="Target − measured")
        axes[1].axhline(0, color="black", linewidth=0.7)
        axes[1].set_ylabel("Error (mm)")
        axes[1].set_xlabel("Studio scene time (s)")
        axes[1].grid(alpha=0.25)
        fig.suptitle("Native Nodus electrical control → MachineSim post slider")
        fig.tight_layout()
        image_path = args.output / "post_tracking.png"
        fig.savefig(image_path, dpi=160)
        plt.close(fig)
        print(f"Trace: {csv_path}")
        print(f"Plot: {image_path}")
        for index in (0, 199, 599, 799, 1199):
            row = rows[index]
            print(f"t={row['time_s']:.3f}s target={row['target_m']*1000:.3f}mm "
                  f"height={row['height_m']*1000:.3f}mm error={row['error_m']*1000:.3f}mm "
                  f"current={row['current_a']:.4f}A")
        assert abs(held.height_m - held.origin_m) < 0.001
        return 0
    finally:
        graph.close()
        for tool_id in loaded_ids:
            graph.unload_plugin(tool_id)


if __name__ == "__main__":
    raise SystemExit(main())
