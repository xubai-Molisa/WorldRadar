# WR-03 纵向链路：从视频候选到 SQLite 片单

第一版刻意不改手机网页，先核对片单能否存下、重启能否读回、同一天会不会被重新生成。以下用已确认的手选片单作为测试输入（不是实时推荐）。在仓库根目录运行：

```powershell
py -m worldradar.edition build --day 2026-12-02 --db demo.sqlite3
py -m worldradar.edition show  --day 2026-12-02 --db demo.sqlite3
py -m unittest worldradar.test_edition sources.test_probe sources.test_video_discovery
```

`build` 写 SQLite，`show` 从同一个文件读。两条应输出同一天、6 条、2620 秒；再次 build 不会重选。SQLite 用 WAL、版本号和事务，首次运行建表。同日只接受一次成功提交。超过 2700 秒、没有可追溯时长、重复 ID 或原链接的候选不能增加片单。

加 `--mode live` 会用独立的数据库文件连接 NASA JPL。当前它不是可靠的新片来源，上游异常不会写入假片单；上游正常响应但没有近期合格视频时可写入空片单。这两种状态不同。示例库和实时库不能混用。`show` 找不到指定日期返回退出码 2，故障返回 1。不要提交本地 SQLite 文件。

这不是手机已接入的 API，也没有实现常驻 worker 或正式的选片排序。下一步把快照接入只读 API、补一个活跃视频来源，再接手机页。
