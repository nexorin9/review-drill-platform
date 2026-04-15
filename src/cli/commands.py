"""CLI 子命令实现"""
import click
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

from src.loader import load_clauses_from_json, LoaderError, FileNotFoundError_, JSONFormatError, SchemaValidationError
from src.storage import JSONFileStorage, DrillHistoryRecorder, StorageError, FileReadError, FileWriteError
from src.engine import ExtractionEngine, ProgressTracker, DeadlineWatcher
from src.formatters import RichProgressBar, MarkdownExporter, CSVExporter, DrillReportGenerator

console = Console()

# 全局 verbose 标志（由 main.py 设置）
VERBOSE = False

# 全局配置（由 main.py 设置）
CONFIG: dict = {}

# 统一日志函数（支持 verbose 模式）
def log_info(msg: str):
    """信息日志"""
    console.print(f"[dim]{msg}[/dim]")

def log_warn(msg: str):
    """警告日志"""
    console.print(f"[yellow]⚠️  {msg}[/yellow]")

def log_error(msg: str):
    """错误日志（友好提示，不打印 traceback）"""
    console.print(f"[red]❌ {msg}[/red]")

def log_success(msg: str):
    """成功日志"""
    console.print(f"[green]✅ {msg}[/green]")

def log_verbose(msg: str):
    """verbose 模式日志"""
    if VERBOSE:
        console.print(f"[dim][VERBOSE] {msg}[/dim]")

# 存储路径
STORAGE_PATH = Path(__file__).parent.parent.parent / "data" / "progress.json"
HISTORY_PATH = Path(__file__).parent.parent.parent / "data" / "drill_history.json"


def load_database_from_path(data_path=None, context_data_path=None):
    """从路径加载数据库, 自动应用已有进度（带错误处理）

    Args:
        data_path: 子命令的 --data-path 参数（优先使用）
        context_data_path: 主 CLI 的 --data-path 参数（备用）
    """
    # 优先使用子命令的 --data-path，其次使用主 CLI 的 --data-path
    if data_path is None:
        data_path = context_data_path

    if data_path is None:
        data_path = Path(__file__).parent.parent.parent / "data" / "sample_clauses.json"
    else:
        data_path = Path(data_path)

    # 加载条款数据
    try:
        db = load_clauses_from_json(data_path)
        log_verbose(f"成功加载 {len(db.clauses)} 条条款")
    except FileNotFoundError_ as e:
        log_error(f"条款文件不存在: {data_path}")
        log_info("提示: 使用 --data-path 指定正确的条款文件路径")
        raise click.Abort()
    except JSONFormatError as e:
        log_error(f"条款文件格式错误: {e}")
        log_info("提示: 请检查 JSON 格式是否正确")
        raise click.Abort()
    except SchemaValidationError as e:
        log_error(f"条款数据验证失败: {e}")
        log_info("提示: 请检查条款数据是否完整")
        raise click.Abort()
    except LoaderError as e:
        log_error(f"加载条款数据失败: {e}")
        raise click.Abort()

    # 应用已有进度
    storage = JSONFileStorage(STORAGE_PATH)
    try:
        storage.apply_to_database(db)
        log_verbose("已应用历史进度数据")
    except Exception as e:
        log_warn(f"无法加载历史进度数据，将从头开始: {e}")

    return db


@click.command("stats")
@click.option("--data-path", type=click.Path(exists=True), default=None,
              help="条款数据路径（默认: data/sample_clauses.json）")
