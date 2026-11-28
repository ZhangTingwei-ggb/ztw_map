# Phase 0 — 265s 模拟器 / 真机验证清单

> 本清单里的项目**无法在当前开发环境执行**（无 CIQ SDK / 模拟器 / 真机）。请在你本地逐项执行并回填结果。
> 只有完成这里的所有项，`PHASE0_REPORT.md` 才能从「文档级结论」升级为「实测结论」。

## A. 读取真实内存上限

1. 安装 Connect IQ SDK Manager 并下载设备定义：

   ```powershell
   connect-iq-sdk-manager device download --download-all
   ```

2. 打开 `~/.Garmin/ConnectIQ/Devices/fr265s/compiler.json`，记录：

   | 字段 | 值（待填） |
   |---|---|
   | `appTypes[?].type` | widget |
   | `appTypes[?].memoryLimit` | ______ |
   | `resolution.width / height` | ______ / ______ |
   | `deviceGroup`（API level） | ______ |

   官方文档给出的 Widget 上限是 **786,432 B**，请确认编译器里的实际值一致。
3. 打开 `~/.Garmin/ConnectIQ/Devices/fr265s/simulator.json`，确认 `display.isTouch` 与屏幕尺寸。
4. 打开 `manifest.xml`，确认 `minApiLevel="4.0.0"` 且 `<iq:uses-permission id="Positioning"/>` 存在。

## B. 编译与运行骨架

5. VS Code + Monkey C 插件打开 `widget/`，选择 `fr265s`，Build。
   - [ ] 编译通过，无 `Rez.Drawables` 未定义错误
   - [ ] 生成的 `.prg` 大小：______ KB
6. Run in Simulator，打开 Widget。
   - [ ] 显示 "Waiting for GPS"（未定位时）
   - [ ] 模拟器注入经纬度后显示合成瓦片
   - [ ] 红色定位圆点位于屏幕正中心
   - [ ] 底部调试文字显示与实际注入坐标一致的 `z14 x/y px py`
7. 用模拟器位置模拟移动到相邻瓦片，确认瓦片自动切换且不崩溃。

## C. API 验证（在源码中临时加日志）

8. 在 `AmapView.onShow()` 临时加入：

   ```monkeyc
   Sys.println("has createBufferedBitmap=" + (Graphics has :createBufferedBitmap));
   Sys.println("has drawOffsetBitmap=" + (Dc has :drawOffsetBitmap));
   Sys.println("has DynamicResource=" + (Application.DynamicResource has :build));
   ```

   - [ ] `createBufferedBitmap = true`（预期 true）
   - [ ] `drawOffsetBitmap = true`（预期 true）
   - [ ] `DynamicResource` 不存在或不可用（预期 false / 无该模块）—— 确认路线 B 不可行

9. 确认 `Position.getInfo()` 在 Widget 中可用；记录定位更新频率（秒）：______。

## D. 资源数量压力测试

10. 生成 300 张测试瓦片：

    ```powershell
    py -3.12 tools/make_test_tiles.py --center 31.2304,121.4737 --zoom 14 --count 300
    ```

11. 编译，记录是否出现 `Compiler limit exceeded ... N fields allowed` 之类错误：
    - [ ] 4 张版本编译通过
    - [ ] 300 张版本：编译失败 / 成功；失败信息：________________
12. 若 300 张成功，逐步二分测试上限，记录 drawable 资源上限：______。
13. 对比 4 张与上限版本的**模拟器启动内存**（状态栏读数）：______ KB → ______ KB。

## E. 位图与绘制

14. 用 `packingFormat="png"` 与 `default` 分别编译，记录：
    - PRG 大小：png ______ KB / default ______ KB
    - 切图耗时（肉眼或日志计时）：png ______ ms / default ______ ms
15. 模拟 360×360 圆屏：确认单 256×256 瓦片留白明显（预期），评估 2×2 拼接必要性。
16. 观察 graphics pool：连续切图 50 次是否出现 `OutOfGraphicsMemoryException`。
17. 测试 8 色索引调色板瓦片 vs 全色瓦片的运行时内存差异：______ KB vs ______ KB。

## F. 稳定性 / 真机

18. 真机打开 Widget，关闭蓝牙与手机网络，确认仍能显示地图与定位点。
19. 连续运行 30 分钟：是否崩溃 ______；是否出现明显卡顿 ______；电量变化 ______%。
20. 若出现崩溃：记录复现步骤、模拟器是否复现、日志输出。

## 回填结论

- 推荐路线（A / B）：______
- 实测 widget memoryLimit：______ B
- 实测 drawable 上限：______
- 是否进入 Phase 1：是 / 否，原因：______
