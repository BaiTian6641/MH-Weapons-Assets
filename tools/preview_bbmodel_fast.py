#!/usr/bin/env python3
"""Zero-Blender ultra-fast pure-Python (NumPy + Pillow) 1:1 Blockbench 5.0 (.bbmodel) previewer.

Renders crisp nearest-neighbor flat-shaded multi-angle stills, perspective player-eye views,
contact sheets, and locked-camera animation strips in ~1-3 seconds with ZERO Blender overhead.

Usage:
  python3 preview_bbmodel_fast.py <model.bbmodel> <out_dir> '<spec_json>'

Spec JSON example:
{
  "bg": [58, 65, 76],
  "shots": [
    {"clip": null, "t": 0.0, "view": "south", "file": "01_front.png", "res": [640, 640], "ortho": true},
    {"clip": null, "t": 0.0, "eye": [0, 26, 95], "target": [0, 22, 0], "fov": 52, "file": "02_player_eye.png", "res": [960, 540]}
  ],
  "contact_sheet": {
    "file": "contact_sheet.png",
    "cols": 3,
    "items": ["01_front.png", ...]
  },
  "strips": [
    {"clip": "unfold", "view": "iso_east", "file": "strip_unfold.png", "times": [0.0, 0.5, 1.0], "labels": ["0.0s", "0.5s", "1.0s"], "res": [380, 380]}
  ]
}
"""
import base64
import io
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


# Exact Blockbench 5.0 cube face corner indices (bit0=x, bit1=y, bit2=z)
# Order (0, 2, 3, 1) matches (TL, BL, BR, TR) with outward CCW winding.
FACES = {
    "east":  (7, 3, 5, 1),
    "west":  (2, 6, 0, 4),
    "up":    (2, 3, 6, 7),
    "down":  (4, 5, 0, 1),
    "south": (6, 7, 4, 5),
    "north": (3, 2, 1, 0),
}
QUAD_ORDER = (0, 2, 3, 1)

VIEW_DIRS = {
    "south":    np.array([0.0, 0.0, 1.0]),
    "north":    np.array([0.0, 0.0, -1.0]),
    "east":     np.array([1.0, 0.0, 0.0]),
    "west":     np.array([-1.0, 0.0, 0.0]),
    "top":      np.array([0.0, 1.0, 0.001]),
    "iso_east": np.array([0.92, 0.32, 0.78]),
    "iso_west": np.array([-0.92, 0.32, 0.78]),
    "iso_rear": np.array([0.85, 0.34, -0.82]),
    "bird_se":  np.array([0.75, 0.68, 0.75]),
    "bird_sw":  np.array([-0.75, 0.68, 0.75]),
}


def matrix_zyx(rx, ry, rz):
    a, b, c = math.radians(rx), math.radians(ry), math.radians(rz)
    cx, cy, cz = math.cos(a), math.cos(b), math.cos(c)
    sx, sy, sz = math.sin(a), math.sin(b), math.sin(c)
    Rz = np.array([[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]])
    Ry = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]])
    Rx = np.array([[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]])
    return Rz @ Ry @ Rx


def load_textures(bb, bb_path):
    textures = []
    res_w = int(bb.get("resolution", {}).get("width", 16))
    res_h = int(bb.get("resolution", {}).get("height", 16))
    for tex in bb.get("textures", []):
        src = tex.get("source", "")
        if src.startswith("data:image"):
            raw = base64.b64decode(src.split(",", 1)[1])
            im = Image.open(io.BytesIO(raw)).convert("RGBA")
        else:
            cand = bb_path.parent / tex.get("relative_path", tex.get("name", ""))
            if not cand.exists():
                cand = bb_path.parent / "Textures" / Path(tex.get("name", "")).name
            im = Image.open(cand).convert("RGBA")
        arr = np.asarray(im, dtype=np.uint8)
        w, h = im.size
        uv_w = float(tex.get("uv_width", res_w or w))
        uv_h = float(tex.get("uv_height", res_h or h))
        is_emissive = tex.get("render_mode") == "emissive" or "emissive" in tex.get("name", "").lower()
        frames = max(1, int(round(h / max(1.0, uv_h)))) if is_emissive else 1
        fps = float(tex.get("fps", 10)) if is_emissive else 0.0
        textures.append({
            "arr": arr,
            "w": w,
            "h": h,
            "uv_w": uv_w,
            "uv_h": uv_h,
            "emissive": is_emissive,
            "frames": frames,
            "fps": fps,
        })
    return textures


