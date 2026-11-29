# ztw_map — Forerunner 265s 纯离线地图

一个 Garmin Connect IQ 应用：在 **Forerunner 265s** 上显示当前位置周边的**静态离线地图**。不联网、不依赖手机、不请求任何在线瓦片。地图数据来自合规 OpenStreetMap PBF，自行渲染成 PNG 瓦片并打包进应用资源。

最终交付形态是 **Device App「AMAP MAP」**。原始 Widget 源码保留在 `widget/`，但真机发现 Widget 基础视图无法接收 UP/DOWN（系统占用），所以实际使用 Device App 版本。

- 仓库：https://github.com/ZhangTingwei-ggb/ztw_map （Public）
- 当前城市：广州；z12 / z14 / z15 / z16 四级缩放；1903 张瓦片；编译后 PRG 约 16.5 MB

---

## 目录速览

| 路径 | 说明 |
|---|---|
| `widget/` | Connect IQ 工程源码（Widget 形态，含全部瓦片资源） |
| `widget/source/*.mc` | Monkey C 源码：视图、输入、Web Mercator、瓦片映射 |
| `widget/source/generated/TileMap.mc` | 自动生成的分片映射（**不要手改**） |
| `widget/resources/drawables/` | **1903 张瓦片 PNG 已提交** + launcher icon |
| `config.json` | 城市配置：PBF 路径、各级 bbox、16 色调色板、署名 |
| `tools/render_city.py` | 主数据流水线：PBF → 瓦片 → CIQ 资源 |
| `tools/make_device_variant.py` | 从 Widget 工程生成 Device App 工程 |
| `tools/make_z15_and_resources.py` | 重建 `resources.xml` / 分片 `TileMap.mc` |
| `tools/bbox_from_center.py` | 用中心点 + 半径计算 bbox 和瓦片数 |
| `tools/make_test_tiles.py` | Phase 0 合成测试瓦片（历史用途） |
| `tools/verify_tile_math.py` | 瓦片公式自检 |
| `docs/` | 各阶段测试记录与验证清单 |
| `data/` | 本地放 PBF（**不提交**，176 MB） |
| `build/` | 编译产物（**不提交**） |

> **重要**：瓦片 PNG 已经提交，所以 clone 后直接编译就能用，不需要下载 PBF。PBF 只在你想重新渲染或更换城市时才需要。

---

## 1. 我要直接使用（广州），怎么做？

### 1.1 准备环境

1. **VS Code** + 官方 **Monkey C** 扩展
2. **Connect IQ SDK Manager**：安装 SDK 9.3.0，并下载设备定义 `fr265s`（SDK Manager → Devices → API level 5.2 → Forerunner 265s）
3. **Java 17**（SDK 编译器需要）
4. **开发者 key**：VS Code 命令面板 → `Monkey C: Generate a Developer Key`，保存到任意目录，并设置 `monkeyC.developerKeyPath` 指向它
5. Python 3（仅用于生成 Device App 工程，标准库即可，无需第三方包）

### 1.2 clone 并编译

```powershell
git clone https://github.com/ZhangTingwei-ggb/ztw_map.git
cd ztw_map

# 生成 Device App 工程（纯标准库，任意 Python 3）
py -3 tools/make_device_variant.py --src widget --out build/deviceproj

# 用命令行编译（也可在 VS Code 里 Build for Device）
$bin='C:\Users\zhangtingwei\AppData\Roaming\Garmin\ConnectIQ\Sdks\connectiq-sdk-win-9.3.0-2026-10-20-95888f262\bin'
& "$bin\monkeyc.bat" -o build\amap_device.prg -w `
  -y 'C:\Users\zhangtingwei\Documents\Garmin\developer_key' `
  -f build\deviceproj\monkey.jungle -d fr265s
```

> SDK 路径和 key 路径请换成你自己机器上的实际路径。

### 1.3 安装到手表

