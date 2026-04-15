# Review Drill Platform

A hospital accreditation review rehearsal sandbox tool that helps medical affairs departments systematically prepare for reviews. Through clause library management, random drill extraction, progress tracking, and deadline alerts, it makes review preparation more standardized and visual.

## Features

### Clause Library Management
- Support CRUD operations for three-level hospital accreditation review clauses
- Built-in 80 simulated review clauses covering eight categories: medical quality, nursing management, infection control, drug management, equipment management, logistics safety, information systems, and personnel management
- Filter clauses by category, priority, and preparation status
- Customizable clause due dates and priority levels

### Random Drill Extraction
- **uniform**: Equal probability extraction for all clauses
- **random**: Pure random extraction
- **high_priority**: Prioritize high-priority clauses
- **category_weighted**: Reverse weighting by category preparation rate — categories with higher unprepared rates are more likely to be selected
- Support excluding prepared clauses to focus on weak areas
- Generate structured drill reports after each session

### Progress Tracking
- Real-time tracking of preparation progress by category
- Dual view: overall progress bar + category progress table
- Review countdown display (X days until review)
- Support marking clauses as prepared/unprepared

### Deadline Alerts
- Auto-detect overdue clauses
- Alert for clauses due within the next 7 days
- Sort reminders by urgency level

### Multi-format Export
- **Markdown**: Checklist style with checkboxes, can be used directly as a review self-checklist
- **CSV**: Table format for easy data analysis
- **JSON**: Complete data structure for integration with other systems
- Filter exports by preparation status (prepared/unprepared/all)

### Interactive Drill
- Display clauses one by one, prompt for [y=prepared / n=unprepared / s=skip / q=quit]
- Shortcut keys: r=redo previous, a=mark all as prepared and exit, p=show current progress
- Output drill summary on exit

## Quick Start

### Install Dependencies

```bash
# After cloning, enter the directory
cd review-drill-platform

# Install dependencies
pip install -r requirements.txt
```

### View Help

```bash
python -m src.cli.main --help
```

### Basic Usage Flow

```bash
# 1. View current preparation progress
python -m src.cli.main stats

# 2. List all clauses to understand distribution
python -m src.cli.main list

# 3. Randomly extract 5 clauses for drill (default strategy)
python -m src.cli.main drill --count 5

# 4. Enter interactive drill mode, check one by one
python -m src.cli.main interactive

# 5. Mark certain clauses as prepared
python -m src.cli.main prepare 1 2 3

# 6. Mark certain clauses as unprepared
python -m src.cli.main unprepare 5

# 7. Export unprepared clause checklist for reporting to supervisor/medical affairs
python -m src.cli.main export --format markdown --output checklist.md --filter unprepared
```

### Drill Examples

```bash
# Use category_weighted strategy (recommended: prioritize categories with high unprepared rate)
python -m src.cli.main drill --count 10 --strategy category_weighted

# Exclude prepared clauses, focus only on weak areas
python -m src.cli.main drill --count 5 --exclude-prepared

# Use high priority strategy
python -m src.cli.main drill --count 5 --strategy high_priority
```

### List Command Examples

```bash
# View clauses in a specific category
python -m src.cli.main list --category 医疗质量

# Show only unprepared clauses
python -m src.cli.main list --unprepared

# Sort by priority
python -m src.cli.main list --priority high
```

## Command Reference

### Global Options

| Option | Description |
|--------|-------------|
| `--data-path PATH` | Specify data directory path (default data/) |
| `--verbose` | Show detailed logs |
| `--version` | Show version number |
| `--info` | Show system information |

### Subcommands

| Command | Description | Common Options |
|---------|-------------|----------------|
| `stats` | Show overall progress and category statistics | `--verbose` for details |
| `list` | List clauses | `--category`, `--prepared`, `--unprepared`, `--priority` |
| `drill` | Randomly extract clauses for drill | `--count N`, `--strategy`, `--exclude-prepared` |
| `interactive` | Interactive drill mode | `--count N`, `--strategy` |
| `export` | Export checklist | `--format [markdown\|csv\|json]`, `--output FILE`, `--filter` |
| `prepare` | Mark clauses as prepared | clause_id... (multiple supported) |
| `unprepare` | Mark clauses as unprepared | clause_id... (multiple supported) |

### drill --strategy Options

| Strategy | Description |
|----------|-------------|
| `uniform` | Equal probability for all clauses (default) |
| `random` | Pure random |
| `high_priority` | Prioritize high-priority clauses |
| `category_weighted` | Reverse weighted by unprepared rate |

## Configuration

Configure review information in `data/config.yaml`:

```yaml
review:
  name: "三级医院评审"
  date: "2026-06-01"  # Review date, used for countdown

defaults:
  extraction_strategy: "category_weighted"  # Default extraction strategy
  drill_count: 5                             # Default extraction count
  warning_days: 7                             # How many days in advance to warn

display:
  show_emoji: true    # Whether to show emoji status icons
  color_theme: default # Color theme
```

