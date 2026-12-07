# 银行与银联直连 · 复核版

版本 1.0.3，复核日期 2026-12-01，发布日 2026-12-07。银行与银联模块 79 条，可选支付模块 5 条。
面向中国大陆网络，目标是减少错误代理分流；不承诺全国全量覆盖，也不承诺消除银行 App 的 VPN 检测提示（见下文机制与限制）。
境外用户应先确认本地直连可用，不建议直接套用。

## 远程安装链接

仓库：https://github.com/weifanglbj/surge-bank-optimized

银行与银联主模块（推荐）：
https://raw.githubusercontent.com/weifanglbj/surge-bank-optimized/main/bank.sgmodule

第三方支付可选模块：
https://raw.githubusercontent.com/weifanglbj/surge-bank-optimized/main/payment.sgmodule

复制对应地址到 Surge 的模块安装入口；主模块与支付附加模块可以同时启用。
main 地址随仓库提交变化。安装或更新后检查最近请求，确认实际分流结果。

## 安装与更新

1. 下载 bank.sgmodule，导入 Surge。若客户端不支持文件导入，放入 Surge 配置目录作为本地模块，或上传 GitHub 后使用对应 Raw HTTPS 地址安装。
2. 替换旧版银行模块，避免同时启用多个版本；使用规则模式。
3. 不需同时安装 bank.list。模块单文件独立可用，没有远程规则集依赖。
4. 如需支付平台和所列共享资源直连，再启用 payment.sgmodule。它可以与银行主模块同时启用，不要求停用银行模块。
5. 在最近请求中检查对应入口是否命中 DIRECT。回退时停用新版，再启用所需旧版。

## 文件

- bank.sgmodule：银行和银联主模块。
- payment.sgmodule：可选支付模块；共享资源也可能被其他网站引用。
- bank.list / payment.list：供主配置 RULE-SET 使用的备选格式，不是模块额外依赖。
- domains.json：唯一规则来源；逐条记录匹配类型、机构、依据、复核日期。
- audit/exclusions.csv：原始清单中未整域收录、排除或暂缓的条目。
- audit/change-summary.json：与原始 126 条清单的对比，自动生成。
- scripts/build.py：生成、检查并打包，使用 Python 3.10+ 标准库。
- tests/test_build.py：范围、错误输入与只读检查的回归测试。
- SHA256SUMS：成品文件的 SHA-256 清单，生成或打包时自动刷新。

## 1.0.3 改了什么

- 回退 1.0.2 新增的 [General] 段，模块恢复为纯 DIRECT。理由见「机制与限制」：`skip-proxy` 在 Surge iOS VIF 模式下无法消除 VPN 检测，却会让这些域名的 MITM / 改写 / 去广告失效。
- 银行模块重新只含 [Rule] 段，79 条规则与支付 5 条均未变动。
- 校验改为断言「模块只能有一个 [Rule] 段」，且 General 键不得回归。
- 各规则 review_date 仍为 2026-12-01 真实核验日。

## 1.0.2 改了什么（已回退）

- 曾为全部 79 条规则生成 skip-proxy 与 always-real-ip，用于缓解「提示检测到代理/VPN」。
- 实测与社区反馈表明该做法对 utun 级检测无效，1.0.3 已移除。

## 1.0.1 修正了什么

- 修正 1.0.0 过度收窄造成的遗漏：中信官网明确使用 bank.ecitic.com 与 creditcard.ecitic.com 下的网银、信用卡入口。
- 从建行官网引用补回 ccb.com.cn；从招行官网引用补回 cmbimg.cn。不再因为 www 主机失败而忽略有效业务子域。
- 补入平安官网直接引用的 7 个银行业务主机，按用途选择 DOMAIN 精确匹配或银行专属子域的 DOMAIN-SUFFIX 匹配，不放行集团根域。
- alipayobjects.com 更正为蚂蚁/支付宝生态共享资源域名。Ant Design 官方文档也在使用它，不能称为仅供支付宝使用。
- 修正支付模块的更新说明：替换旧支付附加模块，可与银行主模块共存。
- 校验不再依赖可被 Python -O 禁用的 assert。增加注入、错误引用、过宽范围和匹配边界检查。
- 变更统计、排除清单、SHA256SUMS 与 ZIP 统一由生成程序维护。

## 匹配范围

DOMAIN 只匹配该主机；DOMAIN-SUFFIX 匹配根域和其子域。
平安的 b.pingan.com、b.pingan.com.cn、c.pingan.com、c.pingan.com.cn、bank-static.pingan.com.cn 使用精确匹配。
bank.pingan.com、bank.pingan.com.cn、creditcard.pingan.com 为银行业务子域后缀匹配。
没有收录 pingan.com、pingan.com.cn、ecitic.com 集团根域，也未收录集团官网中的保险、证券、期货链接。

