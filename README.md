<div align="center">

<a href="https://github.com/Carm1ne6/hedge-fund-leaked">
  <img alt="hedge-fund-leaked: a hedge fund desk your AI runs. 10 skills for Claude Code and Grok Bot" src="assets/banner.png" width="100%">
</a>

<br/>

[![Stars](https://img.shields.io/github/stars/Carm1ne6/hedge-fund-leaked?style=flat-square&logo=github&color=e5322d)](https://github.com/Carm1ne6/hedge-fund-leaked/stargazers)
![Skills](https://img.shields.io/badge/skills-10-e5322d?style=flat-square)
![Firms](https://img.shields.io/badge/firms-9-1f2328?style=flat-square)
![Claude Code](https://img.shields.io/badge/Claude_Code-plugin-d97757?style=flat-square&logo=claude&logoColor=white)
![Grok Bot](https://img.shields.io/badge/Grok_Bot-1_message-000000?style=flat-square)
![Mode](https://img.shields.io/badge/mode-paper_first-1a7f37?style=flat-square)
[![License](https://img.shields.io/badge/license-MIT-1f2328?style=flat-square)](LICENSE)

[![Follow @carm1nee](https://img.shields.io/badge/Follow-@carm1nee-000000?style=for-the-badge&logo=x&logoColor=white)](https://x.com/intent/follow?screen_name=carm1nee)

</div>

---

## 🤐 What is this?

**A hedge fund desk your AI runs.** 10 skills for Claude Code and Grok Bot. Seven desks run on code the firm itself put on GitHub, and each one quotes the firm's own words.

- 🏦 **Jane Street, Goldman Sachs, BlackRock, Point72, Man Group, Microsoft & Google:** their own repos, wired into skills your agent runs tonight
- ⚡ **Citadel Securities:** FastFill and SmartProvide, the two algorithms the SEC described in its $22.6M order, rebuilt rule by rule
- 🎯 **Optiver:** the volatility model that placed 7th in Optiver's $100K contest, turned into a market maker
- 🧠 **One head of desk** runs all nine in order, kills what fails and sends you one brief at 07:00

An idea needs data, a test on years it never saw, a price and a size before it reaches your paper account. And before any new strategy goes to paper, Jane Street's own tutor skill quizzes **you** until you can explain it.

## ⚡ Install

**Claude Code**, two commands:

```text
/plugin marketplace add Carm1ne6/hedge-fund-leaked
/plugin install hedge-fund-skills@hedge-fund-skills
```

Then just say `run the desk`. Each skill also works by name, for example `/hedge-fund-skills:goldman-risk-report`.

**Grok Bot**, one message:

```text
Clone https://github.com/Carm1ne6/hedge-fund-leaked into /workspace.
Read skills/head-of-desk/SKILL.md and run the desk from it.
Ask me for my limits first. Paper only.
```

**One desk only:** copy its folder from [`skills/`](skills) into `~/.claude/skills/`.

---

## 🏦 The desk

| # | Skill | Runs on | ⭐ | In their own words |
|:-:|---|---|--:|---|
| 1 | <img src="assets/logos/janestreet.png" width="18"> **[jane-street-gate](skills/jane-street-gate/SKILL.md)** | [janestreet/agent_skills](https://github.com/janestreet/agent_skills) | 18.2K | *"These skills are exported from our internal repository, where we use them day to day"* |
| 2 | <img src="assets/logos/citadel.png" width="18"> **[citadel-fastfill](skills/citadel-fastfill/SKILL.md)** | [Carm1ne6/citadel-fastfill](https://github.com/Carm1ne6/citadel-fastfill) | 102 | SEC Release 33-10280: Citadel Securities used *"algorithmic strategies"* to handle orders |
| 3 | <img src="assets/logos/goldmansachs.png" width="18"> **[goldman-risk-report](skills/goldman-risk-report/SKILL.md)** | [goldmansachs/gs-quant](https://github.com/goldmansachs/gs-quant) | 14.7K | *"It is created and maintained by quantitative developers (quants) at Goldman Sachs"* |
| 4 | <img src="assets/logos/blackrock.png" width="18"> **[blackrock-tuner](skills/blackrock-tuner/SKILL.md)** | [blackrock/HOLA](https://github.com/blackrock/HOLA) | 56 | *"A Python library for black-box optimization, backed by a Rust engine for speed"* |
| 5 | <img src="assets/logos/point72.png" width="18"> **[point72-streams](skills/point72-streams/SKILL.md)** | [Point72/csp](https://github.com/Point72/csp) | 498 | *"csp was developed at Point72 by the High Frequency Algo team"* |
| 6 | <img src="assets/logos/man-group.png" width="18"> **[man-group-tick-store](skills/man-group-tick-store/SKILL.md)** | [man-group/ArcticDB](https://github.com/man-group/ArcticDB) + [dtale](https://github.com/man-group/dtale) | 2.9K | dtale: *"D-Tale has been under active development at Man Numeric since 2019"* |
| 7 | <img src="assets/logos/microsoft.png" width="18"> **[microsoft-alpha-factory](skills/microsoft-alpha-factory/SKILL.md)** | [microsoft/qlib](https://github.com/microsoft/qlib) | 51.0K | *"Qlib is an open-source, AI-oriented quantitative investment platform"* |
| 8 | <img src="assets/logos/google.png" width="18"> **[google-forecast](skills/google-forecast/SKILL.md)** | [google-research/timesfm](https://github.com/google-research/timesfm) | 36.1K | *"a pretrained time-series foundation model developed by Google Research for time-series forecasting"* |
| 9 | <img src="assets/logos/optiver.png" width="18"> **[market-maker](skills/market-maker/SKILL.md)** | [nkaz001/hftbacktest](https://github.com/nkaz001/hftbacktest) | 5.2K | [orvp](https://github.com/michaelpoluektov/orvp): *"7th place submission for Optiver Realized Volatility Prediction competition on Kaggle"* |
| 10 | 🧠 **[head-of-desk](skills/head-of-desk/SKILL.md)** | all of the above | | runs the nine desks in order and sends one brief |

<sub>Stars read from GitHub on December 10, 2026.</sub>

## 🔁 How a night runs

```text
22:00  man-group-tick-store      new candles into ArcticDB, every version kept
22:30  point72-streams           5 exchanges, gaps that survive fees on both sides
23:00  microsoft-alpha-factory   new factors on qlib, only test-year winners stay
00:00  google-forecast           30-day bands, graded against a naive forecast
01:00  blackrock-tuner           300 trials on 70% of history, one shot at the locked 30%
02:00  market-maker              GLFT quotes replayed tick by tick, queue and fees included
03:00  citadel-fastfill          where the slow public quote lagged the fast feeds
05:00  goldman-risk-report       volatility, drawdown, correlation and RSI flags
06:30  jane-street-gate          you get quizzed before a new strategy goes to paper
07:00  head-of-desk              one brief: killed · cleared · paper orders · P&L · risk left
```

Every idea moves **data → research → tuning → risk → gate → paper**. No desk grades its own work, the stricter answer wins, and a missing price, a failed test or a stale signal kills the idea. A night with zero trades is a good night if nothing passed.

## 💬 Ask in plain words

```text
Run the desk on BTC, ETH, NVDA and SPY with a $10K paper account.
```

```text
Which of my tickers is flashing a risk flag today?
```

```text
Tune my EMA crossover without fooling myself.
```

```text
Quote BTC like a market maker and replay last night tick by tick.
```

```text
Quiz me on this strategy before it goes to paper.
```

## 🛡️ House rules

- **Paper first, always.** No live order before 100 paper trades and you typing `GO LIVE`.
- **0.5% risk per trade, 2% max loss a day, no leverage**, unless your limits are stricter. Hit a limit and the desk locks until you type `RESTART`.
- **Keys** live in your agent's secret store, never in a file, a chat or a log. A key that can withdraw is never accepted.

## 📂 Inside

```text
hedge-fund-leaked/
├── .claude-plugin/marketplace.json   one-command install in Claude Code
└── skills/
    ├── head-of-desk/SKILL.md
    ├── jane-street-gate/SKILL.md
    ├── citadel-fastfill/SKILL.md
    ├── goldman-risk-report/SKILL.md
    ├── blackrock-tuner/SKILL.md
    ├── point72-streams/SKILL.md
    ├── man-group-tick-store/SKILL.md
    ├── microsoft-alpha-factory/SKILL.md
    ├── google-forecast/SKILL.md
    └── market-maker/SKILL.md
```

Every skill names the repos it runs on, links them, and quotes the line where the firm says it built them. This repo ships the skills (MIT); each repo they run keeps its own license.

---

## ⭐ Support

If this helped you, **star the repo** so others can find it, and **[follow @carm1nee on 𝕏](https://x.com/intent/follow?screen_name=carm1nee)**.

<div align="center"><sub>Made by <a href="https://x.com/carm1nee">@carm1nee</a> · MIT</sub></div>
