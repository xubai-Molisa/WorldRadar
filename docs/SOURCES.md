# WR-02：来源小试

从仓库根目录运行（只用 Python 标准库，无须 token）：

```powershell
py -m sources.probe
py -m sources.probe --live
py -m unittest sources.test_probe -v
```

第一条只读仓库里专门构造的固定样例，适合离线复验。第二条每个来源只访问一个固定的公开端点，输出 JSON，不修改片单。第三条测试故障时是否真的降级，而不是用假结果填补。

## 契约与限制

| 来源 | 提取字段与约束 | 2026-12-02 实连 |
|---|---|---|
| [NASA 发布方 RSS](https://www.nasa.gov/rss-feeds/) | 新闻标题、原页、发布时间；使用 feed 项 ID（或原页），接收官方 `www.nasa.gov` 与 `science.nasa.gov`，只取前五项，不读取正文 | HTTP 200，5 条 |
| [GitHub Releases](https://docs.github.com/en/rest/releases/releases#list-releases) | FastAPI 版本号、发布页和发布时间；排除草稿、预发布；不读源码或资产 | HTTP 200，5 条 |
| [Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) | 公开书目标题、DOI 和日期；日期只到月或年时不补造日期。关键词只是测试用，命中不代表论文质量或新闻性 | HTTP 200，5 条 |
| [TED 原视频页](https://www.ted.com/talks/terry_moore_how_to_tie_your_shoes) | 只试一个已知的官方视频页，用其嵌入的 VideoObject 确认时长 162 秒；不是自动发现视频的接口 | HTTP 200，1 条 |

- 结果字段按 `source/kind/id/title/url/published/duration_seconds` 输出。前三类只是选题线索，时长为 null；不能直接塞进 45 分钟片单。
- 每个来源独立报告：`ok` 有可用记录；`empty` 上游可读但为空；`invalid` 有行但没有符合契约的记录；`unavailable` 请求、文件或整体结构失败。命令在有非 ok 来源时返回 1，但保留其他源的输出。429 不重试，也不会偷偷转为固定样例。样例仅用于验证代码。
- 每份 live 输出包含请求地址、HTTP 状态和响应 SHA-256。实连样本哈希：NASA `757172cb68d84dd81586695edd40bb7ee1d09ef0f925a59d84732f54ef0a1e64`；GitHub `9a39761b52ef443e7d685693611b54c9554e014847fc6f130aa9be18df269787`；Crossref `86514cf417bab590e432d282e2bb86a91e9147012e3a1ce3626b0d66099276fb`；TED `5ada1664373d94e75e0141d3cacfd0ba518ec1bc83855f8438ad933de1b592a8`。上游实时变化，复验不要求哈希相同。仓库只保存小型测试样例和响应证据，不保存第三方整页。

## 自动发现视频试验：NASA JPL

- [发布方公布的 HD 视频 RSS](https://www.jpl.nasa.gov/rss/) 提供视频原页、发布时间和部分时长。2026-12-02 首次公开请求返回 HTTP 200，随后 Python CLI 与独立复查均收到 HTTP 202 空响应。以下计数基于首次抓取的 RSS 快照；前 20 条中 18 条有可解析时长，2 条因为缺时长而跳过。前 20 条里没有过去 180 天的新片，不适合充当今日新视频源，可作为有明确关联的背景素材候选。原响应 SHA-256 为 `15a2bfaaeecfd1452e1ec3dbd7210ee76348a8bca8e7be8e56b408ff8cfbd944`。
- 只保留发布方 `/videos/` 原页与可核对的时长，不下载媒体。真实固定样本截取了前四项的最小字段：[月球协作车](https://www.jpl.nasa.gov/videos/nasas-cadre-mini-rovers-to-explore-the-moon-as-a-team/) 67 秒、[底片修复](https://www.jpl.nasa.gov/videos/preserving-the-past-restoring-damaged-photo-negatives/) 53 秒，另外两项缺时长。用同一原视频链接测试正例；同主题的任务介绍页、另一条实拍内容、无时长视频都是反例。这只能验证保守的链接匹配规则，不代表新闻与视频已经自动关联。
- `py -m sources.video_discovery --live --as-of 2026-12-02` 探测真实 RSS，报告新旧子集，不写入今日片单。省略 `--live` 用仓库固定样例复验；也可显式使用 `--rss-file 路径` 解析自备快照。Live 指令遇到 HTTP 202 等失败明确报告，不重试、不假装拿到新数据。可重复传入 `--reference-url` 比对已核验的发布方视频链接；不联网抓取该参数，也不按标题相似度凑数。

## 活跃视频试验：Blender 官方频道

- [Blender Foundation 官方视频站](https://video.blender.org/about) 提供公开频道 [blender_channel](https://video.blender.org/c/blender_channel/videos)。用 [PeerTube 的频道视频列表](https://docs.joinpeertube.org/api-rest-reference/api/video.html) 请求最新 12 条，不登录、不下媒体、不再发布。仅接受该主机、该频道的本地公开非直播、非成人标记记录；URL 必须与该视频 UUID 对应。时长直接来自整数 duration。
- 仅看运行日及向前 30 天（UTC 日期），拒绝未来日期；超长项目仍由选片的 2700 秒硬门拒绝。请求失败、结构错误或整页记录均无法核验时不发布；真实空清单则可保存为空。本轮不声称视频和其他资讯自动对应。
- 2026-12-03 实际 API 返回 HTTP 200，公开频道 → SQLite → 网页链路试跑：一条官方原页、2305 秒；其余未填充到 45 分钟。JPL 接口保留为独立历史探针，不作为失败后填充来源。固定测试快照仅含前五条必要元数据。