@click.pass_context
def stats(ctx, data_path):
    """显示评审准备进度统计概览

    功能说明:
    - 显示总体进度条（已准备/未准备条款数）
    - 按类别显示分类进度表（医疗质量/护理管理/院感控制等）
    - 提示已到期条款和未来7天即将到期条款

    典型使用场景:
    - 每周科会前查看各科室准备进度
    - 向科长汇报总体备战情况
    - 发现准备滞后的类别并及时跟进

    使用示例:
      review-drill stats
      review-drill stats --data-path ./my_clauses.json
    """
    try:
        db = load_database_from_path(data_path, ctx.obj.get("data_path"))
        tracker = ProgressTracker(db)
        watcher = DeadlineWatcher(db)
    except click.Abort:
        raise click.Abort()
    except Exception as e:
        log_error(f"加载数据失败: {e}")
        raise click.Abort()

    # ASCII 艺术标题
    ascii_title = """
╔═══════════════════════════════════════════════════════════╗
║     ____  __  __ ____   ____                 _          ║
║    |  _ \\|  \\/  |  _ \\ / ___|  ___ __ _ _ __| |_ ___   ║
║    | |_) | |\\/| | |_) | |  _ / __/ _` | '__| __/ __|  ║
║    |  _ <| |  | |  _ <| |_| | (_| (_| | |  | |_\\__ \\  ║
║    |_| \\_\\_|  |_|_| \\_\\\\____|\\___\\__,_|_|   \\__|___/  ║
║                                                           ║
║               评审准备进度总览                              ║
╚═══════════════════════════════════════════════════════════╝
"""
    console.print(ascii_title)

    # 总体进度
    summary = tracker.get_summary()
    progress_bar = RichProgressBar(console)

    console.print("[bold cyan]=== 评审准备进度总览 ===[/bold cyan]")
    progress_bar.render(summary["prepared"], summary["total"], "总体进度")

    # 评审总览卡片
    from datetime import datetime, date
    from src.storage import JSONFileStorage

    # 使用全局配置获取评审日期
    review_date = None
    if CONFIG.get("review_date"):
        try:
            review_date = datetime.strptime(CONFIG["review_date"], "%Y-%m-%d").date()
        except ValueError:
            pass

    # 计算距评审天数
    days_until_review = None
    if review_date:
        today = date.today()
        days_until_review = (review_date - today).days

    # 统计风险条款数（未准备且已到期或高优先级未准备）
    risk_clauses = []
    for clause in db.clauses:
        if not clause.is_prepared:
            if clause.priority == "high":
                risk_clauses.append(clause)
            elif clause.deadline:
                try:
                    deadline = datetime.strptime(clause.deadline, "%Y-%m-%d").date()
                    if deadline < date.today():
                        risk_clauses.append(clause)
                except ValueError:
                    pass

    # 计算已到期条款数
    overdue = watcher.check_overdue()
    overdue_count = len(overdue) if overdue else 0

    # 构建评审总览卡片
    overview_table = Table(
        title="[bold]📊 评审总览[/bold]",
        show_header=False,
        box=None,
        pad_edge=True,
    )
    overview_table.add_column("指标", style="cyan", width=20)
    overview_table.add_column("数值", style="bold", width=25)

    overview_table.add_row("🏥 条款总数", f"[bold]{summary['total']}[/bold] 条")
    overview_table.add_row("✅ 已准备率", f"[green]{summary['percentage']}%[/green]")
    overview_table.add_row("⬜ 未准备", f"[red]{summary['unprepared']}[/red] 条")

    if days_until_review is not None:
        if days_until_review < 0:
            overview_table.add_row("⚠️  距评审", f"[red]已过期 {abs(days_until_review)} 天[/red]")
        elif days_until_review == 0:
            overview_table.add_row("🔔 距评审", "[bold red]今天评审！[/bold red]")
        else:
            overview_table.add_row("📅 距评审", f"[yellow]{days_until_review}[/yellow] 天")
    else:
        overview_table.add_row("📅 距评审", "[dim]未设置评审日期[/dim]")

    overview_table.add_row("⚠️  风险条款", f"[red]{len(risk_clauses)}[/red] 条" if risk_clauses else "[green]0[/green] 条")
    overview_table.add_row("📌 已到期未备", f"[red]{overdue_count}[/red] 条" if overdue_count > 0 else "[green]0[/green] 条")

    console.print(overview_table)

    # 分类进度表
    categories = tracker.get_by_category()
    table = Table(title="分类准备进度", show_header=True, header_style="bold magenta")
    table.add_column("类别", style="cyan", min_width=15)
    table.add_column("总数", justify="center")
    table.add_column("已备", justify="center", style="green")
    table.add_column("未备", justify="center", style="red")
    table.add_column("完成率", justify="center")

    for cat, stats in categories.items():
        pct = stats["percentage"]
        color = "green" if pct >= 80 else "yellow" if pct >= 50 else "red"
        table.add_row(
            cat,
            str(stats["total"]),
            str(stats["prepared"]),
            str(stats["unprepared"]),
            f"[{color}]{pct}%[/{color}]",
        )

    console.print(table)

    # 到期预警
    overdue = watcher.check_overdue()
    if overdue:
        console.print(f"\n[bold yellow]⚠️  已到期条款 ({len(overdue)} 条):[/bold yellow]")
        for clause in overdue[:5]:
            console.print(f"  • [{clause.id}] {clause.title}")
        if len(overdue) > 5:
            console.print(f"  ... 还有 {len(overdue) - 5} 条")

    upcoming = watcher.get_upcoming(7)
    if upcoming:
        console.print(f"\n[bold cyan]📅 未来 7 天到期条款 ({len(upcoming)} 条):[/bold cyan]")
        for clause in upcoming[:5]:
            console.print(f"  • [{clause.id}] {clause.title} (截止: {clause.deadline})")


