"""Identify parallel native tracks used to paint a power copper area (dimensions in mm)."""
import math
from collections import defaultdict

POWER_CLASSES = {"GND", "PWR_LOW", "PWR_MAIN", "PWR_HI", "SW"}


def duplicate_tracks(segs):
    """Report a straight track fully covered along its centerline by an equal or wider track."""
    lines = defaultdict(list)
    for layer, x, y, end_x, end_y, width, arc, *_ in segs:
        if arc or width <= 0 or (x == end_x and y == end_y):
            continue
        # Use the dominant axis so the slope stays within [-1, 1].
        vertical = abs(end_y - y) > abs(end_x - x)
        a, b, c, d = (y, x, end_y, end_x) if vertical else (x, y, end_x, end_y)
        slope = (d - b) / (c - a)
        key = (layer, vertical, round(slope, 10), round(b - slope * a, 8))
        lines[key].append((min(a, c), max(a, c), width, (x + end_x) / 2, (y + end_y) / 2))
    for group in lines.values():
        active, reported = [], set()
        for start, end, width, x, y in sorted(group, key=lambda row: (row[0], -row[1], -row[2])):
            active = [(e, w) for e, w in active if e > start]
            if any(e >= end and w >= width for e, w in active):
                if (start, end) not in reported:
                    reported.add((start, end))
                    yield x, y
            else:
                active.append((end, width))


def width_steps(segs):
    """Find simple two-track joints that deserve a source-object taper review (single net)."""
    endpoints = defaultdict(list)
    for layer, x, y, x2, y2, width, arc, *_ in segs:
        if width <= 0 or (x == x2 and y == y2):
            continue
        for px, py in ((x, y), (x2, y2)):
            endpoints[(layer, round(px, 6), round(py, 6))].append((width, arc))
    for (layer, x, y), edges in endpoints.items():
        if len(edges) != 2 or any(arc for _, arc in edges):
            continue
        narrow, wide = sorted(width for width, _ in edges)
        if wide - narrow > 0.001:
            yield {"layer": layer, "at_mm": [x, y], "widths_mm": [narrow, wide]}


def merged_runs(intervals, min_overlap):
    """Reassemble collinear split tracks before looking for a shared span."""
    result = []
    for start, end in sorted(intervals):
        if result and start <= result[-1][1] + 0.002:
            result[-1][1] = max(end, result[-1][1])
        else:
            result.append([start, end])
    return [run for run in result if run[1] - run[0] >= min_overlap]


def common_spans(rows, min_overlap):
    indices = [0] * len(rows)
    while all(i < len(row) for i, row in zip(indices, rows)):
        active = [row[i] for i, row in zip(indices, rows)]
        start = max(run[0] for run in active)
        end = min(run[1] for run in active)
        if end - start >= min_overlap:
            yield (start + end) / 2
        for i, run in enumerate(active):
            if run[1] == end:
                indices[i] += 1


def parallel_track_bands(segs):
    """Yield witness points for four neighbouring lanes sharing a long straight span.

    Supply one native net/layer at a time. Filled polygons and arc approximations
    are excluded at the input; this check cannot infer the primitive type from Gerber.
    """
    families = defaultdict(lambda: defaultdict(list))
    for layer, x, y, end_x, end_y, width, arc, *_ in segs:
        dx, dy = end_x - x, end_y - y
        if arc or width <= 0 or math.hypot(dx, dy) < 0.001:
            continue
        # Work in the direction of the track, independent of drawing order.
        angle = round(math.degrees(math.atan2(dy, dx)) % 180, 2) % 180
        ux, uy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        lane = round((ux * (y + end_y) - uy * (x + end_x)) / 2, 3)
        ends = sorted((ux * x + uy * y, ux * end_x + uy * end_y))
        families[(angle, round(width, 3))][lane].append(ends)

    for (angle, width), lanes in families.items():
        span = max(2.0, 4 * width)
        rows = [(lane, merged_runs(runs, span)) for lane, runs in sorted(lanes.items())]
        rows = [(lane, runs) for lane, runs in rows if runs]
        ux, uy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        for i in range(len(rows) - 3):
            band = rows[i:i + 4]
            if any(b[0] - a[0] > 1.5 * width + 0.002 for a, b in zip(band, band[1:])):
                continue
            mid_lane = (band[0][0] + band[-1][0]) / 2
            for along in common_spans([runs for _, runs in band], span):
                yield (ux * along - uy * mid_lane, uy * along + ux * mid_lane)


