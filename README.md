# qxnet-page

## 定时拨测

`.github/workflows/netprobe.yml` 每周一 03:17 UTC（北京时间 11:17）自动运行一次 `tools/netprobe.py`，用 Globalping 公共探针重测城市链路，更新 `net-links.json` 后自动提交上线。也可以在 Actions 页面手动触发 `netprobe`。

拨测覆盖国内 9 个服务端城市、13 个海外城市以及曼谷、吉隆坡、迪拜、法兰克福；异常值会按地理期望过滤。