原清单 126 条中保留 70 个同名条目；其余 56 个根域排除、暂缓或改为业务子域收录。
另有 14 个新增条目，合计银行 79 条、支付 5 条。“未整域收录”不等于该域所有子域都被排除，也不等于其无效。

可选支付模块包括支付宝、财付通、京东支付和 alipayobjects.com。
启用后影响匹配域名全部子域及其他网站引用的相关资源，不能只按来源 App 区分。

## 机制与限制

两个模块都只包含 [Rule] 段，为 DOMAIN / DOMAIN-SUFFIX + DIRECT。
不修改 DNS、MITM、证书、脚本、重写或 IP 规则，也不改动 [General]。
使用 Surge iOS 与 Mac 共用的基础语法，省略平台限定；尚未在客户端实际导入验证。

**本模块不解决「App 提示检测到 VPN」。** 这不是配置写错了，是机制上做不到：

1. Surge iOS 必须创建 utun 虚拟网卡才能接管流量，所有 App 都能读到这张网卡。任何规则都改不了这一点。
2. `skip-proxy` 在 iOS 上只是把请求改由 Surge VIF 处理，不隐藏网卡，因此对这类检测无效（1.0.2 试过，1.0.3 已回退）。
3. `always-real-ip` 只影响 DNS 是否返回假 IP，同样不隐藏网卡。
4. `hide-vpn-icon` 只隐藏状态栏图标，网卡依旧存在。

社区已验证无效的做法还包括：把 App 单独设为不走代理、把 App 装进 Shelter 等隔离空间。

实例：建行弹窗原文为「您正在使用vpn请注意安全防范谨防信息泄露是否继续使用手机银行服务」。
这是**告知性弹窗，可以点继续使用**，功能不受影响，不必关闭 Surge。

如确实需要无检测环境，只能临时关闭 Surge 或换用不创建 VPN 接口的方案。
证书固定（SSL Pinning）、设备与账号风控、地域限制、硬编码 IP 同样不在本模块能力范围内。

模块规则插在主配置普通规则之前，因此所列域名的广告或统计请求也可能先直连。
其他模块、DNS 预匹配拦截及主配置仍可能影响结果，以本机请求日志为准。
没有收录银行 IP 段、公共 CDN 或集团根域；没有默认追加 extended-matching。

## 本轮核验

保留上轮 126 个入口的一次可达性、标题和跳转观察，同时对中信、平安、建行、招行等官方 HTML 资源引用进行复核。
官网包含的链接不是自动全部直连：需要按银行业务筛选，并限定主机或业务子域。
完整辅助记录在 audit/；历史银联资产公告为 2022 年，未冒充当前全量接口核验。

首页、DNS、TLS、防爬、IPv6 或超时差异不能单独证明域名真假。
当前版本仍非银行 App API 全量清单，也不是法律权属认证或真实设备联网验证。

尝试了 Surge 官方在线解析服务；请求返回 HTTP 403，未获得解析通过结果。
audit/native-baseline-v1.0.0.json 保存的是修改前的失败基线请求，不是 1.0.1 校验通过凭据。
因此所有结果均明确保留 native_surge_validated=false、device_app_tested=false。
本地检查和回归测试只验证配置数据、生成格式、预期范围与文件一致性。

## 维护

编辑 domains.json，并为新增规则给出官方入口、页面引用或官方资产依据。不要因缺少某种后缀就自动补齐。

~~~sh
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 -O scripts/build.py --check
python3 scripts/build.py --package
~~~

运行测试后再生成，会同步更新审计统计、校验值和压缩包。
只读 --check 不改文件；--package 会重新生成并打包当前版本，旧版本 ZIP 不会被覆盖。
GitHub CI 会执行回归测试和只读校验，后续发布不需要第三方运行时依赖。

公开发布仓库为 weifanglbj/surge-bank-optimized；完整来源和维护文件随模块一并发布。
仓库提供远程模块安装链接；未额外配置定时更新任务。

## 来源与致谢

- 原模块思路与原清单：https://github.com/weifanglbj/surge-bank ，原模块署名 yoki
- Surge 模块语法：https://manual.nssurge.com/profile/module.html
- 域名匹配：https://manual.nssurge.com/rules/domain.html
- 在线验证说明：https://manual.nssurge.com/tools/profile-validation.html
- 银联历史资产公告：https://security.unionpay.com/notice/detail?id=361
- 银行官方页面引用和各条依据见 domains.json 与 audit/self-review-pages.json。

这是独立复核后的衍生成品，不代表原作者发布或银行官方配置。
