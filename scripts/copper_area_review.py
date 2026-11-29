"""Review final copper polygons, plated contacts and pin anchors (Shapely 2; dimensions in mm)."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path

from shapely import STRtree, union_all
from shapely.geometry import Point, shape
from shapely.ops import nearest_points


def polygons(geometry):
    if geometry.is_empty:
        return []
    if geometry.geom_type == "Polygon":
        return [geometry]
    if geometry.geom_type in {"GeometryCollection", "MultiPolygon"}:
        return [p for part in geometry.geoms for p in polygons(part)]
    return []


def at(point):
    return [round(point.x, 6), round(point.y, 6)]


def positive(value, name):
    if not isinstance(value, (float, int)) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be positive and finite")
    return value


def audit(board):
    rules = board["rules"]
    floor = positive(rules["fab_min_gap_mm"], "fab_min_gap_mm")
    target = positive(rules["power_gap_mm"], "power_gap_mm")
    ground_gap = positive(rules.get("power_ground_gap_mm", target), "power_ground_gap_mm")
    ground_nets = set(rules.get("ground_nets", []))
    if ground_gap < target or (ground_gap > target and not ground_nets):
        raise ValueError("A separate ground gap needs ground nets and must be at least the power gap")
    widths = rules["power_neck_mm"]
    if not widths or any(not name for name in widths) or target < floor:
        raise ValueError("Specify the power nets and a power gap at least as large as the fabrication floor")
    for name, width in widths.items():
        positive(width, name)
    if not board["layers"] or not board["terminals"]:
        raise ValueError("All copper layers and terminal anchors are required")

    copper, layers, trees, offsets = [], [], {}, {}
    for layer, geometries in board["layers"].items():
        shapes = [shape(geom) for geom in geometries]
        if any(g.geom_type not in {"MultiPolygon", "Polygon"} or g.is_empty or not g.is_valid for g in shapes):
            raise ValueError(f"{layer}: invalid copper polygon")
        pieces = polygons(union_all(shapes))
        offsets[layer] = len(copper)
        copper.extend(pieces)
        layers.extend([layer] * len(pieces))
        trees[layer] = STRtree(pieces)

    parents = list(range(len(copper)))
    findings = []
    contacts_by_piece = defaultdict(list)

    def root(i):
        while i != parents[i]:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    def locate(contact, owner):
        layer = contact["layer"]
        point = Point(contact["at_mm"])
        # Sample strictly inside metal. A point on a drill/clearance boundary is ambiguous.
        matches = trees[layer].query(point, predicate="within")
        if len(matches) != 1:
            findings.append(dict(rule="unresolved-contact", ref=owner, layer=layer, at_mm=at(point)))
            return None
        i = offsets[layer] + int(matches[0])
        contacts_by_piece[i].append((owner, point))
        return i

    for barrel in board["plated_links"]:
        contacts = barrel["contacts"]
        if len({c["layer"] for c in contacts}) < 2:
            raise ValueError(f"{barrel['ref']}: plated link needs wet lands on at least two layers")
        ids = [locate(c, barrel["ref"]) for c in contacts]
        if None not in ids:
            for i in ids[1:]:
                parents[root(i)] = root(ids[0])

    owners = defaultdict(set)
    samples = defaultdict(list)
    for term in board["terminals"]:
        if not term["net"]:
            raise ValueError("Terminal net is required")
        i = locate(term, term["ref"])
        if i is not None:
            owners[root(i)].add(term["net"])
            samples[root(i)].append(term["ref"])

    clusters = defaultdict(list)
    for i in range(len(copper)):
        clusters[root(i)].append(i)
    names = [set() for _ in copper]
    by_net = defaultdict(list)
    for cluster, members in clusters.items():
        nets = owners[cluster]
        for i in members:
            names[i] = nets
        witness = max(members, key=lambda i: copper[i].area)
        where = dict(layer=layers[witness], at_mm=at(copper[witness].representative_point()))
        if not nets:
            findings.append(dict(rule="floating-copper", **where, layer_pieces=len(members),
                                 area_mm2=sum(copper[i].area for i in members)))
        elif len(nets) > 1:
            findings.append(dict(rule="short", nets=sorted(nets), terminals=samples[cluster], **where))
        else:
            by_net[next(iter(nets))].append(samples[cluster])
    for name, groups in by_net.items():
        if len(groups) > 1:
            findings.append(dict(rule="open", net=name, terminal_groups=groups))
    for missing in sorted(set(widths) - set(by_net)):
        findings.append(dict(rule="unresolved-power-net", net=missing))

    # Report separate sub-target pockets, so a pad exception cannot hide a remote gap.
    for i, geom in enumerate(copper):
        layer = layers[i]
        for other in trees[layer].query(geom, predicate="dwithin", distance=ground_gap):
            j = offsets[layer] + int(other)
            if i >= j or (names[i] == names[j] and len(names[i]) == 1):
                continue
            limit = target if (names[i] | names[j]).intersection(widths) else floor
            if ((names[i].intersection(widths) and names[j].intersection(ground_nets))
                or (names[j].intersection(widths) and names[i].intersection(ground_nets))):
                limit = ground_gap
            if geom.distance(copper[j]) >= limit - 1e-9:
                continue
            pockets = polygons(geom.intersection(copper[j].buffer(limit, quad_segs=24)))
            # Near a tangent the polygonal buffer can miss an exact sub-target gap.
            for pocket in pockets or [geom]:
                p, q = nearest_points(pocket, copper[j])
                gap = p.distance(q)
                if gap < limit - 1e-9:
                    findings.append(dict(rule="fab-gap" if gap < floor - 1e-9 else "power-gap",
                                         nets=[sorted(names[i]), sorted(names[j])], layer=layer,
                                         gap_mm=round(gap, 6), target_mm=limit, ends_mm=[at(p), at(q)]))

    for i, geom in enumerate(copper):
        for net in sorted(names[i].intersection(widths)):
            width = widths[net]
            radius = width / 2
            cores = polygons(geom.buffer(-radius))
            if len(cores) > 1:
                findings.append(dict(rule="power-neck-review", net=net, layer=layers[i], width_mm=width,
                                     separated_core_points_mm=[at(p.representative_point()) for p in cores]))
            if not cores:
                findings.append(dict(rule="narrow-piece-review", net=net, layer=layers[i], width_mm=width,
                                     at_mm=at(geom.representative_point())))
                continue
            # Opening removes narrow branches. Ignore round-off at square or bevelled corners.
            restored = union_all(cores).buffer(radius)
            tips = polygons(geom.difference(restored.buffer(width)))
            if not tips:
                continue
            # Attach each deep tip to its full thin branch. A second entry can
            # be a current path through a narrow channel between wider lobes.
            margin = width * .04
            branches = polygons(geom.difference(restored.buffer(margin)))
            tree = STRtree(branches)
            collar = restored.buffer(1.6 * margin)
            for tip in tips:
                branch = max((branches[int(j)] for j in tree.query(tip, predicate="intersects")),
                             key=lambda poly: poly.intersection(tip).area)
                entries = [p for p in polygons(branch.intersection(collar)) if p.area > margin**2 * .01]
                served = sorted({ref for ref, sample in contacts_by_piece[i] if branch.covers(sample)})
                findings.append(dict(rule="narrow-extension-review", net=net, layer=layers[i],
                                     width_mm=width, at_mm=at(tip.representative_point()),
                                     branch_contacts=served, entry_count=len(entries),
                                     single_ended_without_contact=len(entries) == 1 and not served))
    return {"layer_components": len(copper), "connected_components": len(clusters), "findings": findings}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("manifest", type=Path)
    args = cli.parse_args()
    try:
        result = audit(json.loads(args.manifest.read_text(encoding="utf-8-sig")))
    except (ValueError, KeyError, TypeError) as err:
        cli.error(str(err))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(bool(result["findings"]))


if __name__ == "__main__":
    raise SystemExit(main())