def eval_channel(kfs, t, default):
    if not kfs:
        return default
    if t <= kfs[0]["time"]:
        dp = kfs[0]["data_points"][0]
        return [float(dp["x"]), float(dp["y"]), float(dp["z"])]
    if t >= kfs[-1]["time"]:
        dp = kfs[-1]["data_points"][0]
        return [float(dp["x"]), float(dp["y"]), float(dp["z"])]
    for i in range(len(kfs) - 1):
        k0, k1 = kfs[i], kfs[i + 1]
        if k0["time"] <= t <= k1["time"]:
            dp0 = k0["data_points"][0]
            v0 = [float(dp0["x"]), float(dp0["y"]), float(dp0["z"])]
            if k0.get("interpolation") == "step" or k1["time"] == k0["time"]:
                return v0
            dp1 = k1["data_points"][0]
            v1 = [float(dp1["x"]), float(dp1["y"]), float(dp1["z"])]
            alpha = (t - k0["time"]) / (k1["time"] - k0["time"])
            return [v0[j] + (v1[j] - v0[j]) * alpha for j in range(3)]
    return default


class BBScene:
    def __init__(self, bb_path: Path):
        self.bb_path = bb_path
        self.bb = json.loads(bb_path.read_text(encoding="utf-8"))
        self.textures = load_textures(self.bb, bb_path)
        self.groups = {g["uuid"]: g for g in self.bb.get("groups", [])}
        self.elements = {e["uuid"]: e for e in self.bb.get("elements", []) if e.get("type", "cube") == "cube"}
        self.clips = {}
        for anim in self.bb.get("animations", []):
            tracks = {}
            for tr in anim.get("animators", {}).values():
                bname = tr.get("name")
                by_ch = {}
                for kf in tr.get("keyframes", []):
                    by_ch.setdefault(kf["channel"], []).append(kf)
                for ch in by_ch:
                    by_ch[ch].sort(key=lambda x: x["time"])
                tracks[bname] = by_ch
            self.clips[anim["name"]] = tracks

        # Precompute local corners & face specs for each cube
        self.cube_data = {}
        for uid, e in self.elements.items():
            f_min = np.array(e["from"], dtype=np.float64)
            f_max = np.array(e["to"], dtype=np.float64)
            pivot = np.array(e.get("origin", [0.0, 0.0, 0.0]), dtype=np.float64)
            R_c = matrix_zyx(*e.get("rotation", [0.0, 0.0, 0.0]))
            corners = np.zeros((8, 3), dtype=np.float64)
            for k in range(8):
                p = np.array([f_max[i] if (k & (1 << i)) else f_min[i] for i in range(3)], dtype=np.float64)
                corners[k] = pivot + R_c @ (p - pivot)
            face_list = []
            for side, c_idx in FACES.items():
                f = e.get("faces", {}).get(side)
                if not f:
                    continue
                tex_idx = f.get("texture", 0)
                if tex_idx is None:
                    continue
                tex_idx = int(tex_idx)
                if tex_idx < 0 or tex_idx >= len(self.textures):
                    continue
                u, v, a, b = [float(x) for x in f["uv"]]
                rect = [(u, v), (a, v), (u, b), (a, b)]
                rot_steps = (int(f.get("rotation", 0)) // 90) % 4
                for _ in range(rot_steps):
                    rect = [rect[i] for i in (2, 0, 3, 1)]
                quad_idx = [c_idx[i] for i in QUAD_ORDER]
                quad_uv = [rect[i] for i in QUAD_ORDER]
                face_list.append((quad_idx, quad_uv, tex_idx))
            self.cube_data[uid] = (corners, face_list)

    def collect_quads(self, clip_name=None, t=0.0):
        tracks = self.clips.get(clip_name, {}) if clip_name else {}
        quads = []  # (verts_4x3, uvs_4x2, tex_idx)
        all_pts = []

        def visit(nodes, R_parent, t_parent):
            for node in nodes:
                if isinstance(node, str):
                    if node not in self.cube_data:
                        continue
                    # Skip zero-scale ancestors
                    if np.linalg.norm(R_parent[:, 0]) < 1e-4 or np.linalg.norm(R_parent[:, 1]) < 1e-4 or np.linalg.norm(R_parent[:, 2]) < 1e-4:
                        continue
                    corners_local, face_list = self.cube_data[node]
                    corners_world = corners_local @ R_parent.T + t_parent
                    all_pts.append(corners_world)
                    for q_idx, q_uv, tex_idx in face_list:
                        quads.append((corners_world[q_idx], q_uv, tex_idx))
                elif isinstance(node, dict):
                    g = self.groups.get(node["uuid"])
                    if g is None:
                        visit(node.get("children", []), R_parent, t_parent)
                        continue
                    bname = g["name"]
                    pivot = np.array(g.get("origin", [0.0, 0.0, 0.0]), dtype=np.float64)
                    rest_rot = g.get("rotation", [0.0, 0.0, 0.0])
                    ch = tracks.get(bname, {})
                    pos = np.array(eval_channel(ch.get("position"), t, [0.0, 0.0, 0.0]), dtype=np.float64)
                    rot = eval_channel(ch.get("rotation"), t, [0.0, 0.0, 0.0])
                    scl = np.array(eval_channel(ch.get("scale"), t, [1.0, 1.0, 1.0]), dtype=np.float64)
                    R_loc = matrix_zyx(*rest_rot) @ matrix_zyx(*rot) @ np.diag(scl)
                    t_new = t_parent + R_parent @ (pivot + pos - R_loc @ pivot)
                    R_new = R_parent @ R_loc
                    visit(node.get("children", []), R_new, t_new)

        visit(self.bb.get("outliner", []), np.eye(3, dtype=np.float64), np.zeros(3, dtype=np.float64))
        pts = np.vstack(all_pts) if all_pts else np.zeros((1, 3), dtype=np.float64)
        return quads, pts


def build_camera_basis(cam_dir, world_up=None):
    d = cam_dir / max(1e-9, np.linalg.norm(cam_dir))
    up = np.array([0.0, 1.0, 0.0]) if world_up is None else np.array(world_up, dtype=np.float64)
    if abs(np.dot(d, up)) > 0.995:
        up = np.array([0.0, 0.0, -1.0])
    right = np.cross(up, d)
    right /= max(1e-9, np.linalg.norm(right))
    true_up = np.cross(d, right)
    true_up /= max(1e-9, np.linalg.norm(true_up))
    return right, true_up, d


def rasterize_scene(scene: BBScene, quads, pts, spec_shot, bg_rgb=(58, 65, 76), fixed_pts=None):
    res = spec_shot.get("res", [640, 640])
    if isinstance(res, int):
        W, H = res, res
    else:
        W, H = int(res[0]), int(res[1])
    t = float(spec_shot.get("t", 0.0))

    use_eye = "eye" in spec_shot and "target" in spec_shot
    if use_eye:
        eye = np.array(spec_shot["eye"], dtype=np.float64)
        target = np.array(spec_shot["target"], dtype=np.float64)
        cam_dir = eye - target
        right, true_up, d = build_camera_basis(cam_dir)
        ortho = bool(spec_shot.get("ortho", False))
        fov_deg = float(spec_shot.get("fov", 50.0))
        focal = (0.5 * H) / math.tan(math.radians(fov_deg * 0.5))
    else:
        view = spec_shot.get("view", "south")
        if isinstance(view, str):
            cam_dir = VIEW_DIRS[view]
        else:
            cam_dir = np.array(view, dtype=np.float64)
        right, true_up, d = build_camera_basis(cam_dir)
        ortho = bool(spec_shot.get("ortho", True))
        box_pts = fixed_pts if fixed_pts is not None else pts
        xs = box_pts @ right
        ys = box_pts @ true_up
        zs = box_pts @ d
        cx = 0.5 * (xs.min() + xs.max())
        cy = 0.5 * (ys.min() + ys.max())
        cz = 0.5 * (zs.min() + zs.max())
        center = right * cx + true_up * cy + d * cz
        margin = float(spec_shot.get("margin", 1.28))
        span_x = max(1e-3, (xs.max() - xs.min()) * margin)
        span_y = max(1e-3, (ys.max() - ys.min()) * margin)
        if ortho:
            scale_px = min(W / span_x, H / span_y)
            eye = center + d * (zs.max() - zs.min() + 100.0)
        else:
            fov_deg = float(spec_shot.get("fov", 42.0))
            focal = (0.5 * H) / math.tan(math.radians(fov_deg * 0.5))
            dist = max(span_y * 0.5 / math.tan(math.radians(fov_deg * 0.5)),
                       span_x * 0.5 * H / (W * math.tan(math.radians(fov_deg * 0.5))))
            eye = center + d * (dist + 0.5 * (zs.max() - zs.min()))

    # Studio 3-light directional rig (bright crisp neutral lighting for honest audit)
    L1 = np.array([0.55, 0.72, 0.42]); L1 /= np.linalg.norm(L1)
    L2 = np.array([-0.62, 0.40, 0.67]); L2 /= np.linalg.norm(L2)
    L3 = np.array([0.10, -0.35, -0.93]); L3 /= np.linalg.norm(L3)

    img = np.empty((H, W, 3), dtype=np.uint8)
    img[:, :] = bg_rgb
    zbuf = np.full((H, W), np.inf, dtype=np.float64)

    # Projection helper
    def project_points(P):
        rel = P - eye
        cx_v = rel @ right
        cy_v = rel @ true_up
        cz_v = -(rel @ d)  # positive depth in front of camera
        if ortho:
            sx = cx_v * scale_px + 0.5 * W
            sy = -cy_v * scale_px + 0.5 * H
            return sx, sy, cz_v, np.ones_like(cz_v)
        else:
            inv_z = 1.0 / np.maximum(cz_v, 1e-4)
            sx = cx_v * focal * inv_z + 0.5 * W
            sy = -cy_v * focal * inv_z + 0.5 * H
            return sx, sy, cz_v, inv_z

    # Precompute flipbook vertical row offsets per texture
    tex_frame_offset = []
    for tex in scene.textures:
        if tex["emissive"] and tex["frames"] > 1:
            f_idx = int(math.floor(t * tex["fps"])) % tex["frames"]
            tex_frame_offset.append(f_idx * int(round(tex["uv_h"])))
        else:
            tex_frame_offset.append(0)

    for verts, q_uv, tex_idx in quads:
        # Compute geometric normal
        e1 = verts[1] - verts[0]
        e2 = verts[2] - verts[0]
        n = np.cross(e1, e2)
        n_len = np.linalg.norm(n)
        if n_len < 1e-9:
            continue
        n /= n_len

        tex = scene.textures[tex_idx]
        # Backface cull for solid quads (allow double-sided for thin foliage/cutouts via normal flip)
        view_vec = (eye - verts.mean(axis=0)) if not ortho else d
        ndotv = float(np.dot(n, view_vec))
        # Check if texture has any transparent pixels (cutout leaf/banner => double sided)
        if ndotv < -1e-6:
            if not tex["emissive"] and int(tex["arr"][:, :, 3].min()) == 255:
                continue
            n = -n

        sx, sy, cz, inv_z = project_points(verts)
        if np.any(cz <= 0.1):
            continue

        # Flat directional Lambert + hemisphere fill (emissive faces render unlit bright!)
        if tex["emissive"]:
            shade = 1.12
        else:
            d1 = max(0.0, float(np.dot(n, L1)))
            d2 = max(0.0, float(np.dot(n, L2)))
            d3 = max(0.0, float(np.dot(n, L3)))
            hemi = 0.5 + 0.5 * float(n[1])
            shade = 0.34 + 0.16 * hemi + 0.44 * d1 + 0.24 * d2 + 0.12 * d3

        u_scale = tex["w"] / max(1e-6, tex["uv_w"])
        v_scale = (tex["h"] / max(1, tex["frames"])) / max(1e-6, tex["uv_h"])
        v_off = tex_frame_offset[tex_idx]
        arr = tex["arr"]
        tw, th = tex["w"], tex["h"]
        is_emissive = tex["emissive"]

        # Split quad into 2 triangles: (0, 1, 2) and (0, 2, 3)
        for i0, i1, i2 in ((0, 1, 2), (0, 2, 3)):
            x0, y0, z0, w0 = sx[i0], sy[i0], cz[i0], inv_z[i0]
            x1, y1, z1, w1 = sx[i1], sy[i1], cz[i1], inv_z[i1]
            x2, y2, z2, w2 = sx[i2], sy[i2], cz[i2], inv_z[i2]

            area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
            if abs(area) < 1e-4:
                continue

            min_x = max(0, int(math.floor(min(x0, x1, x2))))
            max_x = min(W - 1, int(math.ceil(max(x0, x1, x2))))
            min_y = max(0, int(math.floor(min(y0, y1, y2))))
            max_y = min(H - 1, int(math.ceil(max(y0, y1, y2))))
            if min_x > max_x or min_y > max_y:
                continue

            xs_g = np.arange(min_x, max_x + 1, dtype=np.float64) + 0.5
            ys_g = np.arange(min_y, max_y + 1, dtype=np.float64) + 0.5
            px, py = np.meshgrid(xs_g, ys_g)

            inv_area = 1.0 / area
            b0 = ((x1 - px) * (y2 - py) - (y1 - py) * (x2 - px)) * inv_area
            b1 = ((x2 - px) * (y0 - py) - (y2 - py) * (x0 - px)) * inv_area
            b2 = 1.0 - b0 - b1
            mask = (b0 >= -1e-4) & (b1 >= -1e-4) & (b2 >= -1e-4)
            if not np.any(mask):
                continue

            b0m, b1m, b2m = b0[mask], b1[mask], b2[mask]
            if ortho:
                zm = b0m * z0 + b1m * z1 + b2m * z2
                u_m = b0m * q_uv[i0][0] + b1m * q_uv[i1][0] + b2m * q_uv[i2][0]
                v_m = b0m * q_uv[i0][1] + b1m * q_uv[i1][1] + b2m * q_uv[i2][1]
            else:
                wm = b0m * w0 + b1m * w1 + b2m * w2
                zm = 1.0 / np.maximum(wm, 1e-8)
                u_m = (b0m * q_uv[i0][0] * w0 + b1m * q_uv[i1][0] * w1 + b2m * q_uv[i2][0] * w2) * zm
                v_m = (b0m * q_uv[i0][1] * w0 + b1m * q_uv[i1][1] * w1 + b2m * q_uv[i2][1] * w2) * zm

            sub_z = zbuf[min_y:max_y + 1, min_x:max_x + 1]
            depth_ok = zm < sub_z[mask]
            if not np.any(depth_ok):
                continue

            # Nearest-neighbor texel lookup (clamp inside frame strip cell!)
            u_lo = min(q_uv[i0][0], q_uv[i1][0], q_uv[i2][0]) * u_scale
            u_hi = max(q_uv[i0][0], q_uv[i1][0], q_uv[i2][0]) * u_scale
            v_lo = min(q_uv[i0][1], q_uv[i1][1], q_uv[i2][1]) * v_scale
            v_hi = max(q_uv[i0][1], q_uv[i1][1], q_uv[i2][1]) * v_scale

            iu = np.floor(np.clip(u_m * u_scale, u_lo, max(u_lo, u_hi - 1e-4))).astype(np.int32)
            iv = np.floor(np.clip(v_m * v_scale, v_lo, max(v_lo, v_hi - 1e-4))).astype(np.int32) + v_off
            iu = np.clip(iu, 0, tw - 1)
            iv = np.clip(iv, 0, th - 1)

            rgba = arr[iv, iu]
            if is_emissive:
                # Ignore Blockbench alpha=32 fullbright convention (sample RGB only!)
                pass_mask = depth_ok
            else:
                pass_mask = depth_ok & (rgba[:, 3] >= 128)
            if not np.any(pass_mask):
                continue

            # Write surviving pixels
            ys_idx, xs_idx = np.nonzero(mask)
            ys_w = min_y + ys_idx[pass_mask]
            xs_w = min_x + xs_idx[pass_mask]
            zbuf[ys_w, xs_w] = zm[pass_mask]
            rgb_lit = np.clip(rgba[pass_mask, :3].astype(np.float64) * shade, 0, 255).astype(np.uint8)
            img[ys_w, xs_w] = rgb_lit

    return Image.fromarray(img)


def main():
    if len(sys.argv) < 4:
        print("Usage: preview_bbmodel_fast.py <model.bbmodel> <out_dir> '<spec_json>'", file=sys.stderr)
        sys.exit(2)
    bb_path = Path(sys.argv[1])
    out_dir = Path(sys.argv[2])
    spec = json.loads(sys.argv[3])
    out_dir.mkdir(parents=True, exist_ok=True)
    bg = tuple(spec.get("bg", [58, 65, 76]))

    scene = BBScene(bb_path)
    pose_cache = {}

    def get_pose(clip_name, t):
        key = (clip_name, round(float(t), 6))
        if key not in pose_cache:
            pose_cache[key] = scene.collect_quads(clip_name, float(t))
        return pose_cache[key]

    for shot in spec.get("shots", []):
        quads, pts = get_pose(shot.get("clip"), shot.get("t", 0.0))
        im = rasterize_scene(scene, quads, pts, shot, bg_rgb=bg)
        out_path = out_dir / shot["file"]
        im.save(out_path)
        print("SAVED", out_path)

    cs = spec.get("contact_sheet")
    if cs:
        items = [Image.open(out_dir / f) for f in cs["items"]]
        cols = int(cs.get("cols", 3))
        rows = math.ceil(len(items) / cols)
        w, h = items[0].size
        bar = 28
        sheet = Image.new("RGB", (w * cols, (h + bar) * rows), (38, 43, 52))
        draw = ImageDraw.Draw(sheet)
        labels = cs.get("labels", [Path(f).stem for f in cs["items"]])
        for idx, (im, label) in enumerate(zip(items, labels)):
            r, c = divmod(idx, cols)
            sheet.paste(im, (c * w, r * (h + bar) + bar))
            draw.text((c * w + 10, r * (h + bar) + 7), label, fill=(235, 242, 250))
        cs_out = out_dir / cs["file"]
        sheet.save(cs_out)
        print("SAVED", cs_out)

    for strip in spec.get("strips", []):
        clip = strip["clip"]
        times = strip["times"]
        all_pts = []
        for t in times:
            _, pts = get_pose(clip, t)
            all_pts.append(pts)
        fixed_pts = np.vstack(all_pts)
        frames = []
        for t in times:
            quads, pts = get_pose(clip, t)
            frames.append(rasterize_scene(scene, quads, pts, {**strip, "t": t}, bg_rgb=bg, fixed_pts=fixed_pts))
        w, h = frames[0].size
        bar = 28
        out_im = Image.new("RGB", (w * len(frames), h + bar), (38, 43, 52))
        draw = ImageDraw.Draw(out_im)
        labels = strip.get("labels", [f"{t:.2f}s" for t in times])
        for i, (im, lbl) in enumerate(zip(frames, labels)):
            out_im.paste(im, (i * w, bar))
            draw.text((i * w + 10, 7), lbl, fill=(235, 242, 250))
        s_out = out_dir / strip["file"]
        out_im.save(s_out)
        print("SAVED", s_out)

    print("FAST_PREVIEW_OK", len(scene.elements), "cubes")


if __name__ == "__main__":
    main()
