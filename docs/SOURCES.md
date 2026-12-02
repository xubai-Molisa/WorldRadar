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