## Project Structure

```
review-drill-platform/
├── src/                  # Core business modules
│   ├── __init__.py
│   ├── models.py         # ClauseItem, ClauseDatabase data models
│   ├── loader.py         # JSON clause loader
│   ├── engine.py         # ExtractionEngine, ProgressTracker, DeadlineWatcher
│   ├── formatters.py     # RichProgressBar, MarkdownExporter, CSVExporter
│   ├── storage.py       # JSONFileStorage progress persistence
│   ├── config.py        # Configuration loader
│   └── cli/              # CLI entry module
│       ├── __init__.py
│       ├── main.py       # Main entry using click
│       └── commands.py   # CLI subcommand implementations
├── data/                 # Data directory
│   ├── sample_clauses.json   # 80 simulated review clauses
│   ├── progress.json         # Progress data (auto-generated)
│   ├── drill_history.json    # Drill history records
│   └── config.yaml           # Configuration file
├── templates/            # Export templates
├── tests/                # Unit tests
├── requirements.txt      # Python dependencies
├── pyproject.toml        # Project configuration
└── README.md
```

## Data Files

| File | Description |
|------|-------------|
| `sample_clauses.json` | Review clause library, 80 simulated data entries |
| `progress.json` | Progress status (prepared/unprepared), maintained by CLI |
| `drill_history.json` | Drill history records |
| `config.yaml` | Review name, date, default strategy and other configurations |

## Typical Usage Scenarios

### Scenario 1: 30-day Pre-review Bootcamp

**Background**: Medical affairs department notified of accreditation review on June 1st, 30 days away.

**Goal**: Complete daily preparation tasks before end of work, leaving no blind spots.

```bash
# Step 1: Check current preparation progress
python -m src.cli.main stats

# Step 2: Set the review date (one-time config, countdown runs automatically)
# Edit data/config.yaml, set review.date: "2026-06-01"

# Step 3: Extract 8 clauses daily for drill
python -m src.cli.main drill --count 8 --strategy category_weighted

# Step 4: Enter interactive mode, verify one by one
python -m src.cli.main interactive --count 8

# Step 5: Find clauses not yet prepared, record issues
python -m src.cli.main list --unprepared --category 医疗质量

# Step 6: After completing daily tasks, export current progress backup
python -m src.cli.main export --format json --output backup_$(date +%Y%m%d).json
```

**Effect**: After 30 days, all clauses drilled at least twice, progress visualized, responsibilities clear.

---

### Scenario 2: Weekly Department Meeting Report

**Background**: Every Monday department meeting, director needs to understand review preparation progress.

**Goal**: Explain in 3 minutes what was done this week, what remains, and next week's focus.

```bash
# Pre-meeting: Generate a clear progress report
python -m src.cli.main stats --verbose

# Export unprepared clause checklist, send to responsible persons for follow-up
python -m src.cli.main export --format markdown --output 本周待办清单.md --filter unprepared

# Check deadline alerts, remind about clauses coming due
python -m src.cli.main drill --count 3 --strategy high_priority --exclude-prepared

# If some clauses are ready, batch mark them
python -m src.cli.main prepare 12 15 23 31
```

**Effect**: Report materials generated in one click, no manual data sorting needed. Director sees visualized charts instead of Excel.

---

### Scenario 3: Export After Drill for Superior Reporting

**Background**: A department completed 3 days of specialized rectification, needs to submit a rectification report to medical affairs.

**Goal**: Export standardized, traceable checklist for archiving and superior review.

```bash
# Export prepared clause checklist (proof of completion)
python -m src.cli.main export --format markdown --output 科室整改完成报告.md --filter prepared

# Export unprepared clause checklist (rectification plan)
python -m src.cli.main export --format markdown --output整改计划.md --filter unprepared

# Check drill history to see frequency of clause selection (high-frequency clauses = priority fix)
python -m src.cli.main drill --history

# Export CSV for data analysis
python -m src.cli.main export --format csv --output条款台账.csv --filter all
```

**Effect**: Exported Markdown checklist includes timestamp and statistical summary, can be used directly as attachment for archiving, reducing paperwork load.

---

### Scenario 4: Quick Start for New Users

**Background**: New medical affairs staff using for the first time, need to understand all features within 5 minutes.

**Goal**: Experience the complete flow in one command to build intuitive understanding.

```bash
# 1. View help to understand all commands
python -m src.cli.main --help

# 2. View system info to understand current configuration
python -m src.cli.main --info

# 3. View current overall progress
python -m src.cli.main stats

# 4. List all clauses (browse by category)
python -m src.cli.main list

# 5. Randomly extract 3 clauses to experience the drill flow
python -m src.cli.main drill --count 3

# 6. Experience interactive drill (confirm/skip/redo)
python -m src.cli.main interactive --count 3
```

**Effect**: From zero to上手 (operational) in 5 minutes. User can confidently use for actual review preparation afterward.

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
