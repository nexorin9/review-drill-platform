"""CLI 集成测试"""
import sys
import json
import tempfile
from pathlib import Path
from click.testing import CliRunner

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.cli.main import cli


# 默认进度文件路径（用于清理）
DEFAULT_STORAGE_PATH = Path(__file__).parent.parent / "data" / "progress.json"
DEFAULT_HISTORY_PATH = Path(__file__).parent.parent / "data" / "drill_history.json"


def clear_progress_files():
    """清除进度文件以确保测试隔离"""
    try:
        if DEFAULT_STORAGE_PATH.exists():
            DEFAULT_STORAGE_PATH.unlink()
    except Exception:
        pass
    try:
        if DEFAULT_HISTORY_PATH.exists():
            DEFAULT_HISTORY_PATH.unlink()
    except Exception:
        pass


def create_test_data_file(tmp_path, clauses_data):
    """创建测试用条款数据文件"""
    data_file = tmp_path / "test_clauses.json"
    data_file.write_text(json.dumps(clauses_data, ensure_ascii=False), encoding="utf-8")
    return data_file


def create_minimal_test_data(tmp_path):
    """创建最小测试数据"""
    return create_test_data_file(tmp_path, {
        "metadata": {"name": "测试评审", "version": "1.0"},
        "clauses": [
            {
                "id": "C001",
                "category": "医疗质量",
                "subcategory": "病历管理",
                "title": "病历书写规范",
                "description": "确保病历书写及时、完整、准确",
                "priority": "high",
                "deadline": "2026-12-31",
                "is_prepared": False,
            },
            {
                "id": "C002",
                "category": "护理管理",
                "subcategory": "护理安全",
                "title": "患者身份识别",
                "description": "严格执行患者身份识别制度",
                "priority": "normal",
                "is_prepared": True,
            },
            {
                "id": "C003",
                "category": "院感控制",
                "subcategory": "消毒隔离",
                "title": "手卫生管理",
                "description": "加强手卫生管理",
                "priority": "low",
                "is_prepared": False,
            },
        ],
    })


class TestCLIStatsCommand:
    """stats 命令集成测试"""

    def test_stats_displays_progress(self, tmp_path):
        """测试 stats 命令显示进度"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(cli, ["--data-path", str(data_file), "stats"])
        assert result.exit_code == 0
        assert "评审" in result.output or "进度" in result.output

    def test_stats_shows_categories(self, tmp_path):
        """测试 stats 显示分类统计"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(cli, ["--data-path", str(data_file), "stats"])
        assert result.exit_code == 0
        assert "医疗质量" in result.output or "护理管理" in result.output

    def test_stats_no_error_on_empty_db(self, tmp_path):
        """测试 stats 在空数据库时不报错"""
        data_file = create_test_data_file(tmp_path, {
            "metadata": {},
            "clauses": [],
        })
        runner = CliRunner()
        result = runner.invoke(cli, ["--data-path", str(data_file), "stats"])
        # 应该正常退出，不崩溃
        assert result.exit_code == 0


class TestCLIListCommand:
    """list 命令集成测试"""

    def test_list_shows_all_clauses(self, tmp_path):
        """测试 list 显示所有条款"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        # Pass --data-path after subcommand name so the subcommand uses it
        result = runner.invoke(cli, ["list", "--data-path", str(data_file)])
        assert result.exit_code == 0
        # 检查输出包含条款标题
        assert "病历书写规范" in result.output  # C001
        assert "患者身份识别" in result.output  # C002
        assert "手卫生管理" in result.output  # C003

    def test_list_filter_category(self, tmp_path):
        """测试 list 按类别筛选"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(cli, ["list", "--data-path", str(data_file), "--category", "医疗质量"])
        assert result.exit_code == 0
        # C001 属于医疗质量，应该显示
        assert "病历书写规范" in result.output
        # C002 属于护理管理，不应该显示
        assert "患者身份识别" not in result.output

    def test_list_filter_prepared(self, tmp_path):
        """测试 list 筛选已准备条款"""
        clear_progress_files()  # 清除进度文件以确保测试隔离
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(cli, ["list", "--data-path", str(data_file), "--prepared"])
        assert result.exit_code == 0
        assert "患者身份识别" in result.output  # C002 is_prepared=True

    def test_list_filter_unprepared(self, tmp_path):
        """测试 list 筛选未准备条款"""
        clear_progress_files()  # 清除进度文件以确保测试隔离
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(cli, ["list", "--data-path", str(data_file), "--unprepared"])
        assert result.exit_code == 0
        assert "病历书写规范" in result.output or "手卫生管理" in result.output  # 至少有一个未准备

    def test_list_filter_priority(self, tmp_path):
        """测试 list 按优先级筛选"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(cli, ["list", "--data-path", str(data_file), "--priority", "high"])
        assert result.exit_code == 0
        assert "病历书写规范" in result.output  # C001 是 high priority


class TestCLIDrillCommand:
    """drill 命令集成测试"""

    def test_drill_extracts_clauses(self, tmp_path):
        """测试 drill 抽取条款"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(cli, ["--data-path", str(data_file), "drill", "-n", "2"])
        assert result.exit_code == 0
        # 应该显示抽取结果
        assert "抽取" in result.output or "C00" in result.output

    def test_drill_with_strategy(self, tmp_path):
        """测试 drill 使用不同策略"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(cli, ["--data-path", str(data_file), "drill", "-n", "2", "-s", "high_priority"])
        assert result.exit_code == 0

    def test_drill_generates_report(self, tmp_path):
        """测试 drill 生成报告"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(cli, ["--data-path", str(data_file), "drill", "-n", "2"])
        assert result.exit_code == 0
        assert "报告" in result.output or "演练" in result.output