@click.command("list")
@click.option("--category", "-c", help="按类别筛选（如: 医疗质量、护理管理、院感控制）")
@click.option("--prepared", is_flag=True, help="只显示已准备条款")
@click.option("--unprepared", is_flag=True, help="只显示未准备条款")
@click.option("--priority", "-p", type=click.Choice(["high", "normal", "low"]),
              help="按优先级筛选（高/中/低）")
@click.option("--data-path", type=click.Path(exists=True), default=None,
              help="条款数据路径（默认: data/sample_clauses.json）")
@click.pass_context
def list_cmd(ctx, category, prepared, unprepared, priority, data_path):
    """显示条款列表, 支持多种筛选条件

    功能说明:
    - 按类别、准备状态、优先级筛选条款
    - 以表格形式展示条款ID、名称、类别、优先级、状态
    - 支持组合筛选, 快速定位需要关注的条款

    典型使用场景:
    - 查看某类别（如"院感控制"）的所有条款
    - 检查还有哪些高优先级条款未准备
    - 导出特定条件的条款清单给对应科室

    使用示例:
      review-drill list
      review-drill list -c 医疗质量
      review-drill list --unprepared -p high
      review-drill list --prepared
    """
    try:
        db = load_database_from_path(data_path, ctx.obj.get("data_path"))
    except click.Abort:
        raise click.Abort()
    except Exception as e:
        log_error(f"加载数据失败: {e}")
        raise click.Abort()

    clauses = db.clauses

    # 筛选
    if category:
        clauses = [c for c in clauses if c.category == category]
    if prepared:
        clauses = [c for c in clauses if c.is_prepared]
    if unprepared:
        clauses = [c for c in clauses if not c.is_prepared]
    if priority:
        clauses = [c for c in clauses if c.priority == priority]

    if not clauses:
        console.print("[yellow]没有符合条件的条款[/yellow]")
        return

    # 创建美化表格：列宽自适应、description 截断显示（hover 展开）、序号列、优化表头样式
    from rich.text import Text
    from rich.table import Table

    # 动态计算列宽（基于控制台宽度和内容）
    console_width = console.size.width
    # ID列固定宽度，类别/优先级/状态固定，剩余给名称和描述
    table = Table(
        title="条款列表",
        show_header=True,
        header_style="bold cyan reverse",  # 反色表头，更醒目
        show_lines=True,  # 显示行分隔线
        expand=False,  # 不强制填满宽度
        pad_edge=True,  # 边缘留白
        box=None,  # 不使用边框盒子，保持简洁
        leading=1,  # 行间距
    )

    # 序号列
    table.add_column("序号", justify="center", style="dim", width=4, no_wrap=True)
    # ID列
    table.add_column("ID", style="cyan", width=8, no_wrap=True)
    # 类别列
    table.add_column("类别", width=12, no_wrap=True)
    # 条款名称列（主要展示列，动态宽度）
    table.add_column("条款名称", width=35)
    # 描述列（截断显示）
    table.add_column("描述摘要", width=40)
    # 优先级列
    table.add_column("优先级", width=8, no_wrap=True)
    # 状态列
    table.add_column("状态", width=10, no_wrap=True)

    for i, clause in enumerate(clauses, 1):
        status = "[green]✅ 已备[/green]" if clause.is_prepared else "[red]⬜ 未备[/red]"
        priority_display = {
            "high": "[red]🔴 高[/red]",
            "normal": "[yellow]🟡 中[/yellow]",
            "low": "[green]🟢 低[/green]",
        }.get(clause.priority, "[yellow]🟡 中[/yellow]")

        # 条款名称截断显示
        title_display = clause.title[:33] + "..." if len(clause.title) > 33 else clause.title

        # description 截断显示
        desc_short = clause.description[:48] + "..." if len(clause.description) > 48 else clause.description
        desc_text = Text(desc_short, style="dim")

        table.add_row(
            str(i),
            clause.id,
            clause.category,
            title_display,
            desc_text,
            priority_display,
            status,
        )

    console.print(table)
    console.print(f"\n[dim]共 {len(clauses)} 条条款[/dim]")
    console.print("[dim]提示: 条款名称和描述已截断显示，完整内容请使用 export 命令导出[/dim]")


