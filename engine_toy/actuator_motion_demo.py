"""Record the native post and gimbal motor response for inspection and filming."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--products", type=Path, help="verified native row products")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--nodus-root", type=Path, default=Path("C:/dev/Powershell/nodus"))
    parser.add_argument("--turing-root", type=Path, default=Path("C:/dev/Powershell/turing"))
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    for path in (Path(__file__).resolve().parent, args.nodus_root, args.turing_root):
        sys.path.insert(0, str(path))
    from light_table_parts import gimbal_mount, post_mount
    from nodus_graph import Graph
    from post_nodus_canvas import (StudioActuatorCanvas, compile_actuator_circuit,
                                   load_actuator_circuit)

    graph = Graph()
    loaded_ids = ()
    try:
        definitions, loaded_ids = (
            load_actuator_circuit(graph, args.products, nodus_root=args.nodus_root)
            if args.products else compile_actuator_circuit(
                graph, args.output / "products", nodus_root=args.nodus_root,
                turing_root=args.turing_root))
        canvas = StudioActuatorCanvas(definitions, graph=graph)
        post = canvas.add_post("post", machine=post_mount())
        canvas.add_gimbal("gimbal", machine=gimbal_mount())
        canvas.set_target("post", post.height_m + 0.005)
        canvas.set_gimbal_target("gimbal", yaw_deg=30.0, pitch_deg=-20.0)
        rows = []
        for tick in range(800):
            state = canvas.step(0.005)
            rows.append({
                "time_s": state["post"]["time_s"],
                "post_target_mm": 1000 * state["post"]["target_m"],
                "post_height_mm": 1000 * state["post"]["height_m"],
                "post_error_mm": 1000 * state["post"]["error_m"],
                "yaw_target_deg": state["gimbal.yaw"]["target_deg"],
                "yaw_angle_deg": state["gimbal.yaw"]["angle_deg"],
                "yaw_error_deg": state["gimbal.yaw"]["error_deg"],
                "pitch_target_deg": state["gimbal.pitch"]["target_deg"],
                "pitch_angle_deg": state["gimbal.pitch"]["angle_deg"],
                "pitch_error_deg": state["gimbal.pitch"]["error_deg"],
                "yaw_current_a": state["gimbal.yaw"]["current_a"],
                "pitch_current_a": state["gimbal.pitch"]["current_a"],
            })
        csv_path = args.output / "actuator_motion.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=tuple(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        import matplotlib
        matplotlib.use("Agg")
        from matplotlib import pyplot as plt
        time = [row["time_s"] for row in rows]
        fig, axes = plt.subplots(3, 1, figsize=(9, 7), sharex=True)
        for axis, prefix, label in zip(axes, ("yaw", "pitch", "post"),
                                       ("Yaw (deg)", "Pitch (deg)", "Post (mm)")):
            target = "post_target_mm" if prefix == "post" else f"{prefix}_target_deg"
            measured = "post_height_mm" if prefix == "post" else f"{prefix}_angle_deg"
            axis.plot(time, [row[target] for row in rows], "--", label="Assigned")
            axis.plot(time, [row[measured] for row in rows], label="Measured")
            axis.set_ylabel(label)
            axis.grid(alpha=0.25)
            axis.legend(loc="lower right")
        axes[-1].set_xlabel("Studio scene time (s)")
        fig.suptitle("Nodus electrical circuit → Machine gimbal yaw/pitch and post")
        fig.tight_layout()
        image_path = args.output / "actuator_motion.png"
        fig.savefig(image_path, dpi=160)
        plt.close(fig)
        print(f"Trace: {csv_path}")
        print(f"Plot: {image_path}")
        last = rows[-1]
        print(f"Final errors: yaw={last['yaw_error_deg']:.3f} deg, "
              f"pitch={last['pitch_error_deg']:.3f} deg, "
              f"post={last['post_error_mm']:.3f} mm")
        return 0
    finally:
        graph.close()
        for tool_id in loaded_ids:
            graph.unload_plugin(tool_id)


if __name__ == "__main__":
    raise SystemExit(main())