def overdraw_clusters(segs, min_segments=32, min_ratio=1.2):
    """Screen dense connected tracks for redundant copper, including short nested loops.

    Input is one native net/layer. Report review candidates, not electrical faults.
    Polygons for actual zones, pads, teardrops and vias do not belong in segs.
    """
    from shapely import STRtree, union_all
    from shapely.geometry import LineString

    strokes, areas = [], []
    for _, x, y, end_x, end_y, width, arc, *_ in segs:
        length = math.hypot(end_x - x, end_y - y)
        if arc or width <= 0 or length < 0.001:
            continue
        strokes.append(LineString([(x, y), (end_x, end_y)]).buffer(width / 2, quad_segs=8))
        areas.append(length * width)
    if len(strokes) < min_segments:
        return
    index = STRtree(strokes)
    visited = set()
    for seed in range(len(strokes)):
        if seed in visited:
            continue
        visited.add(seed)
        stack = [seed]
        group = []
        while stack:
            i = stack.pop()
            group.append(i)
            for j in index.query(strokes[i], predicate="intersects"):
                j = int(j)
                if j not in visited:
                    stack.append(j)
                    visited.add(j)
        if len(group) < min_segments:
            continue
        copper = union_all([strokes[i] for i in group])
        ratio = sum(areas[i] for i in group) / copper.area
        if ratio >= min_ratio:
            point = copper.representative_point()
            yield {"segments": len(group), "ratio": round(ratio, 3), "area_mm2": round(copper.area, 3),
                   "at_mm": [round(point.x, 3), round(point.y, 3)]}


def main():
    import argparse
    import json
    import route_lint

    cli = argparse.ArgumentParser(description="按网和层检查由原生导线重复覆盖的铜面积（需 Shapely 2）。")
    cli.add_argument("board", help=".kicad_pcb、copper-pack.json 或 plan.json")
    cli.add_argument("--net", action="append", help="指定网络，可重复。默认检查推定的电源与地网。")
    cli.add_argument("--width-steps", action="store_true", help="同时定位普通电源导线两段拼接的变宽点，供源板渐变铜片检查")
    args = cli.parse_args()
    pack, _ = route_lint.load_any(args.board)
    nets = [route_lint.norm_net(n) for n in pack.get("nets", [])]
    requested = set(args.net or [])
    missing = requested - {n["name"] for n in nets}
    if missing:
        cli.error("输入文件缺少网络 " + ", ".join(sorted(missing)))
    try:
        from shapely import STRtree, union_all  # noqa: F401 (check optional dependency, including empty boards)
    except ImportError:
        cli.error("此面积检查需要 Shapely 2.x")
    checked, suspects, steps = [], [], []
    for net in nets:
        name = net["name"]
        cls = net.get("class") or route_lint.infer_class(name, net["pads"])[0]
        selected = name in requested if requested else cls in POWER_CLASSES
        if not selected:
            continue
        checked.append(name)
        by_layer = defaultdict(list)
        for seg in net["segs"]:
            by_layer[seg[0]].append(seg)
        if args.width_steps:
            steps.extend(dict(net=name, **s) for s in width_steps(net["segs"]))
        for layer, segs in by_layer.items():
            for suspect in overdraw_clusters(segs):
                suspects.append({"net": name, "layer": layer, **suspect})
    result = {"checked_nets": checked, "review_clusters": suspects}
    if args.width_steps:
        result["source_width_steps"] = steps
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(bool(suspects or steps))


if __name__ == "__main__":
    raise SystemExit(main())
