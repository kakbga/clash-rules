# clash-rules-mrs

基于 [Loyalsoldier/clash-rules](https://github.com/Loyalsoldier/clash-rules) 纯文本规则集，每日定时同步并编译为 **Mihomo (Clash.Meta)** 原生二进制规则集（`.mrs` 格式），同时由 `.mrs` 转换为 **Shadowrocket / Loon / Surge / Quantumult X** 通用 `.list` 规则集。`custom/list/` 中还可以原样发布其他格式的 list（如 Quantumult X 格式）。

## 特性

- **二进制编译**：体积缩减 60% ~ 80%，降低内存占用与解析耗时。
- **通用兼容**：可编译的规则同时提供 `.mrs` 和通用 `.list`，Shadowrocket、Loon、Surge 可直接使用，Quantumult X 开启资源解析器后也可使用；`custom/list/` 还支持原样发布客户端专用格式。
- **精确排除**：`custom/exclude/<name>.list` 可在合并后、发布前从对应生成规则集中精确删除指定规则，MRS 和 list 同步生效。
- **文件头信息**：`mrs2list.py` 生成的通用 list 顶部包含规则集名称、说明、类型、仓库/订阅地址、更新时间及最终规则条数。
- **APNIC CN IP**：每日从 APNIC `delegated-apnic-latest` 与 APNIC WHOIS `inetnum` / `inet6num` 合并生成 `cnipv4`、`cnipv6` 的 MRS 和 list，聚合为最小 CIDR 集合。WHOIS 中包含其他国家分配块下的 CN 登记子网，具体说明见下文。
- **每日同步**：GitHub Actions 于北京时间每日 08:00（UTC 00:00）自动拉取上游规则、APNIC 统计和 WHOIS 数据，并处理 `custom/` 中的自定义规则。
- **结构规范**：上游源码保存在 `raw/<source>/`，自定义源保存在 `custom/`，构建产物直接提交到 `main` 分支的 `ruleset/mrs/` 和 `ruleset/list/` 目录，客户端通过 `raw.githubusercontent.com` 直链订阅，不经过任何 CDN。

> 订阅地址是 `main` 分支的 raw 直链，GitHub 侧约有 5 分钟缓存，规则更新不会瞬时生效；若所在网络无法直连 `raw.githubusercontent.com`，需要在客户端为规则集单独指定代理（`rule-providers` 的 `proxy` 字段）。

> `ruleset/mrs/` 和 `ruleset/list/` 均由同步任务自动生成：每次运行都会重建这两个目录。`ruleset/mrs/` 包含上游/YAML 自定义的编译结果、APNIC CN IP 生成结果，以及 `custom/mrs/` 中不重名的新增原文件；`ruleset/list/` 包含上述编译结果的转换结果，以及 `custom/list/` 中不重名的新增原文件。请勿手动修改这两个目录，自定义规则请修改 `custom/` 中的源文件。

> 转换链路：`custom/domain|ipcidr/*.yaml`（以及上游 `raw/`、APNIC 统计与 WHOIS）→ 编译并合并为 `ruleset/mrs/` → 按 `custom/exclude/<name>.list` 精确排除规则 → `scripts/mrs2list.py` 解码生成 `ruleset/list/`。`custom/mrs/*.mrs` 只原样复制到 `ruleset/mrs/`，`custom/list/*.list` 只原样复制到 `ruleset/list/`；这两个目录不解析、不转换、不合并、不参与排除，也不生成另一种格式。如果目标目录已有同名文件则直接跳过，不复制也不覆盖。文件名建议使用小写字母、数字和 `-`。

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
│   ├── exclude/                 # 精确排除清单：从同名生成规则集中删除列出的规则行
│   │   └── direct.list
│   ├── ipcidr/                  # 自定义 ipcidr 规则源（手写 YAML，同名会与上游合并）
│   ├── list/                    # 任意 list 原文件，仅原样复制到 ruleset/list
│   │   └── hongguo.list
│   └── mrs/                     # 任意 MRS 原文件，仅原样复制到 ruleset/mrs
├── scripts/build.sh             # 下载上游 txt，并把上游和 custom/domain|ipcidr 的 YAML 编译成 .mrs
├── scripts/build_apnic.py       # 解析 APNIC delegated 与 WHOIS CN 地址段并生成 MRS
├── scripts/mrs2list.py          # 用 mihomo 解码 .mrs 并转换为通用 .list
├── scripts/apply_excludes.py    # 应用 custom/exclude 精确排除并重建 MRS
├── ruleset/
│   ├── mrs/                     # Mihomo (Clash.Meta) 二进制规则集 (.mrs 格式)
│   └── list/                    # Shadowrocket/Loon/Surge/Quantumult X通用 .list 规则集
├── raw/                         # 运行时的上游原文、APNIC 统计与 WHOIS 数据，已 gitignore
└── out/                         # 运行时的编译产物，已 gitignore
```

---

## 自定义规则（custom）

自定义规则在 `custom/` 下按类型维护，同步任务会自动处理并发布：

- `custom/domain/*.yaml`：域名规则，对应 `behavior: domain`。
- `custom/ipcidr/*.yaml`：IP 段规则，对应 `behavior: ipcidr`（需要时自行新建该目录）。
- 文件名 `<name>.yaml` 即规则集名称。若与上游 13 个规则集之一或 APNIC 生成的 `cnipv4`、`cnipv6` 同名且 behavior 相同，会与该生成结果**去重合并**，统一生成 `ruleset/mrs/<name>.mrs` 和 `ruleset/list/<name>.list`，例如 `custom/domain/direct.yaml` 合并进 `direct`、`custom/ipcidr/cnipv4.yaml` 合并进 APNIC 的 `cnipv4`；同名但 behavior 不同会报错。
- 没有同名生成规则集时，和之前一样作为独立规则集生成 `ruleset/mrs/<name>.mrs` 和 `ruleset/list/<name>.list`。
- 一个文件只能放一种 behavior，请勿把域名和 IP 段混在同一个文件里。
- `custom/list/*.list`：若 `ruleset/list/` 中不存在同名文件，则把原文件原样复制为 `ruleset/list/<name>.list`；若已存在同名文件则直接跳过，不复制、不覆盖。不解析、不转换、不生成 MRS，内容不要求是通用格式。
- `custom/mrs/*.mrs`：若 `ruleset/mrs/` 中不存在同名文件，则把原文件原样复制为 `ruleset/mrs/<name>.mrs`；若已存在同名文件（包括上游或 YAML 自定义生成的规则集）则直接跳过，不复制、不覆盖、不合并。不解析、不校验、**不生成对应的 list**。
- `custom/exclude/<name>.list`：排除清单，在编译/合并完成后、生成 list 之前，从 `ruleset/mrs/<name>.mrs` 中精确删除清单列出的规则，再重新生成 list；MRS 和 list 会同步生效。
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

当前 `custom/list/hongguo.list` 是仅发布 list 的 **Quantumult X 格式**规则集，包含 47 条 `HOST-SUFFIX` 和 4 条 `HOST-KEYWORD`：

```text
HOST-KEYWORD, ad-union-sdk
HOST-SUFFIX, hongguoapp.com
```

同步时会原样复制到 `ruleset/list/hongguo.list`，不做格式转换。它是 Quantumult X 专用格式，不是 Surge/Mihomo 通用 list。

### 排除规则（custom/exclude）

`custom/exclude/<name>.list` 只从 MRS 主流程生成的同名规则集中删除规则，不影响 `custom/list`、`custom/mrs` 的纯复制通道，也不会修改 `custom/domain`、`custom/ipcidr` 的源文件。

```text
# 空行和 # 开头的整行注释会被忽略
DOMAIN-SUFFIX,zijieapi.com
DOMAIN,ads3-normal-hl.zijieapi.com
IP-CIDR,203.0.113.0/24
IP-CIDR6,2001:db8::/32
```

- 规则行按最终通用 list 的写法精确匹配（允许类型大写及逗号前后空格）；支持 `DOMAIN`、`DOMAIN-SUFFIX`、`IP-CIDR`、`IP-CIDR6`。
- 排除发生在 YAML 自定义合并之后、`mrs2list.py` 之前，过滤后的 MRS 会重新编码，再由它生成 list。
- `custom/exclude/direct.list` 对应 `ruleset/mrs/direct.mrs`；如果目标规则集不存在会报错，因为纯 list/MRS 复制通道不参与排除。
- 没有匹配到的排除行会打印 warning；如果规则全被排除导致规则集为空，会直接报错。删除排除文件后，之后同步不会再排除这些规则。

---

## APNIC CN IP 规则集

每日同步会合并以下三份数据生成两个 `behavior: ipcidr` 规则集：

- <https://ftp.apnic.net/stats/apnic/delegated-apnic-latest>
- <https://ftp.apnic.net/apnic/whois/apnic.db.inetnum.gz>
- <https://ftp.apnic.net/apnic/whois/apnic.db.inet6num.gz>

| 规则名称 | 说明 | MRS | list |
| :--- | :--- | :--- | :--- |
| cnipv4 | APNIC delegated 与 WHOIS 合并的 CN IPv4 地址段 | `ruleset/mrs/cnipv4.mrs` | `ruleset/list/cnipv4.list` |
| cnipv6 | APNIC delegated 与 WHOIS 合并的 CN IPv6 地址段 | `ruleset/mrs/cnipv6.mrs` | `ruleset/list/cnipv6.list` |

- delegated 部分只采用 `registry=apnic`、`country=CN`、`type=ipv4|ipv6`、`status=allocated|assigned` 的记录。
- WHOIS 部分采用所有 `country=CN` 的 `inetnum` / `inet6num` 对象，不区分 portable 与 non-portable。
- WHOIS 中包含 delegated 父分配属于其他国家、但登记国家为 CN 的子网，例如阿里云国际的 `8.128.0.0/10`、`43.0.0.0/10`。这些地址会直接进入 `cnipv4` / `cnipv6`，不等同于中国大陆地址；如果不想让它们直连，需要用 `custom/exclude/cnipv4.list`、`custom/exclude/cnipv6.list` 精确排除。
- delegated 的 IPv4 `value` 是地址数量，会换算为起止范围再拆成 CIDR；IPv6 的 `value` 是前缀长度，直接生成前缀。
- WHOIS 的 IPv4 `inetnum` 是起止范围并拆成 CIDR；IPv6 `inet6num` 直接使用前缀。
- 三份数据汇总后使用 CIDR 聚合去掉重复、重叠和相邻网段，IPv4 输出 `IP-CIDR`，IPv6 输出 `IP-CIDR6`。
- `scripts/build_apnic.py` 生成 `cnipv4.mrs`、`cnipv6.mrs` 到 `out/apnic/`，随后进入与其它规则集相同的 `custom/exclude` 排除、`mrs2list.py` 转 list、文件头与更新时间继承流程。
- 可以在 `custom/ipcidr/cnipv4.yaml`、`cnipv6.yaml` 中追加自定义网段：APNIC 先生成基准 MRS，`build.sh` 再把同名 YAML 编译并与基准**去重合并**，覆盖为最终结果。放到 `custom/domain/` 下则因 behavior 不匹配而报错。
- `custom/exclude/cnipv4.list`、`cnipv6.list` 可以正常排除对应 CIDR；`custom/mrs`、`custom/list` 中同名原文件因目标已存在会被跳过。
- 原始数据保存为 `raw/apnic/delegated-apnic-latest.txt`、`raw/apnic/apnic.db.inetnum.gz`、`raw/apnic/apnic.db.inet6num.gz`；下载失败、缺少输入文件、校验不到 delegated 文件头、没有 CN 记录或转换失败时同步会中止，不会发布空结果，已发布的旧产物保持不变。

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
| cncidr | ipcidr | [cncidr.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/cncidr.mrs) | [cncidr.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/cncidr.list) | Loyalsoldier 中国 IPv4/IPv6 段 |
| cnipv4 | ipcidr | [cnipv4.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/cnipv4.mrs) | [cnipv4.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/cnipv4.list) | APNIC delegated 与 WHOIS 合并的 CN IPv4 地址段 |
| cnipv6 | ipcidr | [cnipv6.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/cnipv6.mrs) | [cnipv6.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/cnipv6.list) | APNIC delegated 与 WHOIS 合并的 CN IPv6 地址段 |
| private | domain | [private.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/private.mrs) | [private.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/private.list) | 私有网络域名 |
| lancidr | ipcidr | [lancidr.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/lancidr.mrs) | [lancidr.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/lancidr.list) | 局域网 IP 段 |
| gfw | domain | [gfw.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/gfw.mrs) | [gfw.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/gfw.list) | GFW 域名列表 |
| proxy | domain | [proxy.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/proxy.mrs) | [proxy.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/proxy.list) | 常用代理域名 |
| reject | domain | [reject.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/reject.mrs) | [reject.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/reject.list) | 广告及隐私追踪域名 |
| apple | domain | [apple.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/apple.mrs) | [apple.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/apple.list) | Apple 可直连的域名 |
| google | domain | [google.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/google.mrs) | [google.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/google.list) | 谷歌服务域名 |
| icloud | domain | [icloud.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/icloud.mrs) | [icloud.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/icloud.list) | iCloud 可直连域名 |
| tld-not-cn | domain | [tld-not-cn.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/tld-not-cn.mrs) | [tld-not-cn.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/tld-not-cn.list) | 非 .cn 顶级域名 |
| telegramcidr | ipcidr | [telegramcidr.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/telegramcidr.mrs) | [telegramcidr.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/telegramcidr.list) | Telegram IP 段 |
| greatfire | domain | [greatfire.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/greatfire.mrs) | [greatfire.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/greatfire.list) | GreatFire 域名列表 |
| adobe | domain | [adobe.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/adobe.mrs) | [adobe.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/adobe.list) | Adobe 屏蔽域名（自定义） |
| ai | domain | [ai.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/ai.mrs) | [ai.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/ai.list) | AI 合集代理域名（自定义） |
| steamcn | domain | [steamcn.mrs](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/steamcn.mrs) | [steamcn.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/steamcn.list) | Steam 直连相关域名（自定义） |
| hongguo | domain |   | [hongguo.list](https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/hongguo.list) | 红果App广告、埋点、统计域名（自定义） |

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

  cnipv4:
    type: http
    behavior: ipcidr
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/cnipv4.mrs"
    path: ./ruleset/cnipv4.mrs
    interval: 86400

  cnipv6:
    type: http
    behavior: ipcidr
    format: mrs
    url: "https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/mrs/cnipv6.mrs"
    path: ./ruleset/cnipv6.mrs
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

> `hongguo` 是 Quantumult X 格式（`HOST-SUFFIX` / `HOST-KEYWORD`）的规则集，仅发布到 `ruleset/list/hongguo.list`，没有 `hongguo.mrs`。它不是 Surge/Mihomo 通用 list，不能作为普通 `RULE-SET` 或 Mihomo `classical` 规则集引用。

---

## 通用 list 格式（Shadowrocket / Loon / Surge / Quantumult X）

`ruleset/list/` 下的 `.list` 文件有两类来源：

- 由 13 个上游规则集、APNIC 生成的 `cnipv4` / `cnipv6` 及 `custom/domain`、`custom/ipcidr` 生成的 `.mrs` 转换而来，这部分使用如下通用格式。
- `custom/list/*.list` 原样复制而来，不要求通用格式（当前 `hongguo` 为 Quantumult X 的 `HOST-SUFFIX` / `HOST-KEYWORD` 格式）。

`custom/mrs/` 完全不参与 list 生成，只把 `ruleset/mrs/` 中尚不存在同名文件的原文件复制过去，同名则跳过。由 `.mrs` 生成的 list 使用各客户端通用的 Surge 规则集文本：每行一条规则、不含策略。

由 `scripts/mrs2list.py` 生成的通用 list 顶部带 `#` 注释文件头，以 `direct` 为例：

```text
# Rule Set      : direct
# Description   : 常用直连域名
# Type          : domain
# Format        : Surge-style rule set
# Repository    : https://github.com/kakbga/clash-rules
# Source        : https://github.com/Loyalsoldier/clash-rules
# Subscribe URL : https://raw.githubusercontent.com/kakbga/clash-rules/main/ruleset/list/direct.list
# Updated       : 2026-12-28 08:00:00 +08:00
# Rule Count    : 108088

DOMAIN-SUFFIX,example.com
```

- `Rule Count` 只统计实际规则行，是合并、精确排除之后的最终条数。
- `Updated` 使用北京时间；只有规则内容发生变化或首次生成文件头时才更新时间，内容未变时沿用上一次发布的 `Updated`。
- `custom/list/*.list` 是原样复制通道，不会被 `mrs2list.py` 改写，也不会自动添加这个文件头。

| 规则集条目 | 通用 list 中的写法 |
| :--- | :--- |
| `+.example.com`（匹配自身及子域名） | `DOMAIN-SUFFIX,example.com` |
| `www.example.com`（精确匹配） | `DOMAIN,www.example.com` |
| `1.2.3.0/24` | `IP-CIDR,1.2.3.0/24` |
| `2001:db8::/32` | `IP-CIDR6,2001:db8::/32` |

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
