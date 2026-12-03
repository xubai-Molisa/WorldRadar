# WR-07：本地单次运行器（试行）

在仓库根目录启动。先检查固定样片；实时另用数据库：

```bash
python -m worldradar.worker --mode fixture --db /tmp/worldradar-fixture.sqlite --not-before 00:00
python -m worldradar.worker --mode live --db /tmp/worldradar-live.sqlite
```

默认按北京时间 07:30 起发布当天片单，可用 `--timezone` 和
`--not-before HH:MM` 修改。Windows 若找不到 IANA 时区需要为
Python 环境提供时区数据（`tzdata`）。每次读取一次时钟，输出一行 JSON
记录目标日、UTC 检查时间和结果：

- `not_due`：没到时间，不读写数据库，退出码 0。
- `available` / `already_available`：该日片单已入库 / 原来就存在，退出码 0；
  成功查询确实无合格视频时片单可以为空，不填假内容。
- `failed`：未确认本次发布，输出错误，退出码 1；不要用示例覆盖实时数据。

适合交给已有的本机调度器定期调用，例如每 15 分钟用固定工作目录与
数据库绝对路径调用，日志由调度器保留。漏掉 07:30 时，同日下一次
启动可补跑；不会回填昨天，也不会改写已发布的日片单。源失败可在下一次
重新尝试。两个进程同时跑可能抓同一个源两次；SQLite 只允许同日保存
一份。起步版还没有租约、持久重试、退避、健康端点、自动备份或开机自启，
也没有替用户安装任务。网页刷新不会触发此命令。

回归：`python -m unittest worldradar.test_worker worldradar.test_edition`。

## 备份和恢复演练

先准备现有目录；每次备份和恢复使用新文件名，不覆盖旧库：

```bash
python -m worldradar.snapshot backup --mode fixture /tmp/worldradar-fixture.sqlite /tmp/fixture-backup-01.sqlite
python -m worldradar.snapshot restore --mode fixture /tmp/fixture-backup-01.sqlite /tmp/fixture-restore-01.sqlite
python -m worldradar.edition show --mode fixture --day YYYY-MM-DD --db /tmp/fixture-restore-01.sqlite
```

日期换成实际出片日期。实时库三个命令均指定 `--mode live`。程序使用
SQLite 一致性备份，会连同 WAL 中已提交内容一起读取，不直接复制正在使用的
数据库文件。输出目录须支持硬链接（如常见 Linux 文件系统或 Windows NTFS）；
不支持时会失败，不发布半成品。恢复先写到新路径，验证日期、视频及总时长后，
如需切换，先停掉使用旧库的服务和任务，再让它们指向新路径。当前只覆盖片单库，
未有收藏、任务和媒体资产可一起备份；暂未自动轮换或异地备份。
