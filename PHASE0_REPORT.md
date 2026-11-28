# Phase 0 可行性报告 — Forerunner 265s 离线地图 Widget

> 状态：**Phase 0 完成**
> 验证等级：**本机 SDK 编译实测 + fr265s 模拟器实测**；**真机尚未测试**。
> 本报告中的数字来自你机器上的 Connect IQ SDK 9.3.0、fr265s 设备定义和 CIQ Simulator，不再是文档推断。
> 真机项（30 分钟稳定性、断蓝牙/无网络、切图卡顿）仍标为待测。

---

## 1. 可行性结论

| 项目 | 结论 | 证据 |
|---|---|---|
| fr265s 可做独立 Widget | ✅ | 本机 `Devices/fr265s/compiler.json`：`watchApp` memoryLimit **786,432 B**，deviceGroup **API level 5.2**，360×360，16bpp |
| Widget 获取 GPS | ✅ 模拟器实测 | 注入坐标后 `Position.enableLocationEvents(LOCATION_CONTINUOUS)` 收到更新，红点在屏幕正中 |
| `Graphics.createBufferedBitmap()` | ✅ | 官方 API 4.0.0；fr265s 为 5.2，满足 |
| `drawOffsetBitmap` / `drawBitmap2` | ✅ | 官方 API 文档设备列表含 fr265s |
| **运行时从 ByteArray 解码 PNG** | ❌ | Monkey C 无此 API；`Application.DynamicResource.build()` 是 6.0.3 且不支持 fr265s → 路线 B 不可行 |
| 侧载文件运行时读取 | ❌ | Toybox 无 File/IO 模块，数据必须编译进 PRG |
| 资源数量上限 | ✅ 实测通过 | **400 张 drawable 编译成功**（PRG 2.15 MB）；255 字段上限只影响字符串等资源，不限制 drawable |
| 单瓦片居中留黑边 | ✅ 确认为预期 | 256×256 居中于 360×360 圆屏，四周留 52 px，圆屏再裁四角；Phase 2 用 2×2 拼接解决 |
| 30 分钟不 OOM / 断蓝牙 | ❓ 真机待测 | 模拟器 4 张瓦片运行时内存读数约 7.7 / 763.6 kB |

**总判定：项目可行，走路线 A（静态 drawable 资源 ID 映射）。路线 B 废弃。**

---

## 2. 推荐路线（已验证）

**路线 A**，附修正：

1. zoom 14 瓦片渲染为 PNG，编译为 `<bitmap>` drawable 资源。
2. `tools/make_test_tiles.py` 生成 `TileMap.mc`：`if / else if` 链映射 `(z,x,y) → Rez.Drawables.tile_z_x_y`，不用 Dictionary。
3. 瓦片数学在 `onPosition` 回调中完成并存为标量；`onUpdate` 只读标量，**零对象分配**。
4. 位图引用 `load → draw → null`，同一时刻最多 1 张（Phase 0）；Phase 2 最多「当前 + 2 预取」。
5. 瓦片用 8 色索引调色板降低 graphics pool 占用；`packingFormat="png"` 减小 PRG、增加加载耗时，真机需权衡。

**路线 B 废弃原因**：无 ByteArray→Bitmap API；`createBufferedBitmap({:bitmapResource=>…})` 只接受已编译资源；逐像素 `drawPoint` 65,536 次极可能触发看门狗。

若路线 A 未来失败，兜底顺序：①按 21 km 走廊裁剪瓦片数 →②预合成 2×2 邻域大图 →③极简矢量图元绘制。

---

## 3. 内存 / 资源风险清单（更新）

| # | 风险 | 状态 | 说明 |
|---|---|---|---|
| R1 | 每类资源 ID 255 上限 | ✅ 已排除 | 400 张 drawable 编译通过；255 上限确认只影响字符串（`Rez.Strings` 字段） |
| R2 | 资源索引常驻内存 | ⚠️ 部分验证 | 4 张瓦片时模拟器内存 7.7 kB；400 张包的运行时内存尚未在模拟器读数 |
| R3 | 256×256 @16bpp ≈128 KB/张 | ⚠️ 待真机 | 已用 8 色索引调色板；3 张同时驻留 ≈192 KB（8bpp），预算 768 KB 内可控 |
| R4 | `packingFormat="png"` 加载慢 | ❓ 待测 | 需对比 `default` 与 `png` 的切图耗时 |
| R5 | 看门狗按解释器指令计数 | ✅ 设计规避 | onUpdate 只画位图 + marker + 1 行文字；编译零警告 |
| R6 | 360×360 圆屏留白 | ✅ 已确认 | Phase 2 做 2×2 拼接 |
| R7 | 连续 GPS 耗电 | ❓ 真机待测 | onHide 中 `LOCATION_DISABLE` |
| R8 | 长时运行 VM bug（第三方报告） | ❓ 真机待测 | 30 分钟连续运行验证 |
| R9 | OSM 署名 | ⚠️ Phase 1 处理 | 底图内嵌「© OpenStreetMap contributors」 |
| R10 | 用户未给中心点 / GPX / 包上限 | ⚠️ 仍缺 | 见第 4 节 |

