# 代码表与交易日历维护（symbols / market calendar）

## symbols.yml 是生成文件

`config/symbols.yml` 由站点源仓库的资产行情配置（watchlist）通过 `scripts/sync_live_symbols.py --write` 生成，
**不要手改**；在源仓库增删改资产行情标的后重新生成，然后在这里 `git pull --rebase` → commit → push
（行情循环每 5 分钟可能提交数据，先拉再推）。

字段：
- `groups.<组>.source`：`tencent` 或 `coinbase`；`market`（可选）：使用哪个交易日历，缺省 = 组名。
- `symbols[].key`：站点页面 id（股票 = 代码小写、`.` → `-`，如 `0700-hk`；资产 = 资产 id，如 `gold_usd`），即 `prices.json` 里 `quotes` 的键。
- `symbols[].code`：数据源代码；`sym`：展示代码 / 名称。

| 组 | 日历 | code 格式 | 例子 | 开市时频率 | 收盘后 |
|---|---|---|---|---|---|
| us_equity | us_equity | `us` + 代码，无交易所后缀 | `usNVDA`、`usTLT` | 10 分钟（2026-12-06 21:00 ET 起覆盖 23×5 夜盘与盘后；北京时间 09:00–10:00 暂停不抓） | +20 分钟一次 |
| hk_equity | hk_equity | `hk` + 5 位补零 | `hk00700` | 10 分钟 | +20 分钟一次 |
| cn_equity | cn_equity | `sh` / `sz` + 6 位 | `sh600900`、`sz300308` | 10 分钟 | +15 分钟一次 |
| futures_fx | cme_globex | 腾讯外盘期货 `hf_XX`、汇率 `whXXXYYY` | `hf_CL`、`hf_OIL`、`hf_GC`、`whUSDCNY` | 15 分钟 | +30 分钟一次 |
| crypto | crypto | Coinbase 交易对 | `BTC-USD`、`ETH-USD` | 10 分钟（24/7，写入历史） | — |

腾讯报价接口只认无后缀代码：`usNVDA.OQ` 会让整批返回 `v_pv_none_match`。

## 交易日历（config/market_calendar.yml）

- 每个市场：`tz`、`sessions`（交易所当地时间）、`holidays`、`half_days` / `half_day_sessions`、`early_close`、`valid_through`、`source`（官方页面）。
- 美股自 2026-12-06 周日 21:00 ET（北京时间 12-07 周一 10:00）起按 `extended_from` + `weekly` 进入 23×5 电子盘（Nasdaq / NYSE Arca 等）：周日 21:00 至周五 20:00 ET，周一至周四 20:00–21:00 ET 暂停。21:00–24:00 ET 的成交属于下一交易日，因此假日前夜不交易、假日当天 21:00 仍可为下一交易日开盘。官方收盘与开盘/收盘集合竞价仍是 09:30–16:00 ET，日度「收盘价」不用夜盘最后一笔。
- 超过 `valid_through` 时按“工作日即开市”处理，`prices.json` 的 `groups.<组>.calendar_valid` 变为 `false`。
- **每年要做**：交易所公布下一年安排后补 `holidays` / `half_days` / `early_close` 并改 `valid_through`，同时在注释里写来源链接：
  - 美股：https://www.nyse.com/markets/hours-calendars（目前到 2027-12-31）
  - 港股：HKEX 每年发布的交易日历通告（目前到 2026-12-31）
  - A 股：上交所“休市安排”公告（目前到 2026-12-31）
  - CME Globex：未载入假日（按开市处理，最多多抓一次）
- 改完运行 `python -m unittest discover -s tests -t .` 和 `python scripts/fetch_live.py --status`。

## 手动运行

Actions → live-prices → Run workflow；`force` 留空 = 按日历正常判断，填 `all` 或组名（逗号分隔）= 第一轮强制抓取。
`mode=loop`（默认）启动一个循环；已有循环在跑时新循环会排队，等当前循环结束再接上。`mode=watchdog` 只做看门狗检查，已有循环就立即退出。`minutes` 用来缩短测试循环。

## 调度方式（只在 GitHub 上运行）

- 一个 Actions 任务内循环约 5 小时 40 分钟，每 5 分钟（:02、:07 …）按日历抓一次，数据有变化才提交；结束前自动触发下一轮（GitHub 单个任务最长 6 小时）。任务时长是睡眠，不是单次请求。
- 运行列表里 `watchdog` 是看门狗：已有 `collector` 在跑或在排队时，几秒内退出，collector 任务显示为 skipped，这是正常的。循环挂了、被取消或没接上时，由它重新拉起。GitHub 的定时触发不稳定，不能改成纯 cron 来当可靠频率。
- 同一时间最多一个循环在写（并发组 `live-prices-loop`，不要改名，否则新旧循环会重叠）。最近一次成功抓取看 `data/live/status.json` 和各组 `fetched_at`，不要只看 `generated_at`。说明与实测见 `docs/runtime.md`。
- 要彻底停止：Actions → live-prices → Disable workflow。不要为了换代码去取消正在跑的 collector；下一轮交接会拉取 `main`。
