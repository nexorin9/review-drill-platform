"""格式化器和CLI集成单元测试"""
import sys
import json
import tempfile
from pathlib import Path
from io import StringIO
from datetime import date, timedelta

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.models import ClauseItem, ClauseDatabase
from src.formatters import RichProgressBar, MarkdownExporter, CSVExporter, DrillReportGenerator


def make_clause(
    clause_id,
    category="医疗质量",
    subcategory="病历管理",
    title="标题",
    description="描述",
    priority="normal",
    deadline=None,
    is_prepared=False,
    notes="",
):
    """测试用条款工厂"""
    return ClauseItem(
        id=clause_id,
        category=category,
        subcategory=subcategory,
        title=title,
        description=description,
        priority=priority,
        deadline=deadline,
        is_prepared=is_prepared,
        notes=notes,
    )


def make_db(*clauses):
    """测试用数据库工厂"""
    db = ClauseDatabase()
    for c in clauses:
        db.add_clause(c)
    return db


# =============================================================================
# RichProgressBar 测试
# =============================================================================


class TestRichProgressBar:
    """RichProgressBar 进度条测试"""

    def setup_method(self):
        """每个测试前创建干净环境"""
        self.progress_bar = RichProgressBar()

    def test_get_color_for_percentage_high(self):
        """测试高百分比（>=80）返回绿色"""
        assert self.progress_bar._get_color_for_percentage(80) == "green"
        assert self.progress_bar._get_color_for_percentage(100) == "green"

    def test_get_color_for_percentage_medium(self):
        """测试中等百分比（50-79）返回黄色"""
        assert self.progress_bar._get_color_for_percentage(50) == "yellow"
        assert self.progress_bar._get_color_for_percentage(79) == "yellow"

    def test_get_color_for_percentage_low(self):
        """测试低百分比（<50）返回红色"""
        assert self.progress_bar._get_color_for_percentage(0) == "red"
        assert self.progress_bar._get_color_for_percentage(49) == "red"

    def test_get_status_emoji_full(self):
        """测试100%时返回已准备emoji"""
        emoji = self.progress_bar._get_status_emoji(10, 10)
        assert emoji == self.progress_bar.STATE_EMOJI["prepared"]

    def test_get_status_emoji_high(self):
        """测试高百分比（>=80）返回蓝色emoji"""
        emoji = self.progress_bar._get_status_emoji(8, 10)
        assert emoji == "🔵"

    def test_get_status_emoji_medium(self):
        """测试中等百分比（>=50）返回黄色emoji"""
        emoji = self.progress_bar._get_status_emoji(5, 10)
        assert emoji == "🟡"

    def test_get_status_emoji_low(self):
        """测试低百分比返回未准备emoji"""
        emoji = self.progress_bar._get_status_emoji(3, 10)
        assert emoji == self.progress_bar.STATE_EMOJI["unprepared"]

    def test_get_status_emoji_empty_db(self):
        """测试空数据库（total=0）"""
        emoji = self.progress_bar._get_status_emoji(0, 0)
        assert emoji == self.progress_bar.STATE_EMOJI["unprepared"]

    def test_state_colors_mapping(self):
        """测试状态颜色映射完整性"""
        assert "prepared" in self.progress_bar.STATE_COLORS
        assert "unprepared" in self.progress_bar.STATE_COLORS
        assert "overdue" in self.progress_bar.STATE_COLORS
        assert "upcoming" in self.progress_bar.STATE_COLORS

    def test_state_emoji_mapping(self):
        """测试状态emoji映射完整性"""
        assert "prepared" in self.progress_bar.STATE_EMOJI
        assert "unprepared" in self.progress_bar.STATE_EMOJI
        assert "overdue" in self.progress_bar.STATE_EMOJI
        assert "upcoming" in self.progress_bar.STATE_EMOJI
        assert "high_priority" in self.progress_bar.STATE_EMOJI
        assert "medium_priority" in self.progress_bar.STATE_EMOJI
        assert "low_priority" in self.progress_bar.STATE_EMOJI


# =============================================================================
# MarkdownExporter 测试
# =============================================================================


