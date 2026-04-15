# 评审演练台

等级评审材料准备沙盘工具，帮助医务科在评审前系统性备战。通过条款库管理、随机抽取演练、进度追踪和到期预警等功能，使评审准备工作更加规范化、可视化。

## 功能特性

### 条款库管理
- 支持三级医院评审条款的增删改查
- 内置 80 条模拟评审条款，覆盖医疗质量、护理管理、院感控制、药品管理、设备管理、后勤安全、信息系统、人员管理八大类别
- 支持按分类、优先级、准备状态筛选条款
- 自定义条款到期日和优先级

### 随机抽取演练
- **uniform（均匀）**：所有条款等概率抽取
- **random（纯随机）**：完全随机抽取
- **high_priority（高优先级）**：优先抽取高优先级条款
- **category_weighted（分类加权）**：按各类别准备率反向加权，未备率越高的类别越容易被抽到
- 支持排除已准备条款专注薄弱环节
- drill 结束后生成结构化演练报告

### 进度追踪
- 实时追踪各分类准备进度
- 总体进度条 + 分类进度表双视图
- 评审倒计时显示（距离评审还有 X 天）
- 支持标记条款为已准备/未准备

### 到期预警
- 自动检测已到期条款
- 预警未来 7 天内即将到期的条款
- 按紧急程度排序提醒

### 多格式导出
- **Markdown**：带 checkbox 样式清单，可直接作为评审自查清单使用
- **CSV**：表格形式便于数据分析
- **JSON**：完整数据结构，便于与其他系统对接
- 支持按准备状态筛选导出（已备/未备/全部）

### 交互式演练
- 逐条展示条款，提示输入 [y=已备 / n=未备 / s=跳过 / q=退出]
- 支持快捷键：r=重做上一条、a=全部标记已备并退出、p=显示当前进度
- 退出时输出本次演练总结

## 快速开始

### 安装依赖

```bash
# 克隆项目后进入目录
cd review-drill-platform

# 安装依赖
pip install -r requirements.txt
```

### 查看帮助

```bash
python -m src.cli.main --help
```

### 基本使用流程

```bash
# 1. 查看当前准备进度
python -m src.cli.main stats

# 2. 列出所有条款，了解条款分布
python -m src.cli.main list

# 3. 随机抽取5条进行演练（默认策略）
python -m src.cli.main drill --count 5

# 4. 进入交互式演练模式，逐条检查
python -m src.cli.main interactive

# 5. 标记某条款为已准备
python -m src.cli.main prepare 1 2 3

# 6. 标记某条款为未准备
python -m src.cli.main unprepare 5

# 7. 导出未准备的条款清单，交科长/医务科汇报
python -m src.cli.main export --format markdown --output checklist.md --filter unprepared
```

### drill 演练示例

```bash
# 使用 category_weighted 策略（推荐：未备率高的类别优先抽）
python -m src.cli.main drill --count 10 --strategy category_weighted

# 排除已准备条款，只练薄弱环节
python -m src.cli.main drill --count 5 --exclude-prepared

# 使用高优先级策略
python -m src.cli.main drill --count 5 --strategy high_priority
```

### list 列表命令示例

```bash
# 查看特定分类的条款
python -m src.cli.main list --category 医疗质量

# 只看未准备的条款
python -m src.cli.main list --unprepared

# 按优先级排序
python -m src.cli.main list --priority high
```

## 命令参考

### 全局选项

| 选项 | 说明 |
|------|------|
| `--data-path PATH` | 指定数据目录路径（默认 data/） |
| `--verbose` | 显示详细日志 |
| `--version` | 显示版本号 |
| `--info` | 显示系统信息 |

### 子命令

| 命令 | 说明 | 常用选项 |
|------|------|----------|
| `stats` | 显示总体进度和分类统计 | `--verbose` 查看详细 |
| `list` | 列出条款列表 | `--category`, `--prepared`, `--unprepared`, `--priority` |
| `drill` | 随机抽取条款演练 | `--count N`, `--strategy`, `--exclude-prepared` |
| `interactive` | 交互式演练模式 | `--count N`, `--strategy` |
| `export` | 导出清单 | `--format [markdown\|csv\|json]`, `--output FILE`, `--filter` |
| `prepare` | 标记条款为已准备 | clause_id...（支持多个） |
| `unprepare` | 标记条款为未准备 | clause_id...（支持多个） |

### drill --strategy 可选值

| 策略 | 说明 |
|------|------|
| `uniform` | 所有条款等概率（默认） |
| `random` | 完全随机 |
| `high_priority` | 优先抽取高优先级条款 |
| `category_weighted` | 按未备率反向加权抽取 |

## 配置说明

在 `data/config.yaml` 中配置评审信息：

```yaml
review:
  name: "三级医院评审"
  date: "2026-06-01"  # 评审日期，用于倒计时

defaults:
  extraction_strategy: "category_weighted"  # 默认抽取策略
  drill_count: 5                             # 默认抽取数量
  warning_days: 7                             # 提前多少天预警

display:
  show_emoji: true    # 是否显示 emoji 状态图标
  color_theme: default # 颜色主题
```

