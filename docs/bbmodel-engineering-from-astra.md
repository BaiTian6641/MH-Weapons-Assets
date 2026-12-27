# Blockbench 5.0 Free 工程编程手册（提炼自 GPT-6.3-Astra 5 把武器实战）

本手册把 01–05 武器实战验证通过的全部 Blockbench 5.0 `free` 格式底层数学、UV 手性、图集打包、序列帧、OBB 碰撞与动画验证提炼为可直接复用的精准代码范式。

---

## 1. 坐标系、旋转矩阵与方块定义

- **单位**：`16 BB units = 1.0 m = 1 Minecraft block`（Steve 身高 `32 BB`）。
- **朝向**：`+Y` 上，`+Z` 正面（South），`-Z` 背面（North），`+X` 右（East），`-X` 左（West）。
- **Blockbench 5.0 欧拉旋转顺序为 `ZYX`**（即先绕局部 X，再绕 Y，再绕 Z：`R = Rz @ Ry @ Rx`）。
  - 实测旋转符号：**绕 `+X` 负转（`-angle`）会把 `+Z` 转向 `+Y`**。
  - **严格禁止直接相加欧拉角做二次旋转！** 场景中斜件绕竖轴摆放必须先做矩阵乘法 `R_total = Ry(yaw) @ R_local` 再分解回 `ZYX` 欧拉角！

```python
import math, numpy as np

def matrix_zyx(rx, ry, rz):
    a, b, c = np.radians([rx, ry, rz])
    cx, cy, cz = np.cos([a, b, c])
    sx, sy, sz = np.sin([a, b, c])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    return Rz @ Ry @ Rx

def decompose_zyx(R):
    """把 3x3 旋转矩阵准确分解为 Blockbench ZYX 欧拉角 [rx, ry, rz]（度）。"""
    sy = max(-1.0, min(1.0, -float(R[2, 0])))
    ry = math.asin(sy)
    if abs(math.cos(ry)) > 1e-6:
        rx = math.atan2(float(R[2, 1]), float(R[2, 2]))
        rz = math.atan2(float(R[1, 0]), float(R[0, 0]))
    else:
        rx = math.atan2(-float(R[1, 2]), float(R[1, 1]))
        rz = 0.0
    return [round(math.degrees(rx), 4), round(math.degrees(ry), 4), round(math.degrees(rz), 4)]
```

### 最小方块与骨骼构建器
- **每个 `cube` 必须 `type: "cube"`, `box_uv: False`, `autouv: 0`**，且 `origin` 设为方块几何中心 `(from + to) / 2`（简化几何推理与碰撞核验）。
- **每个 `group`（骨骼）在静态 Rest Pose 保持 `rotation: [0, 0, 0]`**，枢轴 `origin` 精确落在机械铰链/旋转中心。
- **确定性 UUID**：统一用 `str(uuid.uuid5(uuid.NAMESPACE_URL, f"prefix/{name}"))`，保证重复运行逐字节一致！

---

## 2. 像素密度、UV 正手性（`det > 0`）与零棋盘打包

### 2.1 防 Python 银行家舍入归零
绝对不要用 `round(s * 2)`！`round(0.25 * 2) == 0` 会让薄片 UV 塌陷为 0 像素。
统一使用：
```python
def px_size(bb_len, ppu=2):
    return max(1, math.floor(bb_len * ppu + 0.5))
```
- 武器 / 近景英雄道具：`ppu = 2`（`32 px / MC block`）
- 大型场景建筑墙面/地面：`ppu = 1`（`16 px / MC block`，最还原 MC 原版尺度感；小型桌椅/灯具/武器架可用 `ppu = 2`）

### 2.2 全 6 面标准正手性映射（确保文字、纹路、不对称细节零镜像）
当贴图区域放在 `[u, v, u + w, v + h]`（`u < u + w`, `v < v + h`, `rotation = 0`）时，Blockbench 5.0 六个面的 `(width_axis, height_axis)` 严格对应：
| 面名 | 朝向 | UV 宽 `w`（对应局部轴） | UV 高 `h`（对应局部轴） | 校验要点 |
| --- | --- | --- | --- | --- |
| `south` | `+Z` | `dx`（左 `-X` → 右 `+X`） | `dy`（顶 `+Y` → 底 `-Y`） | 正面文字/徽章直接正绘 |
| `north` | `-Z` | `dx`（左 `+X` → 右 `-X`） | `dy`（顶 `+Y` → 底 `-Y`） | 背面从 `-Z` 正看 |
| `east` | `+X` | `dz`（左 `+Z` → 右 `-Z`） | `dy`（顶 `+Y` → 底 `-Y`） | 严禁给 `east` 翻转 `v` 或乱加 `rotation=90`！ |
| `west` | `-X` | `dz`（左 `-Z` → 右 `+Z`） | `dy`（顶 `+Y` → 底 `-Y`） | 侧面大块纹路保持正手性 |
| `up` | `+Y` | `dx`（左 `-X` → 右 `+X`） | `dz`（顶 `-Z` → 底 `+Z`） | 俯视正向 |
| `down` | `-Y` | `dx`（左 `-X` → 右 `+X`） | `dz`（顶 `+Z` → 底 `-Z`） | 仰视正向 |

