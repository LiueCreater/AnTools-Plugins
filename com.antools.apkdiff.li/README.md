# APK 对比

选两个 APK，以其中一个为基础，逐项看清另一份到底改了什么。全部解析在手机本地完成，不联网、不上传。

## 用法

1. 点「APK A」「APK B」各选一个 `.apk`（也可以在系统选择器里一次选两个）。
2. 点「读取基本信息」，插件会先算校验值、把文件复制进沙箱，再读出两包的包名、版本名、版本号。
3. 在弹层里选一个作为**基础**，点「开始对比」。
4. 结果页顶部是完整性校验，下面按 APK / AXML / ARSC / DEX / HEX 五个标签查看差异；条目多时自动分页，可用「上一页 / 下一页」或页码下拉跳转。ARSC 里的复杂值点条目可展开到具体属性 / 下标 / 复数类别。
5. 需要留档时点「导出报告」，选 TXT 或 HTML。

## 能看什么

- **完整性校验**：两包的 MD5、SHA-256、CRC32 全文与是否一致。
- **APK 签名**：放在 CRC32 下面。比对证书 DER 的 SHA-256，显示证书主题、签发者、算法、有效期与 v1/v2/v3 方案，并给出「一致 / 不一致 / 部分一致 / 未签名」。只确认签名身份，不做密码学验签。
- **APK**：ZIP 条目新增、删除、变更（CRC、原始/压缩大小、压缩方式），可按分类筛选；每页 50 条，AXML / ARSC 每页 100 条，DEX 每页 40 条，上万条也不卡。
- **AXML**：默认 `AndroidManifest.xml`，也可切到包内任意 `.xml`；把 XML 拍平成 `元素/@属性` 后逐条比较，显示属性数、差异数与每一处 A → B。
- **ARSC**：`resources.arsc` 的资源条目与取值，按 `type/name@config`（语言、地区、密度、night、sdk）展开后比较；style、array、plurals 等复杂值已展开成子项，逐条看属性名 / 下标 / 复数类别的 A → B，父级 style 变化会单独标出。
- **DEX**：`classes*.dex` 的类、方法、字段签名增删；类名可点开看具体方法/字段差异。
- **HEX**：默认「整包」，按偏移对齐、4 KB 分块统计差异，并可直接看十六进制；可切到「按条目（解压后）」对单个条目逐字节比较，支持首个差异、上一/下一差异跳转。

## 外观

跟随 AnTools 本体的深浅色主题：页面透明，卡片用宿主注入的 `--ant-*` 变量做半透明框，换主题或换壁纸即时生效，不用重启插件。页面、标签切换与弹层带轻量过渡动画，系统开启「减少动态效果」时自动禁用。

## 导出

报告写到 `AnTools/com.antools.apkdiff.li/report/`，文件名形如 `APK对比_v1.0demo10_vs_v1.0demo11fix2.txt`。TXT 适合 grep，HTML 适合直接发给别人看。列表过长时报告只保留前若干条并注明省略数量，界面里同样有上限。

## 边界与已知限制

- ARSC 的 `attr` 枚举 / 标志类 bag 只显示子项原值，不翻译成 `<enum>` 符号名；style 里的 Android 框架属性名不在包内，显示为 `android:0x…`。
- DEX 只到类/方法/字段的签名级，方法体指令变化要看 `classes.dex` 的 HEX。
- HEX 整包按偏移对齐，两份长度不同时末尾按差异计，可能存在整体位移；要确认具体条目请切「按条目」。
- 不支持 ZIP64 的 APK（会明确报错）；单条目解压上限 64 MB，DEX 96 MB。
- 只处理 `.apk`；签名只比对证书身份，不验证签名本身是否有效。

## 权限

只申请 `file.limited` 与 `ui.toast`：

- `file.limited`：通过系统选择器读取你选中的 APK，复制进插件沙箱解析，结果导出到 `AnTools/<包名>/`。
- `ui.toast`：短提示。

不申请 `file.full`，也不访问共享存储里的其他文件。

## 目录

```
basic.txt            插件元信息
README.md            本文件
assets/icon.png      图标
ui/index.html        入口页
ui/style.css         样式
ui/js/bytes.js       字节读写
ui/js/hash.js        MD5 / SHA-256 / CRC32
ui/js/inflate.js     deflate 解压（原生优先，纯 JS 兜底）
ui/js/zipread.js     ZIP 中央目录与条目读取
ui/js/axml.js        二进制 AXML 解析
ui/js/arsc.js        resources.arsc 展开
ui/js/dex.js         classes*.dex 签名级解析
ui/js/sig.js         v1/v2/v3 签名证书提取
ui/js/core.js        对比流程编排
ui/js/report.js      TXT / HTML 报告
ui/js/app.js         页面交互
```

`antools.js` 由宿主在安装时注入，包内不包含。
