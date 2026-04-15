"""评审演练台 CLI 主入口"""
import click
from pathlib import Path
from src.loader import load_clauses_from_json
from src.storage import JSONFileStorage
from src.engine import ExtractionEngine, ProgressTracker, DeadlineWatcher
from src.formatters import RichProgressBar, MarkdownExporter, CSVExporter
from src.config import load_config, ConfigLoader


# 全局选项
DATA_PATH = Path(__file__).parent.parent.parent / "data" / "sample_clauses.json"
STORAGE_PATH = Path(__file__).parent.parent.parent / "data" / "progress.json"
VERBOSE = False

# 全局配置
CONFIG: dict = {}


@click.group(invoke_without_command=True)
@click.option(
    "--data-path",
    type=click.Path(exists=True),
    default=None,
    help="条款数据 JSON 文件路径（默认: data/sample_clauses.json）",
)
@click.option("-v", "--verbose", is_flag=True, help="显示详细日志（调试用）")
@click.option("--version", is_flag=True, help="显示版本信息")
@click.option("--info", is_flag=True, help="显示系统信息和依赖版本")
@click.pass_context
def cli(ctx, data_path, verbose, version, info):
    """评审演练台 - 等级评审材料准备沙盘工具

    帮助医务科、质控科在等级评审前系统性备战。支持：

    \b
    • 条款库管理：按类别、优先级筛选条款
    • 随机抽取演练：多种策略抽取条款进行模拟检查
    • 进度追踪：实时掌握各科室/类别准备进度
    • 到期预警：提醒即将到期的条款
    • 自查清单导出：生成 Markdown/CSV 格式的自查报告

    \b
    典型使用场景：
    • 评审前30天：每周使用 drill 抽取10条进行演练
    • 日常备战：使用 stats 查看各科室进度
    • 汇报准备：使用 export 导出清单给科长/院领导

    \b
    使用示例：
      review-drill stats                    # 查看总体进度
      review-drill drill -n 10              # 抽取10条进行演练
      review-drill list --unprepared        # 查看未准备条款
      review-drill export -f markdown -o report.md  # 导出自查清单
    """
    ctx.ensure_object(dict)
    ctx.obj["data_path"] = Path(data_path) if data_path else DATA_PATH
    ctx.obj["verbose"] = verbose

    # 加载配置
    try:
        config_loader = ConfigLoader(Path(__file__).parent.parent.parent / "data" / "config.yaml")
        app_config = config_loader.load()
        CONFIG["review_name"] = app_config.review_name
        CONFIG["review_date"] = app_config.review_date
        CONFIG["default_strategy"] = app_config.default_strategy
        CONFIG["default_count"] = app_config.default_count
        CONFIG["category_weights"] = app_config.category_weights.weights
        CONFIG["colors"] = {
            "prepared": app_config.colors.prepared,
            "unprepared": app_config.colors.unprepared,
            "overdue": app_config.colors.overdue,
            "highlight": app_config.colors.highlight,
        }
        CONFIG["display"] = {
            "show_ascii_art": app_config.display.show_ascii_art,
            "show_emoji": app_config.display.show_emoji,
        }
    except Exception:
        # 配置加载失败时使用默认值
        CONFIG["review_name"] = "三级医院等级评审"
        CONFIG["review_date"] = None
        CONFIG["default_strategy"] = "uniform"
        CONFIG["default_count"] = 5
        CONFIG["category_weights"] = {}
        CONFIG["colors"] = {"prepared": "green", "unprepared": "red", "overdue": "yellow", "highlight": "cyan"}
        CONFIG["display"] = {"show_ascii_art": True, "show_emoji": True}

    # 设置全局 verbose 标志
    from src.cli import commands
    from src.engine import ReviewCountdown
    commands.VERBOSE = verbose
    commands.CONFIG = CONFIG

    # 显示评审倒计时
    countdown = ReviewCountdown(CONFIG.get("review_date"))
    countdown_text = countdown.get_countdown_text()
    if CONFIG.get("review_date"):
        click.echo(f"[bold cyan]📅 {CONFIG.get('review_name', '三级医院等级评审')}[/bold cyan]")
        days = countdown.get_days_until()
        if days is not None:
            if days < 0:
                click.echo(f"[bold red]⚠️  {countdown_text}[/bold red]")
            elif days == 0:
                click.echo(f"[bold red]🔔 {countdown_text}[/bold red]")
            elif days <= 7:
                click.echo(f"[bold yellow]⏰ {countdown_text}[/bold yellow]")
            else:
                click.echo(f"[green]⏰ {countdown_text}[/green]")
        click.echo()

    # 显示版本信息
    if version:
        try:
            import tomllib
            pyproject_path = Path(__file__).parent.parent.parent / "pyproject.toml"
            if pyproject_path.exists():
                with open(pyproject_path, "rb") as f:
                    data = tomllib.load(f)
                name = data.get("project", {}).get("name", "评审演练台")
                ver = data.get("project", {}).get("version", "0.1.0")
                click.echo(f"{name} v{ver}")
            else:
                click.echo("评审演练台 v0.1.0")
        except Exception:
            click.echo("评审演练台 v0.1.0")
        ctx.exit()

    # 显示系统信息
    if info:
        import sys
        from importlib.metadata import version as get_version
        click.echo("=== 系统信息 ===")
        click.echo(f"Python: {sys.version.split()[0]}")
        click.echo(f"Rich: {get_version('rich')}")
        click.echo(f"Click: {get_version('click')}")
        click.echo(f"数据路径: {ctx.obj['data_path']}")
        click.echo(f"进度文件: {STORAGE_PATH}")
        ctx.exit()

    # 无子命令时显示帮助
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


def load_database(data_path: Path):
    """加载条款数据库，自动应用已有进度"""
    try:
        db = load_clauses_from_json(data_path)
        # 自动加载已有进度
        storage = JSONFileStorage(STORAGE_PATH)
        storage.apply_to_database(db)
        return db
    except Exception as e:
        click.echo(f"错误: 无法加载条款数据 - {e}", err=True)
        raise click.Abort()


# 注册子命令
from src.cli.commands import stats, list_cmd as list_commands, drill, export_cmd, interactive
from src.cli.commands import prepare, unprepare

cli.add_command(stats)
cli.add_command(list_commands, name="list")
cli.add_command(drill)
cli.add_command(export_cmd)
cli.add_command(interactive)
cli.add_command(prepare)
cli.add_command(unprepare)


if __name__ == "__main__":
    cli(obj={})