1. 用**数据线**连接 265s
2. 打开 `此电脑\Forerunner 265S\Internal Storage\GARMIN\Apps`
3. 复制 `build\amap_device.prg` 进去
4. **安全弹出**硬件，拔线，等待手表显示 “Verifying Garmin Apps” 完成
5. 手表上：**START → Activities & Apps → AMAP MAP → START**

> 新表拔线后 `Apps` 里的 `.prg` 会“消失”，这是 Garmin 把已安装应用移入受保护存储，属于正常现象。卸载需用 Garmin Express 或手表上 Connect IQ Store 的已安装列表。

### 1.4 操作

| 按键 | 功能 |
|---|---|
| **UP** | 放大 z12 → z14 → z15 → z16 |
| **DOWN** | 缩小 z16 → z15 → z14 → z12 |

打开后自动跟随 GPS，中心附近的**箭头**表示当前位置与朝向；箭头位于屏幕约 62% 高度处，方便看前方；地图右上角/下方无文字干扰。越出打包范围会自动回退到低一级；完全无瓦片时显示 `No tile in pack`。

---

## 2. 在模拟器里调试

```powershell
& "$bin\simulator.exe"
& "$bin\monkeydo.bat" 'D:\ztw_map\build\amap_device.prg' fr265s
```

然后：

1. 模拟器菜单 **Settings → Set Position…**：Latitude `23.1291`，Longitude `113.2644`
2. **Simulation → Activity data** → 点左下角 **▶** 开始定位模拟
3. 可以改坐标测试其它位置，例如 `23.0393, 113.2715`
4. UP/DOWN 测试四级缩放；走动测试箭头转向和瓦片切换

---

## 3. 它怎么工作

### 3.1 瓦片与定位

用标准 Web Mercator：

```
n = 2^zoom
xtile = floor((lon + 180) / 360 * n)
ytile = floor((1 - ln(tan(lat_rad) + 1/cos(lat_rad)) / π) / 2 * n)
```

GPS 算出的瓦片内像素偏移用来把当前位置固定到屏幕指定位置。屏幕由最多 3×3 块 256×256 瓦片拼接铺满圆形表盘。

### 3.2 资源映射

`TileMap.mc` 用 `if / else if` 链把 `(z,x,y)` 映射到 `Rez.Drawables.tile_z_x_y`。**不能用Dictionary，也不能把几千个分支写进一个函数**——否则编译器报 `Invalid jump offset`。脚本会按 z 和 x 范围拆成多个小函数。

### 3.3 运行内存纪律

- `onUpdate` 不创建 Dictionary / Array / 对象；数学计算放在 GPS 回调和 `changeZoom` 里
- 位图最多同时持有 **3 张**（当前 + 2 邻居），按朝向优先缓存前方瓦片
- 只在位置 / 朝向 / 缩放变化时重绘；退出时释放 GPS 和位图

### 3.4 设备限制（实测）

| 项目 | 实测值 |
|---|---|
| fr265s Widget / watchApp 内存 | 786,432 B (768 KB) |
| **位图资源数量上限** | **2047 个（含 launcher icon）** |
| PRG 空间上限 | 64 MB |
| API level | 5.2 |
| 屏幕 | 360×360，16bpp，AMOLED 圆形 |

因为 2047 上限，广州 z12(100) + z14(255) + z15(324) + z16(1224) = **1903 张**，已接近极限。想给某一级更大范围，必须减少其它级别或瓦片数。

---

## 4. 数据流水线详解（从 PBF 重新生成）

只有当你想**重新渲染**或**更换城市**时才需要这一步。

### 4.1 安装 Python 依赖

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install osmium Pillow
```

### 4.2 获取 OSM PBF（合规来源）

- **Geofabrik**（每日更新，推荐省级提取）：https://download.geofabrik.de/
  - 广东（含广州）：`https://download.geofabrik.de/asia/china/guangdong/guangdong-latest.osm.pbf`