## 项目结构

```
review-drill-platform/
├── src/                  # 核心业务模块
│   ├── __init__.py
│   ├── models.py         # ClauseItem, ClauseDatabase 数据模型
│   ├── loader.py         # JSON 条款加载器
│   ├── engine.py         # ExtractionEngine, ProgressTracker, DeadlineWatcher
│   ├── formatters.py     # RichProgressBar, MarkdownExporter, CSVExporter
│   ├── storage.py       # JSONFileStorage 进度持久化
│   ├── config.py        # 配置加载器
│   └── cli/              # CLI 入口模块
│       ├── __init__.py
│       ├── main.py       # 主入口，用 click 实现
│       └── commands.py   # CLI 子命令实现
├── data/                 # 数据目录
│   ├── sample_clauses.json   # 80条模拟评审条款
│   ├── progress.json         # 进度数据（自动生成）
│   ├── drill_history.json    # 演练历史记录
│   └── config.yaml           # 配置文件
├── templates/            # 导出模板
├── tests/                # 单元测试
├── requirements.txt      # Python 依赖
├── pyproject.toml        # 项目配置
└── README.md
```

## 数据文件说明

| 文件 | 说明 |
|------|------|
| `sample_clauses.json` | 评审条款库，80条模拟数据 |
| `progress.json` | 进度状态（已备/未备），CLI 自动维护 |
| `drill_history.json` | 演练历史记录 |
| `config.yaml` | 评审名称、日期、默认策略等配置 |

## 典型使用场景

### 场景一：评审前30天备战

**背景**：医务科接到通知，6月1日进行等级评审，倒计时30天。

**目标**：每天下班前完成当天备战任务，不留死角。

```bash
# 第1步：确认当前准备进度，心中有数
python -m src.cli.main stats

# 第2步：先设置评审日期（一次性配置，后续自动倒计时）
# 编辑 data/config.yaml，设置 review.date: "2026-06-01"

# 第3步：每天抽取8条条款进行演练
python -m src.cli.main drill --count 8 --strategy category_weighted

# 第4步：进入交互模式，逐条核实
python -m src.cli.main interactive --count 8

# 第5步：发现准备不足的条款，记录问题
python -m src.cli.main list --unprepared --category 医疗质量

# 第6步：完成当天任务后，导出当前进度备份
python -m src.cli.main export --format json --output backup_$(date +%Y%m%d).json
```

**效果**：30天后，所有条款至少演练过2遍，进度可视化，责任清晰。

---

### 场景二：每周科务会汇报

**背景**：每周一科务会，科主任需要了解评审准备进展。

**目标**：用3分钟讲清楚本周干了什么、还差什么、下周重点。

```bash
# 会前准备：生成一份清晰的进度报告
python -m src.cli.main stats --verbose

# 导出未准备条款清单，会后发给相关责任人整改
python -m src.cli.main export --format markdown --output本周待办清单.md --filter unprepared

# 查看到期预警，提醒即将到期的条款
python -m src.cli.main drill --count 3 --strategy high_priority --exclude-prepared

# 若有条款已准备完毕，批量标记
python -m src.cli.main prepare 12 15 23 31
```

**效果**：汇报材料一键生成，无需手动整理数据，主任看到的是可视化图表而非Excel。

---

### 场景三：演练后导出给上级汇报

**背景**：某科室完成了为期3天的专项整改，需要向医务科提交整改报告。

**目标**：导出格式规范、可追溯的清单，便于存档和上级查阅。

```bash
# 导出已准备条款清单（证明已完成）
python -m src.cli.main export --format markdown --output科室整改完成报告.md --filter prepared

# 导出未准备条款清单（说明整改计划）
python -m src.cli.main export --format markdown --output整改计划.md --filter unprepared

# 查看演练历史，了解条款被抽中次数（高频条款优先整改）
python -m src.cli.main drill --history

# 导出CSV用于数据分析
python -m src.cli.main export --format csv --output条款台账.csv --filter all
```

**效果**：导出的Markdown清单带有时间戳和统计摘要，可直接作为附件存档，减轻文书工作量。

---

### 场景四：新手快速上手

**背景**：新来的医务科干事第一次使用，需要在5分钟内了解全部功能。

**目标**：通过一条命令体验完整流程，建立直观认知。

```bash
# 1. 看帮助，了解所有命令
python -m src.cli.main --help

# 2. 查看系统信息，了解当前配置
python -m src.cli.main --info

# 3. 查看当前总体进度
python -m src.cli.main stats

# 4. 列出所有条款（分类浏览）
python -m src.cli.main list

# 5. 随机抽3条感受一下演练流程
python -m src.cli.main drill --count 3

# 6. 体验交互式演练（确认/跳过/重做）
python -m src.cli.main interactive --count 3
```

**效果**：5分钟完成从零到上手，后续可以自信地用于实际评审准备。

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