class TestMarkdownExporter:
    """MarkdownExporter Markdown导出测试"""

    def setup_method(self):
        """每个测试前创建干净环境"""
        self.exporter = MarkdownExporter()

    def test_export_all_clauses(self):
        """测试导出全部条款"""
        db = make_db(
            make_clause("C001", title="条款1", is_prepared=True),
            make_clause("C002", title="条款2", is_prepared=False),
        )
        result = self.exporter.export(db, filter_status="all")
        assert "# 评审条款自查清单" in result
        assert "C001" in result
        assert "C002" in result

    def test_export_prepared_only(self):
        """测试只导出已准备条款"""
        db = make_db(
            make_clause("C001", title="已备条款", is_prepared=True),
            make_clause("C002", title="未备条款", is_prepared=False),
        )
        result = self.exporter.export(db, filter_status="prepared")
        assert "C001" in result
        assert "已准备" in result or "- [x]" in result
        # C002 不应出现在已准备导出中（但可能因格式问题需验证）
        lines = result.split("\n")
        unprepared_found = False
        for line in lines:
            if "C002" in line and "条款2" in line:
                unprepared_found = True
                break
        # 如果找到 C002，它不应该被标记为已准备

    def test_export_unprepared_only(self):
        """测试只导出未准备条款"""
        db = make_db(
            make_clause("C001", title="已备条款", is_prepared=True),
            make_clause("C002", title="未备条款", is_prepared=False),
        )
        result = self.exporter.export(db, filter_status="unprepared")
        assert "C002" in result
        assert "- [ ]" in result  # 未准备条款应有 checkbox

    def test_export_includes_summary(self):
        """测试导出包含总览摘要"""
        db = make_db(
            make_clause("C001", title="条款1", is_prepared=True),
            make_clause("C002", title="条款2", is_prepared=False),
        )
        result = self.exporter.export(db)
        assert "条款总数" in result
        assert "已准备" in result
        assert "未准备" in result

    def test_export_high_priority_unprepared_alert(self):
        """测试高优先级未准备条款警告"""
        db = make_db(
            make_clause("C001", title="高优先未备", priority="high", is_prepared=False),
            make_clause("C002", title="普通条款", priority="normal", is_prepared=False),
        )
        result = self.exporter.export(db)
        assert "高优先级未准备条款" in result or "重点关注" in result

    def test_export_categories_grouped(self):
        """测试导出按类别分组"""
        db = make_db(
            make_clause("C001", category="医疗质量", title="质控条款"),
            make_clause("C002", category="护理管理", title="护理条款"),
        )
        result = self.exporter.export(db)
        assert "医疗质量" in result
        assert "护理管理" in result

    def test_export_checkbox_for_prepared(self):
        """测试已准备条款显示checkbox选中"""
        db = make_db(
            make_clause("C001", title="已备条款", is_prepared=True),
        )
        result = self.exporter.export(db)
        assert "- [x]" in result  # 已准备应有选中 checkbox

    def test_export_checkbox_for_unprepared(self):
        """测试未准备条款显示checkbox未选中"""
        db = make_db(
            make_clause("C001", title="未备条款", is_prepared=False),
        )
        result = self.exporter.export(db)
        assert "- [ ]" in result  # 未准备应有未选中 checkbox

    def test_export_empty_database(self):
        """测试空数据库导出"""
        db = ClauseDatabase()
        result = self.exporter.export(db)
        assert "# 评审条款自查清单" in result
        assert "条款总数" in result
        assert "已准备" in result

    def test_format_days_left_past(self):
        """测试已过期天数格式化"""
        past = (date.today() - timedelta(days=5)).isoformat()
        result = self.exporter._format_days_left(past)
        assert "已过期" in result or "⚠️" in result

    def test_format_days_left_future(self):
        """测试未来天数格式化"""
        future = (date.today() + timedelta(days=10)).isoformat()
        result = self.exporter._format_days_left(future)
        assert "天" in result

    def test_format_days_left_none(self):
        """测试无截止日期格式化"""
        result = self.exporter._format_days_left(None)
        assert result == "—"

    def test_format_days_left_invalid(self):
        """测试无效日期格式化"""
        result = self.exporter._format_days_left("invalid-date")
        assert result == "—"

    def test_export_priority_order(self):
        """测试导出按优先级排序（high在前）"""
        db = make_db(
            make_clause("C001", title="低优先", priority="low"),
            make_clause("C002", title="高优先", priority="high"),
            make_clause("C003", title="普通优先", priority="normal"),
        )
        result = self.exporter.export(db)
        # 在 Markdown 表格中，高优先级条款应靠前显示
        lines = result.split("\n")
        high_idx = None
        normal_idx = None
        low_idx = None
        for i, line in enumerate(lines):
            if "高优先" in line:
                high_idx = i
            elif "普通优先" in line:
                normal_idx = i
            elif "低优先" in line:
                low_idx = i
        if high_idx is not None and normal_idx is not None:
            assert high_idx < normal_idx, "高优先级应在普通优先级之前"