@click.command("drill")
@click.option("--count", "-n", default=5, help="抽取条款数量（默认5条, 建议每次5-10条）")
@click.option(
    "--strategy",
    "-s",
    type=click.Choice(["uniform", "random", "high_priority", "category_weighted", "deadline_weighted"]),
    default="uniform",
    help="抽取策略: uniform=均匀, random=随机, high_priority=高优, category_weighted=类别加权, deadline_weighted=到期日加权",
)
@click.option("--exclude-prepared", is_flag=True,
              help="排除已准备条款（只抽取未准备的条款进行演练）")
@click.option("--data-path", type=click.Path(exists=True), default=None,
              help="条款数据路径（默认: data/sample_clauses.json）")
@click.option("--history", is_flag=True, help="查看历史演练记录（不执行抽取）")
@click.pass_context
def drill(ctx, count, strategy, exclude_prepared, data_path, history):
    """随机抽取条款进行评审演练

    功能说明:
    - 从条款库中随机抽取指定数量的条款
    - 支持多种抽取策略（均匀/随机/高优/类别加权/到期日加权）
    - 到期日加权策略对即将到期的条款优先抽取
    - 自动标记抽取条款为"未准备"状态（模拟演练）
    - 生成演练报告并记录到历史

    典型使用场景:
    - 每周科会前进行5条条款的快速演练
    - 评审前30天每天抽取10条重点条款练习
    - 评审前7天使用 deadline_weighted 策略优先演练到期条款
    - 查看历史演练记录了解演练覆盖情况

    使用示例:
      review-drill drill -n 10
      review-drill drill -n 5 -s high_priority
      review-drill drill -n 10 -s deadline_weighted  # 优先抽取到期条款
      review-drill drill --exclude-prepared
      review-drill drill --history
    """
    # 如果是查看历史记录
    if history:
        try:
            history_recorder = DrillHistoryRecorder(HISTORY_PATH)
            records = history_recorder.get_history(limit=10)
            if not records:
                log_warn("暂无演练历史记录")
                return
            _display_history(records)
            return
        except StorageError as e:
            log_error(f"读取演练历史失败: {e}")
            raise click.Abort()
        except Exception as e:
            log_error(f"查看历史记录时发生错误: {e}")
            raise click.Abort()

    try:
        db = load_database_from_path(data_path, ctx.obj.get("data_path"))
        tracker = ProgressTracker(db)
    except click.Abort:
        raise click.Abort()
    except Exception as e:
        log_error(f"加载数据失败: {e}")
        raise click.Abort()

    # 过滤已准备的条款
    clauses = db.clauses
    if exclude_prepared:
        clauses = db.get_unprepared()

    if len(clauses) == 0:
        console.print("[yellow]没有可抽取的条款[/yellow]")
        return

    # 抽取
    engine = ExtractionEngine(db)
    selected = engine.extract_random(count, strategy)

    if not selected:
        console.print("[yellow]抽取结果为空[/yellow]")
        return

    # 标记抽取的条款为未准备状态（演练目的）
    for clause in selected:
        tracker.mark_unprepared(clause.id)

    # 显示抽取结果
    console.print(f"\n[bold cyan]=== 本次抽取 {len(selected)} 条条款 ===[/bold cyan]")
    console.print(f"[dim]策略: {strategy}[/dim]\n")

    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("ID", style="cyan", width=8)
    table.add_column("条款名称", width=35)
    table.add_column("类别", width=12)
    table.add_column("状态", width=10)

    for clause in selected:
        status = "[green]✅ 已备[/green]" if clause.is_prepared else "[red]⬜ 未备[/red]"
        table.add_row(clause.id, clause.title[:33], clause.category, status)

    console.print(table)

    # 生成并显示演练报告
    report_gen = DrillReportGenerator()
    stats_result = {
        "total": len(selected),
        "prepared": len([c for c in selected if c.is_prepared]),
        "unprepared": len([c for c in selected if not c.is_prepared]),
    }
    report = report_gen.generate(selected, stats_result)

    report_panel = Panel(
        report,
        title="[bold]演练报告[/bold]",
        border_style="green",
    )
    console.print("\n")
    console.print(report_panel)

    # 记录到历史
    from datetime import datetime
    record = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "strategy": strategy,
        "count": len(selected),
        "extracted_ids": [c.id for c in selected],
        "prepared_count": stats_result["prepared"],
        "unprepared_count": stats_result["unprepared"],
    }
    history_recorder = DrillHistoryRecorder(HISTORY_PATH)
    history_recorder.add_record(record)

    # 提示下一步
    console.print("\n[dim]使用 interactive 命令进行交互式演练, 或使用 prepare 命令标记条款状态[/dim]")