class TestCLIExportCommand:
    """export 命令集成测试"""

    def test_export_markdown(self, tmp_path):
        """测试导出 Markdown 格式"""
        data_file = create_minimal_test_data(tmp_path)
        output_file = tmp_path / "output.md"
        runner = CliRunner()
        result = runner.invoke(cli, [
            "--data-path", str(data_file),
            "export",
            "-f", "markdown",
            "-o", str(output_file),
        ])
        assert result.exit_code == 0
        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert "评审条款自查清单" in content

    def test_export_csv(self, tmp_path):
        """测试导出 CSV 格式"""
        data_file = create_minimal_test_data(tmp_path)
        output_file = tmp_path / "output.csv"
        runner = CliRunner()
        result = runner.invoke(cli, [
            "--data-path", str(data_file),
            "export",
            "-f", "csv",
            "-o", str(output_file),
        ])
        assert result.exit_code == 0
        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert "ID" in content
        assert "C001" in content

    def test_export_json(self, tmp_path):
        """测试导出 JSON 格式"""
        data_file = create_minimal_test_data(tmp_path)
        output_file = tmp_path / "output.json"
        runner = CliRunner()
        result = runner.invoke(cli, [
            "--data-path", str(data_file),
            "export",
            "-f", "json",
            "-o", str(output_file),
        ])
        assert result.exit_code == 0
        assert output_file.exists()

    def test_export_filter_prepared(self, tmp_path):
        """测试导出筛选已准备"""
        data_file = create_minimal_test_data(tmp_path)
        output_file = tmp_path / "output.md"
        runner = CliRunner()
        result = runner.invoke(cli, [
            "--data-path", str(data_file),
            "export",
            "-f", "markdown",
            "-o", str(output_file),
            "--filter", "prepared",
        ])
        assert result.exit_code == 0

    def test_export_requires_output(self, tmp_path):
        """测试 export 需要指定输出文件"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(cli, [
            "--data-path", str(data_file),
            "export",
            "-f", "markdown",
        ])
        assert result.exit_code != 0


class TestCLIPrepareCommand:
    """prepare 命令集成测试"""

    def test_prepare_single_clause(self, tmp_path):
        """测试标记单个条款为已准备"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(cli, ["--data-path", str(data_file), "prepare", "C001"])
        assert result.exit_code == 0
        assert "已准备" in result.output or "C001" in result.output

    def test_prepare_multiple_clauses(self, tmp_path):
        """测试标记多个条款为已准备"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(cli, ["--data-path", str(data_file), "prepare", "C001", "C003"])
        assert result.exit_code == 0

    def test_prepare_nonexistent_clause(self, tmp_path):
        """测试标记不存在的条款"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(cli, ["--data-path", str(data_file), "prepare", "C999"])
        # 应该不崩溃，但可能显示错误
        assert result.exit_code == 0 or "不存在" in result.output