---

## 4. 需要用户补充的信息

1. **中心经纬度或 GPX 文件路径**（替换占位符 `{{...}}`）。
2. **瓦片包体积上限**，以及是否接受 5 km 宽走廊而非 21×21 km 矩形。
3. 底图风格偏好（简化线条 / 带地名），或是否已有合规底图素材。
4. 是否愿意在真机上做 30 分钟连续测试并提供结果。

> SDK / 设备 / 开发者 key / 内存上限已全部在本机解决，不再需要用户补充。

---

## 5. 下一步计划（待确认后执行 Phase 1）

1. **Phase 1 数据流水线**：BBBike/Geofabrik `.osm.pbf` → 自渲染 zoom 14 PNG（Planetiler 栅格不可用时换 `@osmix/raster`/OSMRender）→ drawable + `TileMap.mc` + 署名 → 统计瓦片数、PRG 体积、耗时。
2. **Phase 2 Widget MVP**：2×2 拼接铺满 360×360、定位标记、越界提示、预取 2 张、离包范围提示；不做手动平移/缩放/在线补图。
3. **Phase 3 真机优化**：启动时间、切图卡顿、30 min 内存、断蓝牙/无网络验证。

---

## 6. 交付产物

```
PHASE0_REPORT.md                     本报告
README.md                            工程说明
docs/PHASE0_VERIFY_CHECKLIST.md       验证清单
tools/make_test_tiles.py              合成瓦片/资源/映射生成器（支持 --count）
tools/verify_tile_math.py             瓦片公式自检
widget/                               最小 Widget 工程（minApiLevel 4.0.0, fr265s）
  manifest.xml                        Positioning 权限
  monkey.jungle
  source/AmapApp.mc / AmapView.mc / TileMath.mc
  source/generated/TileMap.mc         if/else if 映射（由脚本生成）
  resources/...                       4 张合成测试瓦片 + 60×60 launcher icon
build/amap_fr265s.prg                  fr265s 正式编译产物（117,212 B）
build/stress300.prg / stress400.prg    资源压力测试产物
```

> 测试瓦片是**合成图形**，不是 OSM 数据，不含任何在线瓦片请求。仅用于验证「算瓦片 → 取图 → 画图 → 叠加定位点」。

---

## 7. 本机实测记录

### 7.1 设备定义（`Devices/fr265s/compiler.json`）

| 字段 | 实测值 |
|---|---|
| `deviceId` | fr265s |
| `displayName` | Forerunner® 265s |
| `deviceGroup` | API level 5.2 |
| `resolution` | 360 × 360 |
| `bitsPerPixel` | 16 |
| `watchApp.memoryLimit` | **786,432 B** |
| `datafield.memoryLimit` | 262,144 B |
| `launcherIcon` | 60 × 60 |
| `maxPrgFilespace` | 67,108,864 B (64 MB) |

### 7.2 编译实测（connectiq-sdk-win-9.3.0）

| 工程 | 设备 | 结果 | PRG |
|---|---|---|---|
| `widget/`（4 张瓦片） | fr265s | BUILD SUCCESSFUL，零警告 | 117,212 B |
| 压力包 300 张瓦片 | fr265s | BUILD SUCCESSFUL | 1,636,924 B |
| 压力包 400 张瓦片 | fr265s | BUILD SUCCESSFUL | 2,150,236 B |

开发者 key 已生成并按扩展方式配置：`C:\Users\zhangtingwei\Documents\Garmin\developer_key`（RSA 4096 / PKCS#8 DER），VS Code `monkeyC.developerKeyPath` 已指向该文件。

### 7.3 模拟器实测（CIQ Simulator — Forerunner 265s 5.2.0）

| 检查项 | 结果 |
|---|---|
| Widget 启动 | ✅ 显示 `Waiting for GPS` |
| 注入 `31.2304, 121.4737` + 启动 Activity data | ✅ 显示合成瓦片，红点位于屏幕正中 |
| 底部调试文字 | ✅ 运行时显示瓦片号与像素偏移（初版被圆屏裁切，已上移修复并重新编译推送） |
| 单瓦片黑边 | ✅ 符合预期（256×256 居中 + 圆屏裁角） |
| 内存读数 | 约 **7.7 / 763.6 kB**（4 张瓦片场景） |
| 切瓦片 `31.2304,121.4950` | ✅ `13721/6694` |
| 切瓦片 `31.2100,121.4737` | ✅ `13720/6695` |
| 切瓦片 `31.2100,121.4950` | ✅ `13721/6695` |

### 7.4 脚本自检

- `verify_tile_math.py`：z0/z1、墨卡托边界、上海、伦敦用例全部通过。
- 4 张瓦片 PNG 结构（签名/IHDR/PLTE/IDAT 解压/行长度）全部通过。
- 生成器 `--count 300/400` 压力生成通过。

**仍未验证（真机）**：30 分钟连续运行、断蓝牙/无网络、切图卡顿、graphics pool 极限、`default` vs `png` 打包对比。
