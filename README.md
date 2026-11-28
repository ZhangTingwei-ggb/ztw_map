# ztw_map — Forerunner 265s 纯离线地图

在 Garmin Forerunner 265s 上显示当前位置周边的**静态离线地图**。不联网、不依赖手机、不请求任何在线瓦片，数据全部预先打包进应用资源。

最终交付形态：**Device App「AMAP MAP」**（`amap_device.prg`）。Widget 版源码保留在 `widget/` 中以满足“独立 Widget”的原始需求，但不再推送到手表。

---

## 1. 当前状态

- [x] Phase 0 可行性 spike（结论见 `PHASE0_REPORT.md`）
- [x] Phase 1 数据流水线（PBF → 瓦片 → CIQ 资源）
- [x] Phase 2 Widget / Device App MVP
- [ ] Phase 3 真机 30 分钟连续运行测试（清单见 `docs/PHASE3_CHECKLIST.md`）

已实测：GPS 约 10 s 定位、断蓝牙/飞行模式下地图正常、四级缩放、箭头朝向、水系显示。

---

## 2. 功能

- 自动跟随 GPS，**箭头标记**固定在屏幕约 62% 高度处，随行进方向旋转（低通平滑）
- 四级缩放：**z12 / z14 / z15 / z16**（约 8 km / 2 km / 1 km / 500 m 每瓦片）
- 屏幕由最多 3×3 块瓦片拼接铺满圆形表盘，无黑边
- 越出瓦片范围自动逐级回退；无可用瓦片时显示 `No tile in pack`
- 界面干净：只有地图 + 箭头，无调试文字
- 水系包含面状水体和 `waterway=river|stream|canal` 线状河道（珠江支流可显示）
- 16 色调色板，不增加位图内存或资源数
- 运行时最多缓存 3 张位图（当前 + 2 邻居），按朝向优先保留前方瓦片
- 只在位置/朝向/缩放变化时重绘，退出时释放 GPS

### 操作

| 操作 | 效果 |
|---|---|
| **UP** | 放大：12 → 14 → 15 → 16 |
| **DOWN** | 缩小：16 → 15 → 14 → 12 |

---

## 3. 目录

```
config.json                    城市配置（PBF 路径、各级 bbox、16 色调色板、署名）
widget/                        原始 Widget 工程（fr265s）
  manifest.xml                 type=widget，Positioning 权限
  source/
    AmapApp.mc / AmapView.mc   应用与地图视图
    AmapDelegate.mc            按键输入
    AmapBaseDelegate.mc        Widget 基础视图 → pushView
    TileMath.mc                Web Mercator
    generated/TileMap.mc       分片映射（自动生成）
  resources/                   瓦片资源、strings、署名
tools/
  render_city.py               PBF → 瓦片 → CIQ 资源（主流水线）
  make_z15_and_resources.py    重建 resources.xml / TileMap.mc（分片）
  derive_z15_from_z14.py       旧版 z15 补全工具（历史用）
  make_device_variant.py       生成 Device App 工程
  make_test_tiles.py           Phase 0 合成瓦片
  verify_tile_math.py          瓦片公式自检
data/                          OSM PBF 数据
build/                         编译产物（amap_device.prg 等）
docs/                          测试记录、验证清单
```

---

## 4. 数据配置与现状

当前广州配置（`config.json`）：

| 级别 | bbox（西,南,东,北） | 瓦片数 |
|---|---|---|
| z12 | 112.95, 22.85, 113.75, 23.60 | 100 |
| z14 | 113.10, 23.00, 113.45, 23.30 | 255 |
| z15 | 113.19, 23.01, 113.37, 23.19 | 324 |
| z16 | 113.19, 23.01, 113.37, 23.19 | 1224 |

共 **1903 张**瓦片，PNG 9.15 MB，编译后 PRG **16.46 MB**。

> fr265s 位图资源硬上限 **2047 个**（含 launcher icon），因此 z15/z16 范围限制在约 18×18 km。再大必须减少其它级别或瓦片数。

