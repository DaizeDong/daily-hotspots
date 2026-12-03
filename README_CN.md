# daily-hotspots

<!-- generated:languages -->
[English](README.md) | **简体中文**
<!-- /generated:languages -->

面向产品开发者的每日商业机会雷达：采集来源证据，挑出有多方印证的机会并排好序，每天往 Discord 发一条头条消息，完整记录存进私有归档。

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v2.0.3](https://img.shields.io/badge/Version-v2.0.3-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v1](https://img.shields.io/badge/Config%20Schema-v1-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->

## 这是什么

daily-hotspots 是一个 Claude Code skill，每天的节奏、关注清单、跨天去重、打分、推送和私有归档都归它管。模型只负责提出候选和各维度的分数；确定性的 Python 先把同一件事的不同信号合并，再数独立来源，然后打分、和前几天的结果去重，格式不对的卡片直接拦下。排名卡至少要有两个独立来源；只有一个来源的线索只出现在标明身份的社区脉搏里。没有合格机会的那天就照实说，不拿别的凑数。设计理由见 [PHILOSOPHY.md](PHILOSOPHY.md)，每一步的规则写在对应的 [reference](skills/daily-hotspots/reference/) 文件里。

每天的消息分两列排名：🎯 需求机会在前，从抱怨、差评、招聘帖和小众论坛里挖出还没被满足的需求，每条都带痛点原话和证据链接；📈 供给热点在后。

它不做单一主题的调研（那种需求直接用 `market-intel`），不是交易信号，也不保证哪个机会一定成立。对选中卡片的深挖交给 `market-intel` 或 `small-cap-deepdive`。

在 Claude Code 里说“跑一下 daily-hotspots”“今天有什么前沿商业机会”或“daily opportunity”即可。

## 安装

<!-- generated:install -->
```text
/plugin install github:DaizeDong/daily-hotspots
```
<!-- /generated:install -->

另外还需要这几样：

- **一个私有伴生仓**，存放配置和每次运行的全部产出；没有它，写入会直接失败。先建一个空的私有仓库并克隆下来，再运行 `python skills/daily-hotspots/scripts/config_cli.py init --config-dir <clone>`。每项设置、默认值和配置步骤见 [CONFIG.md](CONFIG.md)，目录布局见 [storage.contract.json](storage.contract.json)，写入与中断恢复见 [DATA.md](DATA.md)。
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
