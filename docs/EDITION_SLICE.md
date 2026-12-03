# WR-03 纵向链路：从视频候选到 SQLite 片单

第一版刻意不改手机网页，先核对片单能否存下、重启能否读回、同一天会不会被重新生成。以下用已确认的手选片单作为测试输入（不是实时推荐）。在仓库根目录运行：

```powershell
py -m worldradar.edition build --day 2026-12-02 --db demo.sqlite3
py -m worldradar.edition show  --day 2026-12-02 --db demo.sqlite3
py -m unittest worldradar.test_edition sources.test_probe sources.test_video_discovery
```

`build` 写 SQLite，`show` 从同一个文件读。两条应输出同一天、6 条、2620 秒；再次 build 不会重选。SQLite 用 WAL、版本号和事务，首次运行建表。同日只接受一次成功提交。超过 2700 秒、没有可追溯时长、重复 ID 或原链接的候选不能增加片单。

加 `--mode live` 会用独立的数据库文件连接 Blender 官方频道。上游异常不会写入假片单；上游正常响应但没有近期合格视频时可写入空片单。这两种状态不同。示例库和实时库不能混用。`show` 找不到指定日期返回退出码 2，故障返回 1。不要提交本地 SQLite 文件。

这一节只验证存储。手机网页接入、实时来源和运行器分别见下文和 [运行说明](LOCAL_WORKER.md)。

## 在安卓网页里读同一份数据库片单

先执行上面的 build，然后运行：

```powershell
py -m worldradar.web --day 2026-12-02 --db demo.sqlite3
```

访问终端给出的 `http://127.0.0.1:8000/?edition=db`。页面会标「数据库演示」，不是新推荐；刷新读取同一份结果。没有该日片单会提示重试，不会偷偷换回静态样例。有效的空片单有自己的结束状态。不带查询参数的原始演示仍保留。

本地桥接只读 `GET /api/v1/today`，模式由启动参数固定，日期默认随北京时间换日（可用 `--timezone` 指定），也可用 `--day` 固定，API 不进入离线缓存。它与手机页面同源、不依赖外部包、不对外部署。尚未切换到正式技术栈。真实播放沿用原始 B 站链接和焦点哔哩入口，但本数据库版本未在真机复验。已用 Pixel 7 emulation 验证数据库成功读取、刷新一致、API 失败不替换样片、重试及原有静态模式。

## 实源试跑

另用 `--mode live` 分别启动 build 和 web（两个命令使用同一个实时库，例如 `--db live.sqlite3`，不能与 demo.sqlite3 混用）。相同日期成功后重跑不换片；手动 build 需指定日期；web 若不传 `--day`，会读当天已生成的片单。浏览 `/?edition=db` 会显示「来源片单」。2026-12-03 实跑得到 1 条、38:25，来自官方频道提供的 2305 秒时长，未补样片。此轮主要验通原视频可发现、时长可追踪和预算受控，不代表推荐质量、兴趣多样性或播放真机验收。