只要始终写入 `uv = [u, v, u + w, v + h]`（`w > 0, h > 0`，不写负步长翻转），全部 6 面的 UV 行列式严格 **`det > 0`**！

### 2.3 天际线图集打包与安全边（Gutter）
- 每个图块外扩 `pad = 1` 或 `2` 像素（用 `np.pad(tile, ((pad,pad),(pad,pad),(0,0)), mode="edge")` 复制边缘色），防止双线性/mipmap 渗色。
- 图集建议 `256×256`（大场景可 `512×512`），所有面 UV 严格 `0` 重叠。
- **反 1px 棋盘格断言**：用下面 4 行 NumPy 检测杜绝任何 `2×2` 交替色棋盘碎点：
```python
def has_checkerboard(img_rgba):
    # 检测任意 2x2 邻域是否存在 (a == d) & (b == c) & (a != b) 的高频棋盘格
    rgb = img_rgba[:, :, :3].astype(np.int32)
    a, b, c, d = rgb[:-1, :-1], rgb[:-1, 1:], rgb[1:, :-1], rgb[1:, 1:]
    same_ad = np.all(a == d, axis=2)
    same_bc = np.all(b == c, axis=2)
    diff_ab = np.any(np.abs(a - b) > 12, axis=2)
    # 局部孤立的 2x2 跳变若在 4x4 窗口内连片出现即为棋盘噪点
    hit = same_ad & same_bc & diff_ab
    return int(np.sum(hit))
```

---

## 3. 自发光纵向 8 帧序列帧规范（Flipbook）

- **主条 `32×256`**（8 帧 × `32×32`）；若有超长发光槽/刃脉可再配 **伴生条 `64×512`**（8 帧 × `64×64`），同步驱动防止像素拉糊。
- **Blockbench 贴图 JSON 必填字段**：
```python
tex = {
    "name": "weapon_emissive_strip.png",
    "uuid": uid("emissive_strip"),
    "id": "1",
    "internal": True,
    "path": "",
    "width": 32,
    "height": 256,      # 8 frames stacked vertically
    "uv_width": 32,     # single frame width!
    "uv_height": 32,    # single frame height!
    "visible": True,
    "render_mode": "emissive",
    "fps": 10,
    "frame_time": 2,
    "frame_order_type": "loop",
    "file_format": "png",
    "source": "data:image/png;base64," + base64.b64encode(png_bytes).decode(),
}
```
- **透明通道约定**：Blockbench 中全亮自发光可用 `alpha = 32`；同时另存一份 `*_emissive_rgb_qa.png`（100% 不透明）用于肉眼检查色阶单调性。
- **色温单调铁律**：沿能量传播/脉动方向从高温核心→中段→低温边缘单调过渡，严禁正弦波叠加造成冷暖反复斑马纹。

---

## 4. 15 轴 OBB/SAT 零穿模、连通性与动画校验

直接嵌入生成器尾部 `verify()`，失败就 `assert` 暴露（绝不静默跳过！）：

```python
def sat_gap(center, edges, idx_a, idx_b):
    """计算批量 OBB 对在 15 条分离轴上的有符号最大间隙（<0 表示实叠，>=0 表示分离）。"""
    a, b = edges[idx_a], edges[idx_b]
    axes = np.concatenate((a, b, np.cross(a[:, :, None, :], b[:, None, :, :]).reshape(-1, 9, 3)), axis=1)
    norm = np.linalg.norm(axes, axis=2)
    axes /= np.maximum(norm[:, :, None], 1e-12)
    dist = np.abs(np.einsum("nij,nj->ni", axes, center[idx_a] - center[idx_b]))
    rad = np.abs(axes @ a.transpose(0, 2, 1)).sum(2) + np.abs(axes @ b.transpose(0, 2, 1)).sum(2)
    return np.where(norm > 1e-11, dist - rad, -np.inf).max(1)
```

### 必须断言的 6 条硬红线
1. **纯方块断言**：`all(e["type"] == "cube" for e in elements)` 且 `meshes == 0`。
2. **结构连通性**：同一刚性骨骼链内所有结构方块均通过 `sat_gap < -1e-5` 连通至骨架根部（零悬空零件）；多节弯角/尖刺相邻段实叠 `sat_gap <= -0.35`。
3. **跨动静组件零穿模**：对全部活动骨骼 vs 静止骨骼方块，在所有动画关键帧与加密采样点（含半帧中点）校验 `sat_gap >= -1e-6`。
4. **首尾与跨轨零误差**：循环动作 `t=0` 与 `t=end`、衔接动作 `clipA(end)` 与 `clipB(0)` 全部骨骼通道误差 `<= 1e-6`。
5. **静息/收纳态外部特效零露馅**：休眠态外部 VFX 骨骼缩放严格 `[0, 0, 0]`，且 Edit 模式几何原点藏入主体内部（`inset >= 0.3 BB`）。
6. **特效光环/音符铁律**：周期外扩环严禁可见倒退收缩区间；浮空音符/符文/火星用纯方块实叠雕塑，不依赖易穿帮的透明镂空片。