class TestCLIUnprepareCommand:
    """unprepare 命令集成测试"""

    def test_unprepare_single_clause(self, tmp_path):
        """测试标记单个条款为未准备"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(cli, ["--data-path", str(data_file), "unprepare", "C002"])
        assert result.exit_code == 0
        assert "未准备" in result.output or "C002" in result.output


class TestCLIVersionAndInfo:
    """版本和信息命令测试"""

    def test_version_flag(self):
        """测试 --version 选项"""
        runner = CliRunner()
        result = runner.invoke(cli, ["--version"])
        assert result.exit_code == 0
        # 应该显示版本信息
        assert "v" in result.output or "评审" in result.output

    def test_info_flag(self):
        """测试 --info 选项"""
        runner = CliRunner()
        result = runner.invoke(cli, ["--info"])
        assert result.exit_code == 0
        assert "Python" in result.output


class TestCLIErrorHandling:
    """CLI 错误处理测试"""

    def test_nonexistent_data_file(self):
        """测试不存在的文件"""
        runner = CliRunner()
        result = runner.invoke(cli, ["--data-path", "/nonexistent/file.json", "stats"])
        assert result.exit_code != 0

    def test_invalid_json(self, tmp_path):
        """测试无效 JSON 文件"""
        bad_file = tmp_path / "bad.json"
        bad_file.write_text("{ invalid json }", encoding="utf-8")
        runner = CliRunner()
        result = runner.invoke(cli, ["--data-path", str(bad_file), "stats"])
        assert result.exit_code != 0


class TestCLIHelp:
    """CLI 帮助信息测试"""

    def test_main_help(self):
        """测试主帮助信息"""
        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "评审" in result.output or "沙盘" in result.output

    def test_subcommand_help(self):
        """测试子命令帮助信息"""
        runner = CliRunner()
        result = runner.invoke(cli, ["stats", "--help"])
        assert result.exit_code == 0


class TestCLIStatsEdgeCases:
    """stats 命令边缘情况测试"""

    def test_stats_with_past_review_date(self, tmp_path):
        """测试 stats 显示已过期评审日期"""
        # 创建配置文件中设置过去日期
        config_file = tmp_path / "config.yaml"
        config_file.write_text(
            "review_date: '2020-01-01'\n"
            "review_name: '测试评审'\n",
            encoding="utf-8",
        )
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["--data-path", str(data_file), "--verbose", "stats"],
        )
        # 不应崩溃
        assert result.exit_code == 0

    def test_stats_no_review_date_configured(self, tmp_path, monkeypatch):
        """测试 stats 未设置评审日期"""
        # 创建一个没有 review_date 的配置
        import tempfile
        import os

        # 使用空配置测试默认行为
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["--data-path", str(data_file), "stats"],
        )
        assert result.exit_code == 0


class TestCLIDrillEdgeCases:
    """drill 命令边缘情况测试"""

    def test_drill_with_high_count(self, tmp_path):
        """测试 drill 抽取数量大于可用条款"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        # 只有3条条款，请求10条
        result = runner.invoke(
            cli,
            ["--data-path", str(data_file), "drill", "-n", "10"],
        )
        # 应该返回所有可用条款，不崩溃
        assert result.exit_code == 0

    def test_drill_no_matching_clauses(self, tmp_path):
        """测试 drill 没有符合条件条款"""
        data_file = create_test_data_file(
            tmp_path,
            {
                "metadata": {"name": "测试"},
                "clauses": [
                    {
                        "id": "C001",
                        "category": "医疗质量",
                        "subcategory": "病历管理",
                        "title": "病历书写规范",
                        "description": "测试",
                        "priority": "high",
                        "is_prepared": False,
                    },
                ],
            },
        )
        runner = CliRunner()
        # 请求已准备条款，但只有未准备条款
        result = runner.invoke(
            cli,
            [
                "--data-path",
                str(data_file),
                "drill",
                "-n",
                "5",
                "--exclude-prepared",
            ],
        )
        assert result.exit_code == 0


class TestCLIListEdgeCases:
    """list 命令边缘情况测试"""

    def test_list_invalid_category(self, tmp_path):
        """测试 list 无效类别"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["--data-path", str(data_file), "list", "--category", "不存在的类别"],
        )
        # 应该正常返回空结果
        assert result.exit_code == 0

    def test_list_invalid_priority(self, tmp_path):
        """测试 list 无效优先级"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["--data-path", str(data_file), "list", "--priority", "invalid"],
        )
        # 无效优先级被 Click 验证拒绝
        assert result.exit_code != 0


class TestCLIExportEdgeCases:
    """export 命令边缘情况测试"""

    def test_export_empty_filter(self, tmp_path):
        """测试 export 筛选空结果"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "--data-path",
                str(data_file),
                "export",
                "-f",
                "markdown",
                "-o",
                str(tmp_path / "out.md"),
                "--filter",
                "prepared",
            ],
        )
        assert result.exit_code == 0

    def test_export_invalid_format(self, tmp_path):
        """测试 export 无效格式"""
        data_file = create_minimal_test_data(tmp_path)
        runner = CliRunner()
        result = runner.invoke(
            cli,
            [
                "--data-path",
                str(data_file),
                "export",
                "-f",
                "invalid_format",
                "-o",
                str(tmp_path / "out.txt"),
            ],
        )
        # 应该失败
        assert result.exit_code != 0