- **BBBike**（城市/自定义提取）：https://extract.bbbike.org/ ，已有城市列表 https://download.bbbike.org/osm/bbbike/

把下载到的 `.pbf` 放到 `data/` 目录。**不要提交 PBF 到 Git**（体积 100 MB+，且可从来源重新下载）。

### 4.3 配置 `config.json`

```json
{
  "city": "Guangzhou",
  "pbf": "D:/ztw_map/data/guangdong-261127.osm.pbf",
  "center": [23.1291, 113.2644],
  "zoom_layers": [
    { "zoom": 12, "bbox": [112.95, 22.85, 113.75, 23.60], "name": "whole metro area" },
    { "zoom": 14, "bbox": [113.10, 23.00, 113.45, 23.30], "name": "urban core" },
    { "zoom": 15, "bbox": [113.19, 23.01, 113.37, 23.19], "name": "mid detail" },
    { "zoom": 16, "bbox": [113.19, 23.01, 113.37, 23.19], "name": "fine detail" }
  ],
  "palette": ["F7F4EC", "...16 colors..."],
  "attribution": "© OpenStreetMap contributors"
}
```

- `bbox` 格式：**[西, 南, 东, 北]**（经度、纬度）
- `zoom_layers` 定义要打包的级别，每个级别独立 bbox
- `palette` 是 16 色调色板（位数不变，内存不增加）
- `attribution` 会烘焙进每张瓦片右下角，也会写进 strings 资源

### 4.4 运行流水线

```powershell
# 1) PBF -> 瓦片 -> resources.xml（会清空旧 tile_*.png 后重新生成）
.venv\Scripts\python.exe tools\render_city.py --config config.json --project widget

# 2) 重建分片映射（重要！否则编译会报 Invalid jump offset）
.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'tools'); import make_z15_and_resources as m; m.rebuild_resources()"

# 3) 生成 Device App 工程
py -3 tools/make_device_variant.py --src widget --out build/deviceproj

# 4) 编译
& "$bin\monkeyc.bat" -o build\amap_device.prg -w -y <你的key> -f build\deviceproj\monkey.jungle -d fr265s
```

脚本做了什么：

1. 用 `osmium` 读 PBF，只保留 bbox 内的节点和道路/建筑/水体/绿地等要素
2. 按 Web Mercator 把要素投影到各级别的瓦片像素
3. 用 Pillow 画到 256×256 RGB 画布，量化为配置里的 16 色索引 PNG
4. 在每张瓦片右下角烘焙 OSM 署名
5. 生成 `widget/resources/resources.xml` 和分片 `TileMap.mc`

渲染性能参考：176 MB 广东 PBF 解析约 140–180 秒，1903 张瓦片渲染约 15–25 秒。

### 4.5 水系说明

OSM 里河流/支流大多是线要素 `waterway=river|stream|canal`，而不是面。流水线同时渲染：

- 面状水体：`natural=water`、`waterway=riverbank`、`landuse=reservoir`
- 线状水系：`waterway=river|stream|canal|ditch|drain|dock`

所以珠江支流能正常显示。如果某条河在 OSM 中本身没有数据，本地无法补，只能换更新更全的 PBF 重渲染。

---

## 5. 换其他城市（完整教程）

下面以“北京、中心 39.9042,116.4074、常跑半径 12 km”为例。

### 第 1 步：算 bbox 和瓦片数

先用工具算一下范围，避免超过 2047 位图上限：

```powershell
py -3 tools/bbox_from_center.py --center 39.9042,116.4074 --radius 12 --zoom 16
```

会输出类似：

```
bbox     : [116.24868, 39.80779, 116.56612, 40.00061]
z16 tiles: 1180
WARNING: too many tiles for one zoom level on fr265s (2047 bitmap limit).
```

> 1180 张 z16 已经很大。建议分配预算：z12 约 100、z14 约 250、z15 约 300、z16 约 1200，总和控制在 1900 左右。

如果提示过多，减小 `--radius`，或只给 z16 更小的半径、z14/z12 覆盖更大范围。

