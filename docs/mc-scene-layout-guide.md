# MC 模块化场景布置与组装规范（Scene Layout & Staging）

本规范结合 Tass《白柳之庭》《四重龙灯战场》实战验证的模块化布景经验与 MC Dungeons / Cobblemon 关卡设计标准，指导代理从零搭出**既好看、又能走进漫游、又可拆可拼**的纯方块 MC 场景。

---

## 1. MC 场景尺度与人体工学硬标准（必须全部达标）

| 维度 | 基准值（BB 单位） | MC 方块换算 | 设计含义 |
| --- | ---: | ---: | --- |
| 标准方块网格 | `16 BB` | `1.0 block` | 墙厚、地砖、柱距、台阶均对齐 `16 BB`（或 `8 BB` 半砖） |
| 玩家（Steve）身高 | `32 BB` | `2.0 blocks` | 场景内一切台面、武器架、门框都以此为标尺 |
| **玩家眼高（第一人称相机）** | **`26 BB`** | `1.625 blocks` | 必拍第一人称透视机位！检查抬头视线与地平构图 |
| 工作台 / 铁砧 / 栅栏高 | `14–16 BB` | `~1.0 block` | 符合 MC 交互直觉，绝不做得像巨人家具 |
| 门洞 / 拱门 / 廊架净空 | `>= 40–56 BB` | `2.5–3.5 blocks` | 走近不压抑，仰望能看见顶部横梁与天光开孔 |
| 主行走通道净宽 | `>= 36–48 BB` | `2.25–3.0 blocks` | 留出从入口走到主焦点的清晰连续通行路线 |
| 重型怪猎武器展示架高 | `56–64 BB` | `3.5–4.0 blocks` | 能舒展托举 `48 BB`（`3.0 m`）全长怪猎大剑/斩斧 |

---

## 2. 构图三层次与「光口优先」原则

1. **先定视线与空间框**：用深色矮墙/石柱/木廊围出清晰边界，避免四周空荡无锚点；同时在顶棚或前庭上方留出**明确的采光开孔/天空留白**，让主焦点（锻炉炉火、武器神龛、挂灯）在暗色背景衬托下瞬间脱颖而出。
2. **前 / 中 / 后三层层次**：
   - **前景框架（Foreground）**：入口石阶、左右矮石柱与低垂挂灯，把视线自然引向中央；
   - **中景主焦点（Midground Hero）**：主锻炉+铁砧区、中央怪猎重武器展示台，拥有最精致的像素细节与暖橙/苍蓝自发光点缀；
   - **后景收束（Background）**：带檐口与烟囱的石木半围合工坊背墙、储物木架/木桶/水淬槽，稳住构图不显杂乱。
3. **地面节奏与微地形**：
   - 地面用 `16×16 BB` 石砖/苔石砖/木板拼接，留出 `1–2 BB` 台阶高差与铺路石路径（不要整片铺成单调一块纯色大平板，也不要到处乱摆挡脚碎石！）。

---

## 3. 单件独立建模 → 旋转矩阵烘焙组装 → `check_placements.py` 零差核验

这是本仓库经过 20,000+ 方块大场景验证的黄金工程规范：

### 3.1 目录结构
```text
<SceneDir>/
├── Assets/                     # 每种可复用摆件独立 .bbmodel（原点在脚底中心 0,0,0）
│   ├── stone_tile.bbmodel
│   ├── forge_hearth.bbmodel
│   ├── weapon_rack.bbmodel
│   └── ...
├── Textures/                   # 共享像素图集（16 px/block 或 32 px/block）+ 发光序列帧
├── Guide/
│   └── placements.csv          # 精确摆放清单（district,group,asset,x_bb,y_bb,z_bb,yaw_deg,scale,elements）
├── Source/
│   ├── build_scene.py          # 唯一确定性脚本：同时生成 Assets/*.bbmodel + 总场景 + placements.csv
│   └── scene_stats.json
└── <SceneName>.bbmodel         # 烘焙组装好的总场景（兼容 check_placements.py 与预览器）
```

### 3.2 `placements.csv` 精确格式与烘焙规则（与 `check_placements.py` 100% 兼容）
- CSV 表头固定为：
  `district,group,asset,x_bb,y_bb,z_bb,yaw_deg,scale,elements`
- **总场景 `outliner` 必须为两层分区树**：
  - 第一层：`district` 分区组（如 `ground`, `architecture`, `hero_smithy`, `props_lighting`），`rotation: [0,0,0]`
  - 第二层：`group` 实例组（如 `forge_main`, `rack_west`, `lantern_01`），`origin: [x_bb, y_bb, z_bb]`，`rotation: [0,0,0]`，子节点为该摆件按原顺序复制并烘焙好世界变换的 `cube`！
- **单件向总场景烘焙旋转的唯一正确公式**（绝不能直接 `rot_y += yaw_deg`！）：
```python
def bake_cube(src_cube, pos, yaw_deg, scale, new_uuid):
    """把单件 cube 按 (pos, yaw_deg, scale) 准确烘焙进总场景（通过 check_placements.py 零差校验）。"""
    R_yaw = matrix_zyx(0.0, yaw_deg, 0.0)
    R_src = matrix_zyx(*src_cube.get("rotation", [0.0, 0.0, 0.0]))
    R_world = R_yaw @ R_src
    # 旋转后枢轴与中心
    p_orig = np.array(pos, float) + scale * (R_yaw @ np.array(src_cube["origin"], float))
    c_src = 0.5 * (np.array(src_cube["from"], float) + np.array(src_cube["to"], float))
    s_src = (np.array(src_cube["to"], float) - np.array(src_cube["from"], float)) * scale
    c_world = np.array(pos, float) + scale * (R_yaw @ c_src)
    # 注意：保持 local rotation 的正确绕 origin 变换，单件 cube 的 origin 建议等于 center！
    out = dict(src_cube)
    out["uuid"] = new_uuid
    out["origin"] = [round(v, 4) for v in p_orig.tolist()]
    out["from"] = [round(v, 4) for v in (c_world - 0.5 * s_src).tolist()]
    out["to"] = [round(v, 4) for v in (c_world + 0.5 * s_src).tolist()]
    out["rotation"] = decompose_zyx(R_world)
    return out
```
- **强制验证命令**（必须退出码 `0` 且 `0 个元素有差异`）：
```bash
python3 docs/skills/mc-scene-art/scripts/check_placements.py <SceneDir> <SceneDir>/Guide/placements.csv --scene <SceneName>.bbmodel
```
- **附加动态生命力**：可以在总场景保留 1 条轻量的循环动画（如炉火火星起伏、挂灯微摆），或在独立动态组里驱动 8 帧 10fps 炉火/灯芯自发光序列帧！