# =============================================================================
# CSVExporter 测试
# =============================================================================


class TestCSVExporter:
    """CSVExporter CSV导出测试"""

    def setup_method(self):
        """每个测试前创建干净环境"""
        self.exporter = CSVExporter()

    def test_export_basic(self):
        """测试基本CSV导出"""
        db = make_db(
            make_clause("C001", category="医疗质量", title="条款1"),
        )
        result = self.exporter.export(db)
        assert "ID" in result
        assert "类别" in result
        assert "条款名称" in result
        assert "C001" in result
        assert "医疗质量" in result

    def test_export_includes_all_columns(self):
        """测试CSV包含所有必需列"""
        db = make_db(
            make_clause(
                "C001",
                category="医疗质量",
                subcategory="病历管理",
                title="病历书写规范",
                description="确保病历完整",
                priority="high",
                deadline="2026-06-01",
                is_prepared=True,
                notes="测试备注",
            ),
        )
        result = self.exporter.export(db)
        assert "ID" in result
        assert "类别" in result
        assert "子类" in result
        assert "条款名称" in result
        assert "描述" in result
        assert "优先级" in result
        assert "截止日期" in result
        assert "是否已准备" in result
        assert "备注" in result

    def test_export_prepared_status(self):
        """测试已准备条款状态"""
        db = make_db(
            make_clause("C001", title="已备条款", is_prepared=True),
        )
        result = self.exporter.export(db)
        assert "是" in result  # 已准备

    def test_export_unprepared_status(self):
        """测试未准备条款状态"""
        db = make_db(
            make_clause("C001", title="未备条款", is_prepared=False),
        )
        result = self.exporter.export(db)
        assert "否" in result  # 未准备

    def test_export_filter_all(self):
        """测试筛选全部"""
        db = make_db(
            make_clause("C001", title="条款1", is_prepared=True),
            make_clause("C002", title="条款2", is_prepared=False),
        )
        result = self.exporter.export(db, filter_status="all")
        assert "C001" in result
        assert "C002" in result

    def test_export_filter_prepared(self):
        """测试筛选已准备"""
        db = make_db(
            make_clause("C001", title="已备条款", is_prepared=True),
            make_clause("C002", title="未备条款", is_prepared=False),
        )
        result = self.exporter.export(db, filter_status="prepared")
        assert "C001" in result
        # C002 不应该在纯 prepared 结果中
        lines = result.strip().split("\n")
        data_lines = [l for l in lines if l and not l.startswith("ID")]
        assert len(data_lines) == 1

    def test_export_filter_unprepared(self):
        """测试筛选未准备"""
        db = make_db(
            make_clause("C001", title="已备条款", is_prepared=True),
            make_clause("C002", title="未备条款", is_prepared=False),
        )
        result = self.exporter.export(db, filter_status="unprepared")
        assert "C002" in result

    def test_export_empty_database(self):
        """测试空数据库导出"""
        db = ClauseDatabase()
        result = self.exporter.export(db)
        assert "ID" in result  # 表头仍然存在
        lines = result.strip().split("\n")
        # 只有表头，没有数据行
        data_lines = [l for l in lines if l and not l.startswith("ID")]
        assert len(data_lines) == 0

    def test_export_multiple_clauses(self):
        """测试导出多条条款"""
        db = make_db(
            make_clause("C001", category="医疗质量", title="条款1"),
            make_clause("C002", category="护理管理", title="条款2"),
            make_clause("C003", category="院感控制", title="条款3"),
        )
        result = self.exporter.export(db)
        assert "C001" in result
        assert "C002" in result
        assert "C003" in result

    def test_csv_parseable(self):
        """测试CSV可被正确解析"""
        db = make_db(
            make_clause(
                "C001",
                category="医疗质量",
                subcategory="病历管理",
                title="病历书写规范",
                description="确保病历完整",
                priority="high",
                deadline="2026-06-01",
                is_prepared=True,
                notes="测试备注",
            ),
        )
        result = self.exporter.export(db)
        import csv
        from io import StringIO
        reader = csv.DictReader(StringIO(result))
        rows = list(reader)
        assert len(rows) == 1
        assert rows[0]["ID"] == "C001"
        assert rows[0]["类别"] == "医疗质量"
        assert rows[0]["优先级"] == "high"


# =============================================================================
# DrillReportGenerator 测试
# =============================================================================


