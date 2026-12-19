# clash-rules-mrs

基于 [Loyalsoldier/clash-rules](https://github.com/Loyalsoldier/clash-rules) 纯文本规则集，每日定时同步并编译为 **Mihomo (Clash.Meta)** 原生二进制规则集（`.mrs` 格式）。

## 特性

- **二进制编译**：体积缩减 60% ~ 80%，降低内存占用与解析耗时。
- **每日同步**：GitHub Actions 于北京时间每日 07:00（UTC 23:00）自动拉取上游规则并构建。
- **结构规范**：源码保存在 `raw/<source>/`，构建产物直接提交到 `main` 分支的 `ruleset/mrs/` 目录，客户端通过 `raw.githubusercontent.com` 直链订阅，不经过任何 CDN。

> 订阅地址是 `main` 分支的 raw 直链，GitHub 侧约有 5 分钟缓存，规则更新不会瞬时生效；若所在网络无法直连 `raw.githubusercontent.com`，需要在客户端为规则集单独指定代理（`rule-providers` 的 `proxy` 字段）。

> `ruleset/mrs/` 由同步任务自动维护：每次只覆盖下面规则集列表里的 13 个文件，其它文件（你的自定义规则）保持不动。自定义规则同样需要是 `mihomo convert-ruleset` 产出的 `.mrs` 文件，文件名不要和这 13 个重名。

---

## 目录结构

```
.
├── .github/workflows/sync.yml   # 每日 07:00 构建，并把产物提交回 main
├── scripts/build.sh             # 下载上游 txt，用 mihomo 编译成 .mrs
├── ruleset/
│   └── mrs/                     # 发布目录，raw 直链指向这里（生成 13 个 + 你的自定义）
├── raw/                         # 运行时的上游原文，已 gitignore
└── out/                         # 运行时的编译产物，已 gitignore
```

---

## 推荐配置（白名单：绕过大陆模式）

适用于绝大多数“国内流量直连、其余流量走代理”的分流场景：

```yaml
rule-providers:
  private:
    type: http
    behavior: domain
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/private.mrs"
    path: ./ruleset/private.mrs
    interval: 86400

  lancidr:
    type: http
    behavior: ipcidr
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/lancidr.mrs"
    path: ./ruleset/lancidr.mrs
    interval: 86400

  direct:
    type: http
    behavior: domain
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/direct.mrs"
    path: ./ruleset/direct.mrs
    interval: 86400

  cncidr:
    type: http
    behavior: ipcidr
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/cncidr.mrs"
    path: ./ruleset/cncidr.mrs
    interval: 86400

rules:
  - RULE-SET,private,DIRECT
  - RULE-SET,lancidr,DIRECT,no-resolve
  - RULE-SET,direct,DIRECT
  - RULE-SET,cncidr,DIRECT
  - GEOIP,CN,DIRECT
  - MATCH,PROXY
```

---

## 规则集列表 (Loyalsoldier 源)

| 规则名称 | 规则类型 | 格式 | 订阅路径（main 分支） | 说明 |
| :--- | :--- | :--- | :--- | :--- |
| direct | domain | mrs | ruleset/mrs/direct.mrs | 常用直连域名 |
| cncidr | ipcidr | mrs | ruleset/mrs/cncidr.mrs | 中国大陆 IPv4/IPv6 段 |
| private | domain | mrs | ruleset/mrs/private.mrs | 私有网络域名 |
| lancidr | ipcidr | mrs | ruleset/mrs/lancidr.mrs | 局域网 IP 段 |
| gfw | domain | mrs | ruleset/mrs/gfw.mrs | GFW 域名列表 |
| proxy | domain | mrs | ruleset/mrs/proxy.mrs | 常用代理域名 |
| reject | domain | mrs | ruleset/mrs/reject.mrs | 广告及隐私追踪域名 |
| apple | domain | mrs | ruleset/mrs/apple.mrs | 苹果常用服务域名 |
| google | domain | mrs | ruleset/mrs/google.mrs | 谷歌服务域名 |
| icloud | domain | mrs | ruleset/mrs/icloud.mrs | 苹果 iCloud 域名 |
| tld-not-cn | domain | mrs | ruleset/mrs/tld-not-cn.mrs | 非 .cn 顶级域名 |
| telegramcidr | ipcidr | mrs | ruleset/mrs/telegramcidr.mrs | Telegram IP 段 |
| greatfire | domain | mrs | ruleset/mrs/greatfire.mrs | GreatFire 域名列表 |

---

## 全量 rule-providers 订阅模版（按需选用）

```yaml
rule-providers:
  reject:
    type: http
    behavior: domain
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/reject.mrs"
    path: ./ruleset/reject.mrs
    interval: 86400

  icloud:
    type: http
    behavior: domain
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/icloud.mrs"
    path: ./ruleset/icloud.mrs
    interval: 86400

  apple:
    type: http
    behavior: domain
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/apple.mrs"
    path: ./ruleset/apple.mrs
    interval: 86400

  google:
    type: http
    behavior: domain
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/google.mrs"
    path: ./ruleset/google.mrs
    interval: 86400

  proxy:
    type: http
    behavior: domain
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/proxy.mrs"
    path: ./ruleset/proxy.mrs
    interval: 86400

  direct:
    type: http
    behavior: domain
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/direct.mrs"
    path: ./ruleset/direct.mrs
    interval: 86400

  private:
    type: http
    behavior: domain
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/private.mrs"
    path: ./ruleset/private.mrs
    interval: 86400

  gfw:
    type: http
    behavior: domain
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/gfw.mrs"
    path: ./ruleset/gfw.mrs
    interval: 86400

  greatfire:
    type: http
    behavior: domain
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/greatfire.mrs"
    path: ./ruleset/greatfire.mrs
    interval: 86400

  tld-not-cn:
    type: http
    behavior: domain
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/tld-not-cn.mrs"
    path: ./ruleset/tld-not-cn.mrs
    interval: 86400

  telegramcidr:
    type: http
    behavior: ipcidr
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/telegramcidr.mrs"
    path: ./ruleset/telegramcidr.mrs
    interval: 86400

  cncidr:
    type: http
    behavior: ipcidr
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/cncidr.mrs"
    path: ./ruleset/cncidr.mrs
    interval: 86400

  lancidr:
    type: http
    behavior: ipcidr
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/lancidr.mrs"
    path: ./ruleset/lancidr.mrs
    interval: 86400
```
