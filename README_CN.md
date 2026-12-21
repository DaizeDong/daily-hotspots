# daily-hotspots

<!-- generated:languages -->
[English](README.md) | **简体中文**
<!-- /generated:languages -->

这个 Claude Code 技能每天把商业机会简报发到 Discord，供做产品的人挑选值得跟进的线索。

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v3.1.0](https://img.shields.io/badge/Version-v3.1.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v2](https://img.shields.io/badge/Config%20Schema-v2-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->

简报先列用户需求，再列供给动向。需求线索来自用户评论、招聘帖和论坛。每条上榜线索都附有证据链接，至少能追溯到两个独立来源。技能会对照往期简报去重，把全文存进私有仓库。只有一个来源的社区线索可以单列，不参与排名。当天没有线索上榜，简报会写明。

## 同类项目

<!-- generated:comparison -->
| 项目 | 关注什么 | 你会收到什么 |
|---|---|---|
| **[daily-hotspots](skills/daily-hotspots/SKILL.md)** | 有独立来源相互印证的用户需求和供给动向 | 每天一条 Discord 简报，按分数排序，附来源链接，全文存入私有仓库 |
| [business-idea-finder](https://github.com/allexp1/business-idea-finder-AI-skill#readme) | 从用户自己想出的替代办法里找商机，再看哪些适合创业者的专长、人脉和资源 | 一页看完入选和淘汰的点子，每个入选点子都附一个能尽快验证它的办法 |
| [tech-news-digest](https://github.com/draco-agent/tech-news-digest#readme) | 从 RSS、GitHub、Reddit 等来源收集科技新闻，再按主题归类 | OpenClaw 定时发送科技摘要，可发到 Discord 或邮箱，也可输出 PDF |
| [trend-digest](https://github.com/everyinfra/trend-digest#readme) | 热门仓库、新上线的产品、Reddit 帖子和新闻 | GitHub Actions 每天把摘要发到聊天频道，往期内容可在 GitHub Pages 上浏览 |

资料核对日期为 2026-12-06，项目链接指向各自的说明。

- 用三条合成记录试跑采集流程，技能保留了一条模拟的 USAspending 合同记录，另外两条记录因链接域名与来源不符被过滤。 (2026-12-06, [证据](skills/daily-hotspots/reference/examples/synthetic-collection-example.md))
<!-- /generated:comparison -->

## 安装

在 Claude Code 会话里运行下面的插件安装命令，需要 2.1.275 或更高版本。要生成简报，还需配好下文列出的私有仓库和依赖。

<!-- generated:install -->
```text
/plugin install daily-hotspots --marketplace DaizeDong/daily-hotspots
```

```bash
npx skills add DaizeDong/daily-hotspots
```
<!-- /generated:install -->

另外还需要这几样：

- **一个私有伴生仓**，存放配置和每次运行的全部产出；没有它，写入会直接失败。先建一个空的私有仓库并克隆下来，再运行 `python skills/daily-hotspots/scripts/config_cli.py init --config-dir <clone>`。每项设置、默认值和配置步骤见 [CONFIG.md](CONFIG.md)，目录树见 [layout.json](layout.json)（每个文件一个带说明的节点），写入与中断恢复见 [DATA.md](DATA.md)。
- **Python 依赖**：`pip install -r requirements.txt`（jsonschema），以及运行时解析器 `pip install -e "$(git config --get fleet.guards)"`。
- **兄弟 skill**，从各自的仓库安装，再链接到你的 skills 目录下（默认 `~/.claude/skills`）。体检脚本会检查它们能不能找到，但不负责安装。

| Skill | 要链接的目录 | 在这里的作用 |
|---|---|---|
| market-intel | `skills/market-intel` | 承接深挖；X 和中文信息流的来源定义也放在它那里 |
| schedule-reminder | `skills/schedule-reminder` | 跨天去重账本和摘要条目 |
| self-evolve | 仓库根目录 | 每周产出复盘用的方法 |
| small-cap-deepdive | 仓库根目录 | 金融科技与加密赛道的深挖 |

计划任务可选。任务声明在 [automation/tasks.json](automation/tasks.json)，用 background-task-core 的 `install-skill` 安装，详见 [cron-setup.md](skills/daily-hotspots/reference/cron-setup.md)。

## 局限

- 运行时的账号名单初始为空，覆盖面取决于你审核并加进去的账号和来源。
- 来源的可用性会变。[采集说明](skills/daily-hotspots/reference/collect.md) 里记着带日期的探测结果，依赖之前先重新确认能不能访问。
- 每周产出复盘在攒够 7 天历史之前只出报告，归档读不出来的时候也一样。赛道多臂老虎机默认关闭。
- 发出去的头条会做一次有边界的结构化 PII 清理；来源内容在采集时不做脱敏。
- 中断恢复依赖保留下来的回执和推送声明。光有摘要文件证明不了已经送达，推送结果不确定时也绝不会自动重发。

## 文档

<!-- generated:docs -->
- [CONFIG.md](CONFIG.md)（英文）
- [DATA.md](DATA.md)（英文）
- [PHILOSOPHY.md](PHILOSOPHY.md)（英文）
- [ROADMAP.md](ROADMAP.md)（英文）
<!-- /generated:docs -->

## 致谢与引用

本仓库用 [skill-smith](https://github.com/DaizeDong/skill-smith)（MIT）构建，daily-hotspots 使用自己的 [LICENSE](LICENSE)。引用 daily-hotspots 请用 [CITATION.cff](CITATION.cff)（GitHub 上的 "Cite this repository"）。

## 许可

MIT 许可，见 [LICENSE](LICENSE)。

通过 `sources.x.provider` 选择官方 X API 或 Apify。启动器从凭据库注入所选服务的令牌。

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v3.2.0](https://img.shields.io/badge/Version-v3.2.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v3](https://img.shields.io/badge/Config%20Schema-v3-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->