@click.command("export")
@click.option(
    "--format",
    "-f",
    type=click.Choice(["markdown", "csv", "json"]),
    default="markdown",
    help="导出格式: markdown=清单, csv=表格, json=原始数据",
)
@click.option("--output", "-o", type=click.Path(), required=True, help="输出文件路径（必填）")
@click.option("--filter", type=click.Choice(["all", "prepared", "unprepared"]),
              default="all", help="导出筛选: all=全部, prepared=已准备, unprepared=未准备")
@click.option("--data-path", type=click.Path(exists=True), default=None,
              help="条款数据路径（默认: data/sample_clauses.json）")
@click.pass_context
def export_cmd(ctx, format, output, filter, data_path):
    """导出条款清单为指定格式

    功能说明:
    - 支持 Markdown/CSV/JSON 三种导出格式
    - 可按准备状态筛选导出范围
    - Markdown 格式带 checkbox 样式, 可直接作为自查清单使用
    - CSV 格式便于导入 Excel 进行进一步分析

    典型使用场景:
    - 评审前导出未准备条款清单给对应科室负责人
    - 导出已准备条款清单作为科长汇报材料附件
    - 导出完整条款库进行离线查阅

    使用示例:
      review-drill export -f markdown -o checklist.md
      review-drill export -f csv -o progress.csv --filter unprepared
      review-drill export -f json -o backup.json
    """
    try:
        db = load_database_from_path(data_path, ctx.obj.get("data_path"))
    except click.Abort:
        raise click.Abort()
    except Exception as e:
        log_error(f"加载数据失败: {e}")
        raise click.Abort()

    try:
        if format == "markdown":
            exporter = MarkdownExporter()
            content = exporter.export(db, filter)
        elif format == "csv":
            exporter = CSVExporter()
            content = exporter.export(db, filter)
        else:
            import json
            clauses = db.clauses
            if filter == "prepared":
                clauses = db.get_prepared()
            elif filter == "unprepared":
                clauses = db.get_unprepared()
            content = json.dumps(
                {"clauses": [c.__dict__ for c in clauses], "metadata": db.metadata},
                ensure_ascii=False,
                indent=2,
            )

        Path(output).write_text(content, encoding="utf-8")
        log_success(f"已导出到 {output}")
    except FileWriteError as e:
        log_error(f"写入文件失败: {e}")
        log_info(f"提示: 检查输出路径是否正确，目录是否存在")
        raise click.Abort()
    except Exception as e:
        log_error(f"导出失败: {e}")
        raise click.Abort()


@click.command("interactive")
@click.option("--count", "-n", default=5, help="每次演练条款数量（默认5条）")
@click.option("--data-path", type=click.Path(exists=True), default=None,
              help="条款数据路径（默认: data/sample_clauses.json）")
