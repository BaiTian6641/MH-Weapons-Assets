#!/usr/bin/env python3
"""Read-only comparison for baked Blockbench Free scenes and a Y-yaw placement CSV."""
import argparse
import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path


def close(a, b):
    # The scene stores coordinates and angles rounded to four decimal places.
    return len(a) == len(b) and all(abs(x - y) <= 0.0003 for x, y in zip(a, b))


def rotate(v, angles):
    """Apply the local X, Y and Z rotations in order, using degrees."""
    result = list(v)
    for degrees, (i, j) in zip(angles, [(1, 2), (2, 0), (0, 1)]):
        r = math.radians(degrees)
        s, c = math.sin(r), math.cos(r)
        x, y = result[i], result[j]
        result[i], result[j] = x * c - y * s, x * s + y * c
    return result


def read(path):
    model = json.loads(path.read_text(encoding="utf-8"))
    if model["meta"]["model_format"] != "free":
        raise ValueError(f"{path} 只支持 Free 格式")
    if any(any(g.get("rotation", [])) for g in model["groups"]):
        raise ValueError(f"{path} 检测到组旋转，需先处理父级变换")
    if any(e.get("type", "cube") != "cube" for e in model["elements"]):
        raise ValueError(f"{path} 只支持方块及平面方块")
    return model


def compare(source, copy, pos, yaw, scale):
    def point(p):
        return [a + scale * b for a, b in zip(pos, rotate(p, yaw))]

    if source["name"] != copy["name"]:
        yield "名称或顺序"
    if source["faces"] != copy["faces"]:
        yield "面或 UV"
    if not close(point(source["origin"]), copy["origin"]):
        yield "枢轴"
    def center(e):
        return [(a + b) / 2 for a, b in zip(e["from"], e["to"])]
    def sizes(e):
        return [b - a for a, b in zip(e["from"], e["to"])]
    if not close(point(center(source)), center(copy)):
        yield "中心"
    if not close([v * scale for v in sizes(source)], sizes(copy)):
        yield "尺寸"
    for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        expected = rotate(rotate(axis, source.get("rotation", [0]*3)), yaw)
        if not close(expected, rotate(axis, copy.get("rotation", [0]*3))):
            yield "旋转"
            break


def check(root, csv_path, scene_name):
    if not scene_name:
        files = list(root.glob("*.bbmodel"))
        if len(files) != 1:
            raise ValueError("目录应有一个总模型，或用 --scene 指定文件名")
        path = files[0]
    else:
        path = root / scene_name
    scene = read(path)
    groups = {g["uuid"]: g for g in scene["groups"]}
    elements = {e["uuid"]: e for e in scene["elements"]}
    if len(elements) != len(scene["elements"]) or len(groups) != len(scene["groups"]):
        raise ValueError("总模型有重复 UUID")
    def leaves(group):
        for item in group["children"]:
            if isinstance(item, str):
                yield elements[item]
            else:
                yield from leaves(item)

    placements = {}
    for region in scene["outliner"]:
        for group in region["children"]:
            entry = groups[group["uuid"]]
            key = (groups[region["uuid"]]["name"], entry["name"])
            if key in placements:
                raise ValueError(f"组名不唯一 {key}")
            placements[key] = entry["origin"], list(leaves(group))
    ids = [e["uuid"] for _, parts in placements.values() for e in parts]
    if Counter(ids) != Counter(elements.keys()):
        raise ValueError("总模型组树存在遗漏或重复引用")
    sources, issues = {}, 0
    with csv_path.open(encoding="utf-8-sig", newline="") as fp:
        for row in csv.DictReader(fp):
            key = row["district"], row["group"]
            pivot, parts = placements.pop(key)
            name = row["asset"]
            if name not in sources:
                d = read(root / "Assets" / name)
                sources[name] = d["elements"]
            source = sources[name]
            pos = [float(row[k + "_bb"]) for k in "xyz"]
            yaw = [0.0, float(row["yaw_deg"]), 0.0]
            scale = float(row["scale"])
            if not 0 < scale or not all(map(math.isfinite, [*pos, *yaw, scale])):
                raise ValueError(f"{key} 变换参数无效")
            if not close(pivot, pos) or len(source) != len(parts) or len(parts) != int(row["elements"]):
                raise ValueError(f"{key} 组枢轴或元素数与记录不符")
            # This exporter keeps each asset's element order within its placement.
            for ref, actual in zip(source, parts):
                flags = list(compare(ref, actual, pos, yaw, scale))
                if flags:
                    issues += 1
                    if issues <= 20:
                        print(*key, actual['name'], actual['uuid'], '、'.join(flags))
    if placements or not ids:
        raise ValueError("摆放表未覆盖全部组，或总场景为空")
    print(f"{len(sources)} 件素材，{len(scene['outliner'])} 个分区，{len(ids)} 个元素，{issues} 个元素有差异")
    return int(issues > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="含总模型和 Assets 子目录的目录")
    parser.add_argument("csv", type=Path, help="与该场景配套的 placements.csv")
    parser.add_argument("--scene", help="相对于根目录的总模型文件名")
    args = parser.parse_args()
    try:
        sys.exit(check(args.root, args.csv, args.scene))
    except (OSError, KeyError, IndexError, ValueError, TypeError, csv.Error) as exc:
        print(f"无法按当前摆放表复查 — {exc}", file=sys.stderr)
        sys.exit(2)