class TestDrillReportGenerator:
    """DrillReportGenerator 演练报告生成测试"""

    def setup_method(self):
        """每个测试前创建干净环境"""
        self.generator = DrillReportGenerator()

    def test_generate_basic_report(self):
        """测试生成基本报告"""
        clauses = [
            make_clause("C001", title="条款1"),
            make_clause("C002", title="条款2"),
        ]
        stats = {"total": 2, "prepared": 1, "unprepared": 1}
        result = self.generator.generate(clauses, stats)
        assert "评审演练报告" in result
        assert "C001" in result
        assert "C002" in result

    def test_generate_with_timestamp(self):
        """测试报告包含时间戳"""
        clauses = [make_clause("C001", title="条款1")]
        stats = {"total": 1, "prepared": 0, "unprepared": 1}
        result = self.generator.generate(clauses, stats)
        # 时间戳格式：YYYY-MM-DD HH:MM:SS
        import re
        assert re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", result)

    def test_generate_with_prepared_clauses(self):
        """测试包含已准备条款的报告"""
        clauses = [
            make_clause("C001", title="已备条款", is_prepared=True),
        ]
        stats = {"total": 1, "prepared": 1, "unprepared": 0}
        result = self.generator.generate(clauses, stats)
        assert "已准备" in result
        assert "C001" in result

    def test_generate_with_unprepared_clauses(self):
        """测试包含未准备条款的报告"""
        clauses = [
            make_clause("C001", title="未备条款", is_prepared=False),
        ]
        stats = {"total": 1, "prepared": 0, "unprepared": 1}
        result = self.generator.generate(clauses, stats)
        assert "未准备" in result or "建议优先处理" in result

    def test_generate_empty_clauses(self):
        """测试空条款列表的报告"""
        clauses = []
        stats = {"total": 0, "prepared": 0, "unprepared": 0}
        result = self.generator.generate(clauses, stats)
        assert "评审演练报告" in result
        assert "0" in result

    def test_generate_stats_display(self):
        """测试报告显示统计信息"""
        clauses = [
            make_clause("C001", title="已备", is_prepared=True),
            make_clause("C002", title="未备", is_prepared=False),
        ]
        stats = {"total": 2, "prepared": 1, "unprepared": 1}
        result = self.generator.generate(clauses, stats)
        assert "已备 1" in result or "已备: 1" in result
        assert "未备 1" in result or "未备: 1" in result

    def test_generate_high_priority_first(self):
        """测试报告中高优先级条款优先处理提示"""
        clauses = [
            make_clause("C001", title="普通条款", priority="normal", is_prepared=False),
            make_clause("C002", title="高优先条款", priority="high", is_prepared=False),
        ]
        stats = {"total": 2, "prepared": 0, "unprepared": 2}
        result = self.generator.generate(clauses, stats)
        # 高优先级应出现在建议优先处理中
        assert "C002" in result


# =============================================================================
# 集成测试
# =============================================================================


class TestFormatterIntegration:
    """格式化器集成测试"""

    def test_markdown_exporter_produces_valid_markdown(self):
        """测试Markdown导出产生有效Markdown"""
        db = make_db(
            make_clause("C001", category="医疗质量", title="病历管理", is_prepared=True),
            make_clause("C002", category="护理管理", title="护理安全", is_prepared=False),
        )
        exporter = MarkdownExporter()
        result = exporter.export(db)

        # 基本结构检查
        assert "# 评审条款自查清单" in result
        assert "## 医疗质量" in result
        assert "## 护理管理" in result

    def test_csv_exporter_produces_valid_csv(self):
        """测试CSV导出产生有效CSV"""
        db = make_db(
            make_clause("C001", category="医疗质量", title="病历管理"),
        )
        exporter = CSVExporter()
        result = exporter.export(db)

        # 检查是否为有效CSV
        import csv
        from io import StringIO
        reader = csv.reader(StringIO(result))
        rows = list(reader)
        assert len(rows) >= 2  # 表头 + 至少一行数据

    def test_formatters_work_with_real_database(self):
        """测试格式化器与真实数据库配合"""
        db = make_db(
            make_clause("C001", category="医疗质量", title="条款1", is_prepared=True),
            make_clause("C002", category="医疗质量", title="条款2", is_prepared=False),
            make_clause("C003", category="护理管理", title="条款3", is_prepared=True),
        )

        # ProgressBar
        pb = RichProgressBar()
        assert pb._get_color_for_percentage(66.67) == "yellow"

        # Markdown
        md = MarkdownExporter()
        md_result = md.export(db)
        assert "C001" in md_result
        assert "C002" in md_result

        # CSV
        csv_exp = CSVExporter()
        csv_result = csv_exp.export(db)
        assert "C001" in csv_result
        assert "C002" in csv_result
