# WorldRadar · 进度与复验

## WR-01：Android 优先的手机片单原型

- 基线：`7b482e1`。按实施计划先验证手机网页，不擅自改成原生 APK。原型在 `prototype/`，没有服务端、账号或自动采集。
- 片单冻结为 6 条创作者在 TED 发布的视频，分布于科学、工程、社会和生活等方向，合计 38:52。链接和时长来自各原视频页的 VideoObject 元数据（2026-12-02 核验）；均为跳转，不嵌入、下载或转载视频。片单上的中文标题是编辑概括，不是原题。
- 当前片单不含未经核验的 B 站素材，复制按钮留给符合规则的 BV 链接。焦点哔哩、外部播放器、设备上安装到桌面均未在真机确认。浏览器显示的 Web App Manifest 不等同于发布了 APK；断网时只能查看此前成功缓存的样片，不支持离线播放。
- 启动：在仓库根目录执行 `python -m http.server 8000 --bind 127.0.0.1 --directory prototype`，浏览器打开 `http://127.0.0.1:8000/`。Android 真机使用已授权的同网测试地址或 HTTPS 内网入口；未配置部署。剪贴板通常需安全上下文，失败时页面给出长按原链接的提示。
- 测试：`node --test prototype/edition.test.mjs`。安卓窄屏、刷新、链接点击等浏览器验证与真机验证分开记录。

## WR-01：移动端异常路径

- 下载完成的原型页面和手选片单能在断网后重新打开。缓存限同源原型静态文件和固定片单，不缓存视频或外部页面；更新静态内容时需同步递增 `prototype/sw.js` 的缓存版本。
- 首次加载失败可重试，不会换一批推荐。系统不允许剪贴板写入时显示可选中的原链接，仍可从原视频入口打开。
- 2026-12-02 用 Chromium 158 + Playwright 的 Pixel 7 配置验证：版面、固定展示 6 条、刷新一致、模拟外站跳转和返回、断网重开后恢复联网、模拟 HTTP 503 后重试、拒绝剪贴板后手动复制入口，全部通过。另有 4 项规则单测通过。模拟外站不等于真实视频播放成功，Android 真机未测。
- 启动本地服务后复跑：`node prototype/smoke.mjs`、`node prototype/resilience.test.mjs`（需安装 Playwright 和 Chromium；可用 `CHROMIUM_PATH` 指向已有 Chromium）。

## 下一步

1. 用 Android Chrome 真机从首页点开原视频并返回，记录设备、Chrome 版本、网络、是否另需登录和点击到播放的耗时。补测无 App、慢网、失效链接和强退。iOS Safari 后测。
2. 在稳定且获准的渠道核对 B 站视频与可信时长，加入真实样片，测试焦点哔哩复制降级。只有真机验证后才标记一键唤起可用。
3. 收一条真实使用反馈，再按实施计划进入来源契约和自动选片。不把手选样片当作自动化成果。

## WR-01：B 站与焦点哔哩真机试用

- Windows 原型已由许白试过。第二期保留 6 条、共 43:40：以 3Blue1Brown 的一条 B 站官方双语视频替换原来的生活实验样片。原视频页 HTTP 200，页面 VideoObject 与 `video:duration` 均为 478 秒（2026-12-02 核验）；这只核对了素材和时长，不代表能在每台设备播放。
- Android 上的 B 站卡提供「用焦点哔哩打开」，按 [Chrome Intent 文档](https://developer.chrome.com/docs/android/intents) 指向[焦点哔哩稳定版](https://github.com/L1Xu4n/FocuBili/blob/v1.9.0/android/app/src/main/AndroidManifest.xml#L76-L103)，不自动触发，不面向预览版。也保留 B 站原页与复制原链接，自动复制失败可长按复制。
- 真机试用：电脑和手机连同一个你信任的 Wi-Fi，只在测试期间用 `py -m http.server 8000 --bind 0.0.0.0 --directory prototype` 启动。用 `ipconfig` 找电脑 Wi-Fi 的 IPv4 地址，手机 Chrome 打开 `http://电脑的IPv4:8000/`。按需仅为受信任的专用网络放行，测试完 Ctrl+C。若局域网隔离或阻断，用已授权的 HTTPS 测试入口，不要关闭防火墙。
- 在手机上点「用焦点哔哩打开」，看是否直接到这一条视频并播放；返回后试一次复制原链接。普通局域网 HTTP 可能不支持自动复制或离线缓存，长按复制是预期降级。尚未在 Android 真机确认唤起及播放。

## 真机结果与 WR-02 首轮

- 许白确认实际 Android 手机从 WorldRadar 点击「用焦点哔哩打开」后直接播放了指定 B 站视频（2026-12-02）。设备型号、版本、耗时未提供；未装应用和复制降级仍未真机验收。
- WR-02 来源探针支持固定样例和真实请求。NASA、GitHub Releases、Crossref 与已知 TED 视频页的一轮实连均返回 HTTP 200，详情见 [来源契约](docs/SOURCES.md) 和 [调研进度](docs/RESEARCH.md)。还没有自动发现或每日生成片单。