@click.pass_context
def interactive(ctx, count, data_path):
    """进入交互式演练模式: 逐条检查条款准备状态

    功能说明:
    - 逐条显示条款详情, 等待用户选择准备状态
    - 支持快捷键: y=已备、n=未备、s=跳过、r=重做、a=全部已备、p=进度、q=退出
    - 实时更新进度并保存（中途退出也保留进度）
    - 退出时显示本次演练总结

    典型使用场景:
    - 评审前每天花10分钟进行交互式演练
    - 配合投影在科会上进行集体演练
    - 对高优先级条款进行重点演练

    使用示例:
      review-drill interactive
      review-drill interactive -n 10
    """
    try:
        db = load_database_from_path(data_path, ctx.obj.get("data_path"))
        tracker = ProgressTracker(db)
        storage = JSONFileStorage(STORAGE_PATH)
        progress_bar = RichProgressBar(console)
    except click.Abort:
        raise click.Abort()
    except Exception as e:
        log_error(f"加载数据失败: {e}")
        raise click.Abort()

    unprepared = db.get_unprepared()
    if not unprepared:
        console.print("[green]所有条款已准备完毕！🎉[/green]")
        return

    import random
    selected = random.sample(unprepared, min(count, len(unprepared)))

    console.print(f"\n[bold cyan]=== 交互式演练 ({len(selected)} 条) ===[/bold cyan]")
    console.print("[dim]输入 y=已备 n=未备 s=跳过 r=重做 a=全部已备 p=进度 q=退出[/dim]\n")

    results = {"prepared": 0, "unprepared": 0, "skipped": 0}
    current_idx = [0]  # 当前处理到的索引
    redo_stack = []  # 用于 r（重做）功能，记录需要重做的条款索引

    def show_progress():
        """显示当前进度条"""
        summary = tracker.get_summary()
        progress_bar.render(summary["prepared"], summary["total"], "当前总进度")

    while current_idx[0] < len(selected):
        clause = selected[current_idx[0]]

        # 显示条款
        panel = Panel(
            f"[bold]{clause.title}[/bold]\n\n"
            f"ID: {clause.id} | 类别: {clause.category} | 优先级: {clause.priority}\n"
            f"{clause.description[:100]}..." if len(clause.description) > 100 else clause.description,
            title=f"条款 {current_idx[0] + 1}/{len(selected)}",
            border_style="cyan",
        )
        console.print(panel)

        while True:
            try:
                choice = console.input("\n[bold]请选择:[/bold] (y/n/s/r/a/p/q) > ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                storage.save_from_database(db)
                console.print("\n[bold cyan]演练中断[/bold cyan]")
                _print_interactive_summary(results)
                return

            if choice == "y":
                tracker.mark_prepared(clause.id)
                results["prepared"] += 1
                current_idx[0] += 1
                break
            elif choice == "n":
                tracker.mark_unprepared(clause.id)
                results["unprepared"] += 1
                current_idx[0] += 1
                break
            elif choice == "s":
                results["skipped"] += 1
                current_idx[0] += 1
                break
            elif choice == "r":
                # 重做上一条：将当前条款加入重做栈，下次循环重新处理
                if current_idx[0] > 0:
                    redo_stack.append(current_idx[0])
                    current_idx[0] -= 1  # 回到上一条
                    console.print("[dim]↩️  回到上一条条款[/dim]")
                    break
                else:
                    console.print("[yellow]当前是第一条，无法重做[/yellow]")
            elif choice == "a":
                # 标记剩余所有条款为已备
                remaining = selected[current_idx[0]:]
                for c in remaining:
                    tracker.mark_prepared(c.id)
                    results["prepared"] += 1
                storage.save_from_database(db)
                console.print(f"[green]✅ 已将剩余 {len(remaining)} 条条款全部标记为已准备[/green]")
                _print_interactive_summary(results)
                return
            elif choice == "p":
                # 显示当前进度条
                show_progress()
            elif choice == "q":
                storage.save_from_database(db)
                console.print("\n[bold cyan]演练结束[/bold cyan]")
                _print_interactive_summary(results)
                return
            else:
                console.print("[yellow]无效输入, 请输入 y/n/s/r/a/p/q[/yellow]")

    storage.save_from_database(db)
    _print_interactive_summary(results)


def _print_interactive_summary(results):
    """打印交互式演练总结"""
    console.print("\n[bold]=== 本次演练总结 ===[/bold]")
    console.print(f"  ✅ 已准备: {results['prepared']} 条")
    console.print(f"  ⬜ 未准备: {results['unprepared']} 条")
    console.print(f"  ⏭️  跳过: {results['skipped']} 条")


def _display_history(records: list):
    """显示演练历史记录"""
    table = Table(title="演练历史记录", show_header=True, header_style="bold cyan")
    table.add_column("序号", justify="center", style="dim", width=4)
    table.add_column("时间", style="cyan", width=18)
    table.add_column("策略", width=15)
    table.add_column("抽取数", justify="center", width=8)
    table.add_column("已备", justify="center", style="green", width=6)
    table.add_column("未备", justify="center", style="red", width=6)
    table.add_column("条款ID列表", width=30)

    for i, record in enumerate(reversed(records), 1):
        prepared = record.get("prepared_count", 0)
        unprepared = record.get("unprepared_count", 0)
        table.add_row(
            str(i),
            record.get("timestamp", ""),
            record.get("strategy", ""),
            str(record.get("count", 0)),
            str(prepared),
            str(unprepared),
            ", ".join(record.get("extracted_ids", [])[:5]) + ("..." if len(record.get("extracted_ids", [])) > 5 else ""),
        )

    console.print(table)
    console.print(f"\n[dim]共 {len(records)} 条历史记录[/dim]")


@click.command("prepare")
@click.argument("clause_ids", nargs=-1, required=True)
@click.option("--data-path", type=click.Path(exists=True), default=None,
              help="条款数据路径（默认: data/sample_clauses.json）")
@click.pass_context
def prepare(ctx, clause_ids, data_path):
    """标记条款为已准备状态

    功能说明:
    - 将指定ID的条款标记为"已准备"
    - 支持一次性标记多个条款
    - 自动保存进度到 data/progress.json

    典型使用场景:
    - 演练完成后将已检查的条款标记为已备
    - 手动补充准备好的条款（如已提交材料的）

    使用示例:
      review-drill prepare C001 C002 C003
      review-drill prepare C001
    """
    try:
        db = load_database_from_path(data_path, ctx.obj.get("data_path"))
        tracker = ProgressTracker(db)
        storage = JSONFileStorage(STORAGE_PATH)
    except click.Abort:
        raise click.Abort()
    except Exception as e:
        log_error(f"加载数据失败: {e}")
        raise click.Abort()

    success = 0
    for cid in clause_ids:
        if tracker.mark_prepared(cid):
            log_success(f"[{cid}] 已标记为已准备")
            success += 1
        else:
            log_error(f"[{cid}] 条款不存在")

    if success > 0:
        try:
            storage.save_from_database(db)
            log_info(f"成功标记 {success} 个条款")
        except StorageError as e:
            log_warn(f"保存进度失败: {e}")
    else:
        log_warn("没有成功标记任何条款")


@click.command("unprepare")
@click.argument("clause_ids", nargs=-1, required=True)
@click.option("--data-path", type=click.Path(exists=True), default=None,
              help="条款数据路径（默认: data/sample_clauses.json）")
@click.pass_context
def unprepare(ctx, clause_ids, data_path):
    """标记条款为未准备状态

    功能说明:
    - 将指定ID的条款标记为"未准备"
    - 支持一次性标记多个条款
    - 通常用于演练抽取时重置条款状态

    典型使用场景:
    - drill 演练抽取后, 临时将条款标记为未备（模拟检查）
    - 发现已准备的条款实际未达标, 需要重新准备

    使用示例:
      review-drill unprepare C001 C002
      review-drill unprepare C001
    """
    try:
        db = load_database_from_path(data_path, ctx.obj.get("data_path"))
        tracker = ProgressTracker(db)
        storage = JSONFileStorage(STORAGE_PATH)
    except click.Abort:
        raise click.Abort()
    except Exception as e:
        log_error(f"加载数据失败: {e}")
        raise click.Abort()

    success = 0
    for cid in clause_ids:
        if tracker.mark_unprepared(cid):
            console.print(f"[yellow]⬜ [{cid}] 已标记为未准备[/yellow]")
            success += 1
        else:
            log_error(f"[{cid}] 条款不存在")

    if success > 0:
        try:
            storage.save_from_database(db)
            log_info(f"成功标记 {success} 个条款")
        except StorageError as e:
            log_warn(f"保存进度失败: {e}")
    else:
        log_warn("没有成功标记任何条款")
