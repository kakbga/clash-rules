# clash-rules-mrs

基于 [Loyalsoldier/clash-rules](https://github.com/Loyalsoldier/clash-rules) 纯文本规则集，每日定时同步并编译为 **Mihomo (Clash.Meta)** 原生二进制规则集（`.mrs` 格式），同时转换为 **Shadowrocket / Loon / Surge / Quantumult X** 通用 `.list` 规则集。含 `DOMAIN-KEYWORD` 等 MRS 不支持的规则可以只发布通用 `.list`。

## 特性

- **二进制编译**：体积缩减 60% ~ 80%，降低内存占用与解析耗时。
- **通用兼容**：可编译的规则同时提供 `.mrs` 和通用 `.list` 格式；仅 list 的规则同样可直接引用。Shadowrocket、Loon、Surge 可直接使用，Quantumult X 开启资源解析器后也可使用。
- **每日同步**：GitHub Actions 于北京时间每日 08:00（UTC 00:00）自动拉取上游规则，并连同 `custom/` 中的自定义规则一起构建。
- **结构规范**：上游源码保存在 `raw/<source>/`，自定义源保存在 `custom/`，构建产物直接提交到 `main` 分支的 `ruleset/mrs/` 和 `ruleset/list/` 目录，客户端通过 `raw.githubusercontent.com` 直链订阅，不经过任何 CDN。

> 订阅地址是 `main` 分支的 raw 直链，GitHub 侧约有 5 分钟缓存，规则更新不会瞬时生效；若所在网络无法直连 `raw.githubusercontent.com`，需要在客户端为规则集单独指定代理（`rule-providers` 的 `proxy` 字段）。

> `ruleset/mrs/` 和 `ruleset/list/` 均由同步任务自动生成：每次运行都会重建这两个目录。`ruleset/mrs/` 包含上游/YAML 自定义的编译结果，以及 `custom/mrs/` 中不重名的新增原文件；`ruleset/list/` 包含上述编译结果的转换结果，以及 `custom/list/` 中不重名的新增原文件。请勿手动修改这两个目录，自定义规则请修改 `custom/` 中的源文件。

> 转换链路：`custom/domain|ipcidr/*.yaml`（以及上游 `raw/`）→ 编译为 `ruleset/mrs/` → `scripts/mrs2list.py` 解码生成 `ruleset/list/`。`custom/mrs/*.mrs` 只原样复制到 `ruleset/mrs/`，`custom/list/*.list` 只原样复制到 `ruleset/list/`；这两个目录不解析、不转换、不合并，也不生成另一种格式。如果目标目录已有同名文件则直接跳过，不复制也不覆盖。文件名建议使用小写字母、数字和 `-`。

> 如果上游某个规则集暂时为空（`payload` 没有条目），本次同步会跳过它并继续发布上一次成功生成的 MRS/list，不会影响其它规则集的更新。

---

## 目录结构

```
.
├── .github/workflows/sync.yml   # 每日 08:00 构建，并把产物提交回 main
├── custom/
│   ├── domain/                  # 自定义 domain 规则源（手写 YAML，同名会与上游合并）
│   │   ├── adobe.yaml
│   │   ├── ai.yaml
│   │   ├── direct.yaml
│   │   └── steamcn.yaml
│   ├── ipcidr/                  # 自定义 ipcidr 规则源（需要时自行新建）
│   ├── list/                    # 任意 list 原文件，仅原样复制到 ruleset/list
│   │   └── hongguo.list
│   ├── mrs/                     # 任意 MRS 原文件，仅原样复制到 ruleset/mrs
│   │   └── .gitkeep
│   └── rewrite/                 # QX rewrite 源，不参与 ruleset 发布
│       ├── hongguo.list
│       └── rewrite.snippet
├── scripts/build.sh             # 下载上游 txt，并把上游和 custom/domain|ipcidr 的 YAML 编译成 .mrs
├── scripts/mrs2list.py          # 用 mihomo 解码 .mrs 并转换为通用 .list
├── ruleset/
│   ├── mrs/                     # Mihomo (Clash.Meta) 二进制规则集 (.mrs 格式)
│   └── list/                    # Shadowrocket/Loon/Surge/Quantumult X通用 .list 规则集
├── raw/                         # 运行时的上游原文，已 gitignore
└── out/                         # 运行时的编译产物，已 gitignore
```

---

## 自定义规则（custom）

自定义规则在 `custom/` 下按类型维护，同步任务会自动处理并发布：

- `custom/domain/*.yaml`：域名规则，对应 `behavior: domain`。
- `custom/ipcidr/*.yaml`：IP 段规则，对应 `behavior: ipcidr`（需要时自行新建该目录）。
- 文件名 `<name>.yaml` 即规则集名称。若与上游 13 个规则集之一同名且 behavior 相同，会与该上游规则集**去重合并**，统一生成 `ruleset/mrs/<name>.mrs` 和 `ruleset/list/<name>.list`，例如 `custom/domain/direct.yaml` 会合并进 `direct`；同名但 behavior 不同会报错。
- 没有同名上游规则集时，和之前一样作为独立规则集生成 `ruleset/mrs/<name>.mrs` 和 `ruleset/list/<name>.list`。
- 一个文件只能放一种 behavior，请勿把域名和 IP 段混在同一个文件里。
- `custom/list/*.list`：若 `ruleset/list/` 中不存在同名文件，则把原文件原样复制为 `ruleset/list/<name>.list`；若已存在同名文件则直接跳过，不复制、不覆盖。不解析、不转换、不生成 MRS，内容不要求是通用格式。
- `custom/mrs/*.mrs`：若 `ruleset/mrs/` 中不存在同名文件，则把原文件原样复制为 `ruleset/mrs/<name>.mrs`；若已存在同名文件（包括上游或 YAML 自定义生成的规则集）则直接跳过，不复制、不覆盖、不合并。不解析、不校验、**不生成对应的 list**。
- `ruleset/mrs/`、`ruleset/list/` 是生成产物，不要手动修改；删除或改名 `custom/` 中的源文件后，下次同步会自动移除对应的旧产物。

域名源文件示例（`adobe`、`ai`、`steamcn` 为独立规则集，`direct.yaml` 会合并进上游 `direct`）：

```yaml
payload:
  - '+.adobe.com'      # DOMAIN-SUFFIX：匹配 adobe.com 及其子域名
  - 'www.adobe.com'    # DOMAIN：仅精确匹配 www.adobe.com
```

domain YAML 目前只支持这两种写法：`+.domain`（后缀，匹配自身及子域名）和纯域名 `domain`（精确匹配）。Mihomo 的 `.domain`（仅子域名）或 `*` 通配写法无法等价生成通用 list，遇到时构建会报错，不会输出错误的规则。

IP 段源文件示例：

```yaml
payload:
  - '1.2.3.0/24'        # 生成 IP-CIDR
  - '2001:db8::/32'     # 生成 IP-CIDR6
```

当前 `custom/list/hongguo.list` 是仅发布 list 的规则集，完整保留 47 条 `DOMAIN-SUFFIX` 和 4 条 `DOMAIN-KEYWORD`：

```text
DOMAIN-KEYWORD,ad-union-sdk
DOMAIN-SUFFIX,hongguoapp.com
```

它由 `custom/rewrite/hongguo.list` 转换而来，但 `custom/rewrite/` 本身不参与发布，只作为 QX rewrite 源保留。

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

## 规则集列表

| 规则名称 | 规则类型 | mrs订阅 | list订阅 | 说明 |
| :--- | :--- | :--- | :--- | :--- |
| direct | domain | [direct.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/direct.mrs) | [direct.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/direct.list) | 常用直连域名 |
| cncidr | ipcidr | [cncidr.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/cncidr.mrs) | [cncidr.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/cncidr.list) | 中国大陆 IPv4/IPv6 段 |
| private | domain | [private.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/private.mrs) | [private.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/private.list) | 私有网络域名 |
| lancidr | ipcidr | [lancidr.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/lancidr.mrs) | [lancidr.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/lancidr.list) | 局域网 IP 段 |
| gfw | domain | [gfw.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/gfw.mrs) | [gfw.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/gfw.list) | GFW 域名列表 |
| proxy | domain | [proxy.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/proxy.mrs) | [proxy.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/proxy.list) | 常用代理域名 |
| reject | domain | [reject.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/reject.mrs) | [reject.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/reject.list) | 广告及隐私追踪域名 |
| apple | domain | [apple.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/apple.mrs) | [apple.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/apple.list) | 中国大陆可直连的域名 |
| google | domain | [google.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/google.mrs) | [google.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/google.list) | 谷歌服务域名 |
| icloud | domain | [icloud.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/icloud.mrs) | [icloud.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/icloud.list) | 苹果直连iCloud域名 |
| tld-not-cn | domain | [tld-not-cn.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/tld-not-cn.mrs) | [tld-not-cn.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/tld-not-cn.list) | 非 .cn 顶级域名 |
| telegramcidr | ipcidr | [telegramcidr.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/telegramcidr.mrs) | [telegramcidr.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/telegramcidr.list) | Telegram IP 段 |
| greatfire | domain | [greatfire.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/greatfire.mrs) | [greatfire.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/greatfire.list) | GreatFire 域名列表 |
| adobe | domain | [adobe.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/adobe.mrs) | [adobe.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/adobe.list) | Adobe 屏蔽域名（自定义） |
| ai | domain | [ai.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/ai.mrs) | [ai.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/ai.list) | AI 合集代理域名（自定义） |
| steamcn | domain | [steamcn.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/steamcn.mrs) | [steamcn.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/steamcn.list) | Steam 直连相关域名（自定义） |
| hongguo | classical | — | [hongguo.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/hongguo.list) | 红果等 App 广告、埋点、统计域名（自定义，仅 list） |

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

  adobe:
    type: http
    behavior: domain
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/adobe.mrs"
    path: ./ruleset/adobe.mrs
    interval: 86400

  ai:
    type: http
    behavior: domain
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/ai.mrs"
    path: ./ruleset/ai.mrs
    interval: 86400

  steamcn:
    type: http
    behavior: domain
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/steamcn.mrs"
    path: ./ruleset/steamcn.mrs
    interval: 86400
```

> `hongguo` 包含 `DOMAIN-KEYWORD` 规则，是仅发布 list 的规则集，没有 `hongguo.mrs`。Mihomo 如需引用，请使用 `behavior: classical`、`format: text`：

```yaml
rule-providers:
  hongguo:
    type: http
    behavior: classical
    format: text
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/hongguo.list"
    path: ./ruleset/hongguo.list
    interval: 86400
```

---

## 通用 list 格式（Shadowrocket / Loon / Surge / Quantumult X）

`ruleset/list/` 下的 `.list` 文件有两类来源：

- 由 13 个上游规则集及 `custom/domain`、`custom/ipcidr` 生成的 `.mrs` 转换而来，这部分使用如下通用格式。
- `custom/list/*.list` 原样复制而来，不要求通用格式（当前 `hongguo` 使用通用格式，包含 `DOMAIN-KEYWORD` 等 MRS 不支持的规则）。

`custom/mrs/` 完全不参与 list 生成，只把 `ruleset/mrs/` 中尚不存在同名文件的原文件复制过去，同名则跳过。通用格式为各客户端通用的 Surge 规则集文本：每行一条规则、不含策略。

| 规则集条目 | 通用 list 中的写法 |
| :--- | :--- |
| `+.example.com`（匹配自身及子域名） | `DOMAIN-SUFFIX,example.com` |
| `www.example.com`（精确匹配） | `DOMAIN,www.example.com` |
| `1.2.3.0/24` | `IP-CIDR,1.2.3.0/24` |
| `2001:db8::/32` | `IP-CIDR6,2001:db8::/32` |
| 关键词 `ad-union-sdk` | `DOMAIN-KEYWORD,ad-union-sdk` |

订阅地址格式（`main` 分支）：

```text
https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/<规则名称>.list
```

例如：<https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/direct.list>

### Surge / Loon / Shadowrocket

在规则中通过 `RULE-SET` 引用 `.list` 地址并指定策略即可，以 Surge 为例：

```ini
[Rule]
RULE-SET,https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/private.list,DIRECT
RULE-SET,https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/lancidr.list,DIRECT,no-resolve
RULE-SET,https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/direct.list,DIRECT
RULE-SET,https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/cncidr.list,DIRECT,no-resolve
```

### Quantumult X

**需要先开启资源解析器**：在 `[general]` 中配置 `resource_parser_url`（或使用 App 内对应的解析器设置）。否则 QX 无法将 `DOMAIN-SUFFIX`、`IP-CIDR6` 等 Surge 格式规则转换为 QX 原生规则。

开启后在 `[filter_remote]` 中引用 `.list`：

```ini
[filter_remote]
https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/reject.list, tag=reject, force-policy=reject, update-interval=86400, enabled=true
```

将 `tag`、`force-policy` 换成自己的策略名即可。
