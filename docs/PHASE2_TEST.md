# Phase 1 / Phase 2 测试记录（fr265s 模拟器）

## 环境

- Connect IQ SDK 9.3.0，设备 `fr265s`（API level 5.2，360×360，16bpp）
- 开发者 key：`C:\Users\zhangtingwei\Documents\Garmin\developer_key`
- CIQ Simulator — Forerunner® 265s (5.2.0)
- 数据源：`C:\Users\zhangtingwei\Desktop\guangdong-261124.osm.pbf`（176.1 MB，Geofabrik 广东）

## Phase 1 数据流水线

配置见 `config.json`（城市、PBF 路径、三级 bbox、8 色调色板、署名）。

```
.venv\Scripts\python.exe tools/render_city.py --config config.json --project widget
```

| 级别 | bbox（西,南,东,北） | 瓦片数 | 用途 |
|---|---|---|---|
| z12 | 112.95, 22.85, 113.75, 23.60 | 100 | 全城概览 |
| z14 | 113.10, 23.00, 113.45, 23.30 | 255 | 主城区 / 跑步默认 |
| z16 | 113.22, 23.09, 113.35, 23.20 | 525 | 中心区细节 |

- PBF 解析：2,612,361 个节点、242,990 条 way，耗时 138.9 s
- 渲染：三级共 880 张 256×256 索引 PNG，共 4.18 MB，耗时 15.5 s
- 总耗时 154.4 s
- 每张瓦片右下角烘焙 `© OpenStreetMap contributors` 署名
- `resources.xml` 453 KB，`TileMap.mc` 109 KB（纯 if/else if 链）
- 编译：`BUILD SUCCESSFUL`，零警告，PRG 7,704,620 B

## Phase 2 Widget

功能：

- GPS 跟随，红点固定在屏幕正中
- 上/下键在 z12 / z14 / z16 之间切换
- 屏幕由最多 3×3 块瓦片拼接铺满（圆屏内无黑边）
- 越界自动回退到低一级；无瓦片时显示 `No tile in pack`
- `onUpdate` 零对象分配；位图 `load → draw → null`，同一时刻最多 1 张引用

### 模拟器验证

| 项目 | 结果 |
|---|---|
| 注入广州中心 `23.1291, 113.2644` + 启动 Activity data | ✅ 显示广州地图，红点居中 |
| z14 底部文字 | ✅ `z14 13346/7109 196,142` |
| UP → z16 | ✅ `z16 53386/28438 ...`，细节更清晰 |
| DOWN ×2 → z12 | ✅ `z12 3336/1777 ...`，全城路网可见 |
| 铺满屏幕 | ✅ 三级均无黑边（修复后） |
| 底部文字不超屏 | ✅ 已缩短并上移到圆屏可见区 |
| 内存读数 | 54.8 / 763.6 kB（880 张资源包） |
| 切图/缩放卡顿 | 模拟器中未见明显卡顿；真机待测 |

### 修复过的问题

1. 相邻瓦片偏移符号写反（`-(tx-mTileX)*size` → `+`），导致只有当前瓦片可见。
2. `Math.floor` 在负数上未按预期取整，导致只画 2×2 或 2×1 块、边缘留黑；改为显式判断左右/上下邻居。
3. 调试文字过长被圆屏裁切，缩短为上移后的短标签。
4. 资源写入函数误删刚生成的瓦片（已修复）。

## 真机反馈与修复（2026-11-28）

1. **GPS 10 秒定位、断蓝牙后地图仍在** —— 离线验收核心项通过。
2. **Widget 基础视图收不到 UP/DOWN** —— Garmin 官方限制；增加 Device App 变体（`AMAP MAP`）与 `pushView` 交互子视图。
3. **缩放只到 z12/z14** —— 根因有两个：
   - z15 覆盖不足导致 `recomputeTile` 回退，已用 z14 象限补足 z15 覆盖；
   - 更大根因：映射链超过编译器跳转限制，`Invalid jump offset` 导致编译失败、设备一直跑旧 PRG。已将 `TileMap.mc` 拆分为多个小函数后编译成功。
4. **诊断代码已移除**（事件计数器），正式包只保留 `L:- R:+` / `START: ZOOM` 操作提示。
5. 最终缩放级别：**z12 / z14 / z15**；瓦片 1375 张；PRG 11,630,780 B。

## 已知风险 / 未实现

- 真机 30 分钟稳定性、graphics pool 极限未测
- 未做手动平移；缩放只支持三级
- z16 只覆盖中心区约 13×12 km，范围外自动回退 z14/z12
- 底图样式为简化 8 色，无地名标注
