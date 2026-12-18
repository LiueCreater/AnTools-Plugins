# AnTools Plugins

集成自研 [AnTools Harness](https://github.com/LiueCreater/AnTools-Harness) 插件。仓库只存**插件包**与**索引**，插件运行在 Harness 的 WebView 里；插件版权归各作者，不适用 Harness 本体的 MIT 许可证。

## 目录结构

```text
.
├── index.json                              # 全量索引（Action 生成，勿手改）
├── com.antools.bilidownload.li/            # 一个包名一个目录
│   ├── com.antools.bilidownload.li-1.0.0.zip
│   ├── com.antools.bilidownload.li-1.0.2.zip
│   └── plugin.json                         # 该插件元信息（Action 生成，勿手改）
├── schema/
│   └── plugin.schema.json                  # plugin.json 的 JSON Schema
└── .github/
    ├── scripts/
    │   └── build_plugin_index.py           # 校验 + 生成索引
    └── workflows/
        └── build-plugin-index.yml
```

- 插件目录放在 `main` 分支**根目录**下，目录名即包名；
- 目录内只应有：插件 zip、`plugin.json`（自动生成）、可选的 `README.md` / `LICENSE` / `.keep`；
- 只有 `.keep` 的空占位目录会被跳过，不报错。

## 命名规则

**包名**（= 目录名 = zip 内 `basic.txt` 的 `package`）

- 全小写，只允许 `a-z` `0-9` `.` `_` `-`，至少包含一个点，形如 `com.antools.bilidownload.li`；
- ≤ 60 字符；不得以 `com.antools.harness` 开头（宿主保留）。

**插件包**

- 文件名固定为 `<包名>-<版本名>.zip`，例如 `com.antools.bilidownload.li-1.0.2.zip`；
- 版本名全小写，只允许 `a-z` `0-9` `.` `-` `_`，必须与 zip 内 `basic.txt` 的 `version` **完全一致**（`basic.txt` 未写 `version` 时按 `1.0` 处理）；
- 分隔符 `-` 是必须的：包名可能以数字结尾，没有分隔符就无法切分。

**大小写与字符**

GitHub 路径与 Android 包名都区分大小写，一律小写；**禁止中文、空格、括号、全角符号**。中文只出现在包内 `basic.txt` 与 `README.md` 的内容里。

## 多版本

同一个包目录可以同时保留多个版本的 zip，客户端可自行选择版本：

- `plugin.json` 顶层 `version` / `zip` / `size` / `sha256` / `updatetime` 指向**最新版本**；
- `versions` 数组列出全部版本，按版本新旧倒序；
- 旧版本不会被自动删除，需要清理时手动删 zip，Action 会在下次运行时把对应条目从 `versions` 里去掉。

## 插件包要求

沿用 Harness 的安装校验，这些规则在仓库侧会先跑一遍，避免装上才发现不合格：

| 项目 | 要求 |
|---|---|
| 元信息 | 根目录 `basic.txt`（或 `basis.txt`），一行一个 `键: 值` |
| 说明 | 根目录 `README.md` 必须存在 |
| 入口 | `entry` 指向的 `.html` 必须存在，默认 `ui/index.html` |
| 体积 | 包 ≤ 40MB、文件数 ≤ 400、单文件 ≤ 30MB |
| 路径 | 不允许含 `..`、不允许 `__MACOSX` |
| 禁止内容 | `antools.js`（宿主安装时自动注入）、`.jks` / `.keystore` / `.apk` / `.aab` |
| 必填字段 | `name` `short` `package` `desc` `brief` |
| 字数上限 | `name` ≤ 40、`short` ≤ 10、`desc` ≤ 600、`brief` ≤ 15、`author` ≤ 40 |
| 图标 | 声明 `icon` 时必须存在且 ≤ 2MB |

字段完整定义见 [Harness 插件规范](https://github.com/LiueCreater/AnTools-Harness/blob/main/docs/spec-human.md)。

## plugin.json

由 Action 从 zip 内 `basic.txt` 生成，**唯一真源是 `basic.txt`**，不要手改这个文件（下次推送会被覆盖）。

| 字段 | 来源 | 说明 |
|---|---|---|
| `schema` | 固定 | 当前为 `1`，结构变更时递增 |
| `name` | `basic.txt` | 插件名，可重复，不作唯一键 |
| `short` | `basic.txt` | 主页按钮简写名 |
| `package` | 目录名 | 唯一包名 |
| `version` | 文件名 | 最新版本 |
| `desc` | `basic.txt` | 详细介绍，≤ 600 字 |
| `brief` | `basic.txt` | 一句话简介，≤ 15 字 |
| `author` | `basic.txt` | 作者，可空 |
| `type` | `basic.txt` | `tool` / `automation` / `bundle`，默认 `tool` |
| `icon` | `basic.txt` | 包内图标相对路径，可空 |
| `entry` | `basic.txt` | 入口页，默认 `ui/index.html` |
| `permissions` | `basic.txt` | 权限数组，按顶层逗号拆分展开；`net[a.com,b.com]` 方括号里的逗号属于同一项 |
| `minApi` | `basic.txt` | 整数，默认 `24` |
| `accept` | `basic.txt` | 可接收的分享类型，可空 |
| `zip` | 文件名 | 最新版本的包名 |
| `size` | 实际文件 | 字节数 |
| `sha256` | 实际文件 | 校验和 |
| `uploadtime` | git | 该包首次入库时间，之后不变 |
| `updatetime` | git | 最新版本 zip 的提交时间 |
| `versions` | 目录内全部 zip | `[{version, zip, size, sha256, updatetime}]`，新旧倒序 |

示例（节选）：

```json
{
  "schema": 1,
  "name": "B站下载",
  "package": "com.antools.bilidownload.li",
  "version": "1.0.2",
  "desc": "解析 B 站缓存视频，导出可播放的 MP4。",
  "zip": "com.antools.bilidownload.li-1.0.2.zip",
  "size": 183422,
  "sha256": "9f2c…",
  "permissions": ["file.full", "net[bilibili.com]"],
  "minApi": 24,
  "uploadtime": "2026-12-18T11:20:00+08:00",
  "updatetime": "2026-12-18T15:02:00+08:00",
  "versions": [
    {"version": "1.0.2", "zip": "com.antools.bilidownload.li-1.0.2.zip", "size": 183422, "sha256": "9f2c…", "updatetime": "2026-12-18T15:02:00+08:00"}
  ]
}
```

**扩展**：以后需要新字段时由生成脚本追加，客户端忽略不认识的字段即可，不需要改 `schema`；只有**已有字段语义变更或删除**时才递增 `schema`。

## index.json

只用于**排列与搜索**，刻意保持很小：

```json
[
  {"name": "B站下载", "author": "Liue", "package": "com.antools.bilidownload.li"}
]
```

- 只有 `name`、`author`、`package` 三个字段，后续按需扩展；
- **数组顺序就是排序**：按 `updatetime` 倒序（最近更新在前），同时间按包名升序，因此不需要在数组里重复存时间字段；
- 版本、介绍、图标、权限、体积、下载地址等一律去各自的 `plugin.json` 取，避免索引随插件数量膨胀。

## 时间

- 统一北京时间（`+08:00`），ISO 8601 到秒，例如 `2026-12-18T11:20:00+08:00`；
- `uploadtime`：该包第一次有 zip 进入仓库的时间，写入后不再变化；
- `updatetime`：最新版本 zip 的提交时间；
- 时间全部从 git 提交记录推导，不手写，所以 workflow 里 `actions/checkout` 必须 `fetch-depth: 0`。

## 自动化

`.github/workflows/build-plugin-index.yml`：

- 触发：推送到 `main` 且改动涉及 `*.zip`、`README.md`、索引脚本或 workflow；也可在 Actions 页手动运行；
- 流程：校验 → 生成各 `plugin.json` 与根 `index.json` → 有变化则提交 `chore: 更新插件索引 [skip index]`（带跳过标记，不会自我循环）；
- 失败：任一项校验不通过，job 直接失败并输出 `::error::` 定位到具体文件与字段，**不写任何索引**，坏包不会污染索引；
- 警告：非致命中问题（未知权限名、目录里的多余文件、没有 zip 的占位目录）输出 `::warning::`，不阻断。

网站侧同步在 `LiueCreater.github.io` 的 `Sync Plugins` workflow：每 10 分钟（也可手动 / `repository_dispatch`）从本仓库 raw 拉取 `index.json` 与各 `plugin.json`，写入网站仓库的 `plugins/`。本仓库不需要任何跨仓库 token。

## 新增或更新插件

1. 按 Harness 规范打包，命名 `<包名>-<版本名>.zip`，确保包内 `basic.txt` 的 `package`、`version` 与文件名一致；
2. 把 zip 放进 `main/<包名>/`（不存在就新建目录）；
3. 推送到 `main`，等 Action 跑完；
4. 失败就按日志里的 `::error::` 改，改完再推。

**同版本覆盖（rebuild）是允许的**：版本号不变重新上传 zip 时，`sha256`、`size`、`updatetime` 会更新，`versions` 里仍是同一条。

## 禁止

- 手改 `plugin.json`、`index.json`（会被覆盖，且可能引发无意义提交）；
- 提交源码工程、签名文件（`.jks` / `.keystore`）、`.apk` / `.aab`、`antools.js`；
- 使用中文、大写、空格或其他特殊字符作为目录名与 zip 文件名；
- 用 `..`、绝对路径或 `__MACOSX` 构造包内路径。
