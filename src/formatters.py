"""输出格式化器：进度条、Markdown、CSV 导出"""
from typing import List, Optional
from pathlib import Path
from rich.console import Console
from rich.progress import Progress, BarColumn, TextColumn, TaskProgressColumn
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
import csv
import io
from datetime import datetime

from .models import ClauseItem, ClauseDatabase


class RichProgressBar:
    """Rich 彩色进度条（美化版：状态颜色 + emoji 图标）"""

    # 状态颜色映射
    STATE_COLORS = {
        "prepared": "green",      # 已准备 - 绿色
        "unprepared": "red",      # 未准备 - 红色
        "overdue": "yellow",      # 已到期 - 黄色警告
        "upcoming": "cyan",       # 即将到期 - 青色提示
        "default": "blue",         # 默认 - 蓝色
    }

    # 状态 emoji 图标
    STATE_EMOJI = {
        "prepared": "✅",
        "unprepared": "⬜",
        "overdue": "⚠️ ",
        "upcoming": "📅",
        "high_priority": "🔴",
        "medium_priority": "🟡",
        "low_priority": "🟢",
        "default": "📋",
    }

    def __init__(self, console: Optional[Console] = None):
        self.console = console or Console()

    def _get_color_for_percentage(self, percentage: float) -> str:
        """根据百分比获取颜色"""
        if percentage >= 80:
            return "green"
        elif percentage >= 50:
            return "yellow"
        else:
            return "red"

    def _get_status_emoji(self, prepared: int, total: int) -> str:
        """根据准备状态获取 emoji"""
        percentage = (prepared / total * 100) if total > 0 else 0
        if percentage >= 100:
            return self.STATE_EMOJI["prepared"]
        elif percentage >= 80:
            return "🔵"
        elif percentage >= 50:
            return "🟡"
        else:
            return self.STATE_EMOJI["unprepared"]

    def render(self, prepared: int, total: int, title: str = "准备进度") -> None:
        """渲染单个进度条（美化版）"""
        percentage = (prepared / total * 100) if total > 0 else 0
        color = self._get_color_for_percentage(percentage)
        status_emoji = self._get_status_emoji(prepared, total)

        # 构建进度条
        bar_length = int(percentage // 5)
        bar = f"[{color}]{'█' * bar_length}[/{color}]"
        percentage_text = f"[{color}]{percentage:.1f}%[/{color}]"

        self.console.print(f"\n{status_emoji} [bold]{title}[/bold]")
        self.console.print(f"{bar} {percentage_text} ({prepared}/{total})")

    def render_multi(self, categories: dict, total: int) -> None:
        """渲染多分类进度条（美化版）"""
        with Progress(
            TextColumn("[bold blue]{task.description}"),
            BarColumn(bar_width=30),
            TaskProgressColumn(),
            console=self.console,
        ) as progress:
            for cat, counts in categories.items():
                prepared, total_cat = counts["prepared"], counts["total"]
                pct = (prepared / total_cat * 100) if total_cat > 0 else 0
                color = self._get_color_for_percentage(pct)
                task = progress.add_task(
                    f"[{color}]{cat}[/{color}]",
                    completed=prepared,
                    total=total_cat,
                )


class MarkdownExporter:
    """Markdown 清单导出（优化版：分类分组 + checkbox 样式 + 总览摘要）"""

    def export(self, db: ClauseDatabase, filter_status: str = "all") -> str:
        """导出为 Markdown 格式

        Args:
            db: ClauseDatabase 实例
            filter_status: "all" | "prepared" | "unprepared"
        """
        clauses = self._filter_clauses(db, filter_status)
        lines = []
        lines.append("# 评审条款自查清单\n")

        # 总览摘要栏
        summary_lines = [
            f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"**条款总数**: {db.total_count()} | **已准备**: {db.prepared_count()} | **未准备**: {db.unprepared_count()} | **完成率**: {db.preparation_rate():.1f}%",
        ]
        # 尝试读取评审日期配置
        config_path = Path(__file__).parent.parent / "data" / "config.yaml"
        if config_path.exists():
            import yaml
            try:
                config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
                review_date_str = config.get("review_date")
                if review_date_str:
                    from datetime import date
                    review_date = datetime.strptime(review_date_str, "%Y-%m-%d").date()
                    today = date.today()
                    days_left = (review_date - today).days
                    if days_left < 0:
                        summary_lines.append(f"**评审状态**: ⚠️ 已过期 {abs(days_left)} 天")
                    elif days_left == 0:
                        summary_lines.append("**评审状态**: 🔔 今天评审！")
                    else:
                        summary_lines.append(f"**距评审**: {days_left} 天")
            except Exception:
                pass
        lines.append("\n".join(summary_lines))
        lines.append("")

        # 高优先级未准备风险提示
        high_priority_unprepared = [
            c for c in clauses
            if c.priority == "high" and not c.is_prepared
        ]
        if high_priority_unprepared:
            lines.append("")
            lines.append("### ⚠️  高优先级未准备条款（需重点关注）\n")
            for c in high_priority_unprepared[:5]:  # 最多显示5条
                days_str = self._format_days_left(c.deadline)
                lines.append(f"- **[{c.id}] {c.title}**（{c.category}，{days_str}）")
            if len(high_priority_unprepared) > 5:
                lines.append(f"- ...还有 {len(high_priority_unprepared) - 5} 条高优先级条款未准备")
            lines.append("")

        # 按分类分组
        grouped = {}
        for clause in clauses:
            if clause.category not in grouped:
                grouped[clause.category] = []
            grouped[clause.category].append(clause)

        # 高优先级条款优先展示
        priority_order = {"high": 0, "normal": 1, "low": 2}
        for category, items in grouped.items():
            lines.append(f"\n## {category}\n")
            # 按优先级排序，高优先在前
            sorted_items = sorted(
                items,
                key=lambda c: priority_order.get(c.priority, 1)
            )
            # 表头（含距截止天数）
            lines.append("| 序号 | ID | 条款名称 | 优先级 | 距截止 | 状态 |")
            lines.append("|:----:|----|----------|:------:|----------:|:----:|")
            for i, clause in enumerate(sorted_items, 1):
                status = "✅ 已准备" if clause.is_prepared else "⬜ 未准备"
                priority_display = {
                    "high": "🔴 高",
                    "normal": "🟡 中",
                    "low": "🟢 低",
                }.get(clause.priority, "🟡 中")
                # 计算距截止日期天数
                days_left_str = self._format_days_left(clause.deadline)
                checkbox = "- [x]" if clause.is_prepared else "- [ ]"
                lines.append(
                    f"| {i} | {clause.id} | {checkbox} {clause.title} | "
                    f"{priority_display} | {days_left_str} | {status} |"
                )

        # 底部统计摘要
        lines.append("\n---\n")
        lines.append("**分类统计**:\n")
        for cat, items in grouped.items():
            prepared = len([c for c in items if c.is_prepared])
            pct = (prepared / len(items) * 100) if items else 0
            lines.append(f"- {cat}: {prepared}/{len(items)} ({pct:.0f}%)")

        return "\n".join(lines)

    def _format_days_left(self, deadline: Optional[str]) -> str:
        """计算距截止日期的天数字符串"""
        if not deadline:
            return "—"
        try:
            from datetime import date
            deadline_date = datetime.strptime(deadline, "%Y-%m-%d").date()
            today = date.today()
            days = (deadline_date - today).days
            if days < 0:
                return f"⚠️ 已过期{abs(days)}天"
            elif days == 0:
                return "🔔 今天到期"
            elif days <= 7:
                return f"⚠️ 仅剩{days}天"
            else:
                return f"{days}天"
        except Exception:
            return "—"

    def _filter_clauses(self, db: ClauseDatabase, filter_status: str) -> List[ClauseItem]:
        if filter_status == "prepared":
            return db.get_prepared()
        elif filter_status == "unprepared":
            return db.get_unprepared()
        return db.clauses


class CSVExporter:
    """CSV 表格导出"""

    def export(self, db: ClauseDatabase, filter_status: str = "all") -> str:
        """导出为 CSV 格式"""
        clauses = self._filter_clauses(db, filter_status)
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "ID", "类别", "子类", "条款名称", "描述",
            "优先级", "截止日期", "是否已准备", "备注"
        ])
        for clause in clauses:
            writer.writerow([
                clause.id,
                clause.category,
                clause.subcategory,
                clause.title,
                clause.description,
                clause.priority,
                clause.deadline or "",
                "是" if clause.is_prepared else "否",
                clause.notes,
            ])
        return output.getvalue()

    def _filter_clauses(self, db: ClauseDatabase, filter_status: str) -> List[ClauseItem]:
        if filter_status == "prepared":
            return db.get_prepared()
        elif filter_status == "unprepared":
            return db.get_unprepared()
        return db.clauses


class DrillReportGenerator:
    """演练报告生成器"""

    def generate(self, clauses: List[ClauseItem], stats: dict) -> str:
        """生成演练报告

        Args:
            clauses: 本次抽取的条款列表
            stats: 演练统计信息
        """
        lines = []
        lines.append("=" * 50)
        lines.append("           评审演练报告")
        lines.append("=" * 50)
        lines.append(f"演练时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"抽取条款数: {len(clauses)}")
        lines.append("-" * 50)

        unprepared = [c for c in clauses if not c.is_prepared]
        prepared = [c for c in clauses if c.is_prepared]

        if unprepared:
            lines.append(f"\n⚠️  建议优先处理 ({len(unprepared)} 条):")
            for c in unprepared:
                lines.append(f"  • [{c.id}] {c.title} ({c.category})")

        if prepared:
            lines.append(f"\n✅ 已准备 ({len(prepared)} 条):")
            for c in prepared:
                lines.append(f"  • [{c.id}] {c.title} ({c.category})")

        lines.append("-" * 50)
        lines.append(f"本轮统计: 已备 {len(prepared)} | 未备 {len(unprepared)}")
        lines.append("=" * 50)
        return "\n".join(lines)
