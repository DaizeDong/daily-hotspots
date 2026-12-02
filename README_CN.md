# daily-hotspots

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v2.0.0](https://img.shields.io/badge/Version-v2.0.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v1](https://img.shields.io/badge/Config%20Schema-v1-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->

[English](README.md) | [中文版](README_CN.md)

面向产品开发者的每日商业机会雷达：采集来源证据，挑出有独立来源印证的机会并排好序，每天往 Discord 发一条头条消息，完整记录留在私有仓库。

## 为什么这样设计

模型只负责提出候选和打分，收不收由确定性的 Python 说了算：先把同一件事的转载归并，再数独立来源，排名卡至少要两个。只有一个来源的线索放进标明“单源未验证”的社区脉搏。没有合格机会的那天就直说“今日无合格机会”，不凑数。理由和取舍见 [PHILOSOPHY.md](PHILOSOPHY.md)。

每天的消息分两列：🎯 需求机会在前，来自差评、招聘帖和小众论坛里的真实痛点，每条带原话和证据链接；📈 供给热点在后。

## 安装

在 Claude Code 里运行 `/plugin install github:DaizeDong/daily-hotspots`。还需要一个私有伴生仓存放配置和所有运行产出，以及几个兄弟 skill，具体步骤见 [README.md](README.md#install) 和 [CONFIG.md](CONFIG.md)。装好后说“跑一下 daily-hotspots”或“今天有什么前沿商业机会”即可。

## 文档

英文版 [README.md](README.md) 是权威版本。配置见 [CONFIG.md](CONFIG.md)，私有数据与中断恢复见 [DATA.md](DATA.md)，计划中的工作见 [ROADMAP.md](ROADMAP.md)。

## 致谢与引用

本仓库用 [skill-smith](https://github.com/DaizeDong/skill-smith)（MIT）构建，daily-hotspots 使用自己的 [LICENSE](LICENSE)。引用 daily-hotspots 请用 [CITATION.cff](CITATION.cff)（GitHub 上的 "Cite this repository"）。