> `TileMap.mc` 必须拆成多个小函数（`z12`/`z14`/`z15`/`z16` 及分片），否则单函数过大会触发 `Invalid jump offset` 编译错误。`render_city.py` 之后需运行 `make_z15_and_resources.rebuild_resources()` 重新生成分片映射。

---

## 5. 构建与安装

环境：Python 3.12（工程内 `.venv`，已装 `osmium` + `Pillow`）、Connect IQ SDK 9.3.0、VS Code Monkey C 扩展、开发者 key `C:\Users\zhangtingwei\Documents\Garmin\developer_key`。

### 完整重建（换数据或改样式后）

```powershell
# 1. 渲染瓦片并生成资源（约 3 分钟）
.venv\Scripts\python.exe tools\render_city.py --config config.json --project widget

# 2. 重建分片映射（必须！）
.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'tools'); import make_z15_and_resources as m; m.rebuild_resources()"

# 3. 生成 Device App 工程并编译
$bin='C:\Users\zhangtingwei\AppData\Roaming\Garmin\ConnectIQ\Sdks\connectiq-sdk-win-9.3.0-2026-10-20-95888f262\bin'
.venv\Scripts\python.exe tools\make_device_variant.py --src widget --out build\deviceproj
& "$bin\monkeyc.bat" -o build\amap_device.prg -w -y 'C:\Users\zhangtingwei\Documents\Garmin\developer_key' -f build\deviceproj\monkey.jungle -d fr265s
```

### 安装到手表

1. 数据线连接 265s，打开 `此电脑\Forerunner 265S\Internal Storage\GARMIN\Apps`
2. 复制 `build\amap_device.prg` 进去，安全弹出
3. 等手表完成 “Verifying Garmin Apps”
4. 表盘 **START → Activities & Apps → AMAP MAP → START**

### 模拟器调试

```powershell
& "$bin\simulator.exe"
& "$bin\monkeydo.bat" 'D:\ztw_map\build\amap_device.prg' fr265s
```

然后 **Settings → Set Position** 填 `23.1291 / 113.2644`，**Simulation → Activity data** 点 ▶。

---

## 6. 换其他城市

1. 准备合规 OSM PBF（目标城市已在现有 PBF 内则只改 bbox）：
   - Geofabrik：`https://download.geofabrik.de/`
   - BBBike 自定义提取：`https://extract.bbbike.org/`
2. 修改 `config.json`：`pbf`、`zoom_layers[].bbox`
3. 按第 5 节重新生成、编译、安装

Widget 代码不含城市硬编码。数据必须来自合规 OSM 提取，禁止在线瓦片抓取。

---

## 7. 设计纪律

- `onUpdate` 不创建 Dictionary / Array / 复杂对象
- 位图最多同时持有 3 张（当前 + 2 邻居），绘制后及时置 null
- 映射用 if/else if 分片，不用 switch/case、不用巨大 Dictionary
- 不请求任何网络资源；署名 `© OpenStreetMap contributors` 烘焙进每张瓦片并保留为字符串资源

---

## 8. 测试记录

- `PHASE0_REPORT.md`：SDK / 设备 / API / 资源上限实测
- `docs/PHASE2_TEST.md`：数据流水线与模拟器/真机反馈、修复记录
- `docs/PHASE3_CHECKLIST.md`：真机验证清单

已确认：GPS 约 10 s、断蓝牙离线可用、四级缩放、箭头朝向、水系显示、屏幕铺满。

待确认：30 分钟连续运行稳定性、电量消耗、graphics pool 极限。

---

## 9. 已知限制与未实现

- z16 仅覆盖广州主城区约 18×18 km，范围外逐级回退（2047 位图上限所致）
- 265s 无电子罗盘，静止时箭头保持最后朝向（初始朝北）
- 未实现：手动平移、POI 搜索、路线 GPX 叠加、heading-up 地图旋转、自动缩放
- 若某条河在 OSM 中本身缺失，本地无法补；可换更新更全的 PBF 重渲染
- 编译有若干“container type”类型推断警告，不影响运行