### 第 2 步：准备该城市的 PBF

**情况 A：已有覆盖该城市的 PBF（比如同一个省级文件）**
- 直接用第 1 步算出的 bbox 改 `config.json`，**不用重新下载**

**情况 B：需要新 PBF**
- Geofabrik：找到省份/城市页面，下载 `xxx-latest.osm.pbf`，放到 `data/`
- 或 BBBike 自定义提取：打开 https://extract.bbbike.org/ ，把第 1 步的 bbox 填进去，选 PBF 格式，下载后放到 `data/`

### 第 3 步：改 `config.json`

```json
{
  "city": "Beijing",
  "pbf": "D:/ztw_map/data/beijing-latest.osm.pbf",
  "center": [39.9042, 116.4074],
  "zoom_layers": [
    { "zoom": 12, "bbox": [116.15, 39.75, 116.70, 40.05], "name": "overview" },
    { "zoom": 14, "bbox": [116.25, 39.80, 116.58, 40.02], "name": "urban" },
    { "zoom": 15, "bbox": [116.25, 39.81, 116.56, 40.00], "name": "mid" },
    { "zoom": 16, "bbox": [116.25, 39.81, 116.56, 40.00], "name": "fine" }
  ]
}
```

### 第 4 步：重新生成、编译、安装

按第 4.4 节的 4 条命令执行，然后把 `build/amap_device.prg` 复制到手表 `GARMIN\Apps`。

### 第 5 步：验证

在模拟器或真机上把位置改到新城市中心，确认地图、缩放、箭头都正常。

> **Widget 代码里没有任何城市硬编码**，换城市只需改 `config.json` 并重新生成资源。

---

## 6. 合规与署名

- 数据来源必须是合规 OSM PBF（Geofabrik / BBBike / 自产），**禁止抓取在线瓦片服务器**
- 每张瓦片右下角烘焙 `© OpenStreetMap contributors`，`strings.xml` 里也保留 `Attribution` 字符串资源
- 本项目不包含任何在线瓦片请求代码

---

## 7. 常见问题

| 现象 | 原因 / 解决 |
|---|---|
| `Invalid jump offset` 编译失败 | `TileMap.mc` 映射函数太大；必须运行 `make_z15_and_resources.rebuild_resources()` 生成分片函数 |
| `Number of bitmap resources exceeds system limit of 2047` | 瓦片太多；用 `bbox_from_center.py` 缩小范围 |
| 手表找不到 AMAP MAP | 它是 Device App，在 **START → Activities & Apps** 里，不在 glance 轮盘 |
| 一直 `Waiting for GPS` | 到室外定位；模拟器里要开 Activity data 的 ▶ |
| 地图有黑边 | 检查位置是否超出 bbox；超出会回退或显示 `No tile in pack` |
| 支流不显示 | 确认用了最新 `render_city.py`（含 line waterway 渲染），并重渲染 |
| `python` 命令不可用 | 用 Python launcher：`py -3 ...` |

---

## 8. 已知限制 / 未实现

- z16 仅覆盖约 18×18 km（广州主城区），范围外逐级回退（2047 位图上限）
- 265s 无电子罗盘，静止时箭头保持最后朝向（初始朝北）
- 未实现：手动平移、GPX 路线叠加、POI 搜索、heading-up 地图旋转、自动缩放
- 编译有若干 `container type` 类型推断警告（位图缓存数组），不影响运行

---

## 9. 测试记录

- `PHASE0_REPORT.md`：SDK / 设备 / API / 资源上限实测
- `docs/PHASE2_TEST.md`：数据流水线、模拟器与真机反馈、问题修复记录
- `docs/PHASE3_CHECKLIST.md`：真机 30 分钟稳定性等验证清单

已实测通过：GPS 约 10 秒定位、断蓝牙/飞行模式离线可用、四级缩放、箭头朝向、水系显示、屏幕铺满。
