"""JSON 加载器单元测试"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from loader import (
    load_clauses_from_json,
    LoaderError,
    FileNotFoundError_,
    JSONFormatError,
    SchemaValidationError,
)


class TestLoadClausesFromJson:
    """load_clauses_from_json 函数测试"""

    def test_load_valid_json(self):
        """测试加载有效的 JSON 文件"""
        data = {
            "metadata": {"name": "三级医院评审", "version": "2020"},
            "clauses": [
                {
                    "id": "C001",
                    "category": "医疗质量",
                    "subcategory": "病历管理",
                    "title": "病历书写规范",
                    "description": "确保病历书写及时、完整、准确",
                    "priority": "high",
                    "deadline": "2026-06-01",
                    "notes": "重点关注",
                    "is_prepared": True,
                },
                {
                    "id": "C002",
                    "category": "护理管理",
                    "subcategory": "护理安全",
                    "title": "患者身份识别",
                    "description": "严格执行患者身份识别制度",
                },
            ],
        }

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f)
            temp_path = f.name

        try:
            db = load_clauses_from_json(temp_path)
            assert db.total_count() == 2
            assert db.metadata["name"] == "三级医院评审"

            clause1 = db.get_clause("C001")
            assert clause1 is not None
            assert clause1.priority == "high"
            assert clause1.deadline == "2026-06-01"
            assert clause1.is_prepared is True

            clause2 = db.get_clause("C002")
            assert clause2 is not None
            assert clause2.priority == "normal"  # 默认值
            assert clause2.is_prepared is False  # 默认值
            assert clause2.notes == ""  # 默认值
        finally:
            Path(temp_path).unlink()

    def test_file_not_found(self):
        """测试文件不存在时抛出 FileNotFoundError_"""
        try:
            load_clauses_from_json("/nonexistent/path/clauses.json")
            assert False, "应抛出 FileNotFoundError_"
        except FileNotFoundError_ as e:
            assert "条款文件不存在" in str(e)

    def test_invalid_json_format(self):
        """测试 JSON 格式错误"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            f.write("{ invalid json content }")
            temp_path = f.name

        try:
            load_clauses_from_json(temp_path)
            assert False, "应抛出 JSONFormatError"
        except JSONFormatError as e:
            assert "JSON 解析失败" in str(e)
        finally:
            Path(temp_path).unlink()

    def test_root_must_be_dict(self):
        """测试根对象必须是字典"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(["not", "a", "dict"], f)
            temp_path = f.name

        try:
            load_clauses_from_json(temp_path)
            assert False, "应抛出 JSONFormatError"
        except JSONFormatError as e:
            assert "根对象必须是字典" in str(e)
        finally:
            Path(temp_path).unlink()

    def test_clauses_must_be_array(self):
        """测试 clauses 必须是数组"""
        data = {"clauses": {"not": "an array"}, "metadata": {}}

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f)
            temp_path = f.name

        try:
            load_clauses_from_json(temp_path)
            assert False, "应抛出 JSONFormatError"
        except JSONFormatError as e:
            assert "clauses 必须是数组" in str(e)
        finally:
            Path(temp_path).unlink()

    def test_missing_required_field(self):
        """测试缺少必需字段时抛出 SchemaValidationError"""
        data = {
            "clauses": [
                {
                    "id": "C001",
                    # 缺少 category, subcategory, title, description
                }
            ],
            "metadata": {},
        }

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f)
            temp_path = f.name

        try:
            load_clauses_from_json(temp_path)
            assert False, "应抛出 SchemaValidationError"
        except SchemaValidationError as e:
            assert "解析失败" in str(e)
        finally:
            Path(temp_path).unlink()

    def test_empty_clauses_array(self):
        """测试空 clauses 数组"""
        data = {"clauses": [], "metadata": {"name": "空数据库测试"}}

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f)
            temp_path = f.name

        try:
            db = load_clauses_from_json(temp_path)
            assert db.total_count() == 0
            assert db.metadata["name"] == "空数据库测试"
        finally:
            Path(temp_path).unlink()

    def test_priority_default_and_normalization(self):
        """测试优先级默认值和规范化"""
        data = {
            "clauses": [
                {
                    "id": "C001",
                    "category": "c",
                    "subcategory": "s",
                    "title": "t",
                    "description": "d",
                    # 无 priority 字段，应默认为 normal
                },
                {
                    "id": "C002",
                    "category": "c",
                    "subcategory": "s",
                    "title": "t",
                    "description": "d",
                    "priority": "HIGH",  # 应转为小写
                },
                {
                    "id": "C003",
                    "category": "c",
                    "subcategory": "s",
                    "title": "t",
                    "description": "d",
                    "priority": "invalid",  # 无效值，应默认为 normal
                },
            ],
            "metadata": {},
        }

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f)
            temp_path = f.name

        try:
            db = load_clauses_from_json(temp_path)
            assert db.get_clause("C001").priority == "normal"
            assert db.get_clause("C002").priority == "high"
            assert db.get_clause("C003").priority == "normal"
        finally:
            Path(temp_path).unlink()

    def test_is_prepared_default_false(self):
        """测试 is_prepared 默认为 False"""
        data = {
            "clauses": [
                {
                    "id": "C001",
                    "category": "c",
                    "subcategory": "s",
                    "title": "t",
                    "description": "d",
                    # 无 is_prepared 字段
                },
            ],
            "metadata": {},
        }

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f)
            temp_path = f.name

        try:
            db = load_clauses_from_json(temp_path)
            assert db.get_clause("C001").is_prepared is False
        finally:
            Path(temp_path).unlink()

    def test_metadata_defaults(self):
        """测试 metadata 缺失时默认为空字典"""
        data = {
            "clauses": [
                {
                    "id": "C001",
                    "category": "c",
                    "subcategory": "s",
                    "title": "t",
                    "description": "d",
                },
            ],
            # 无 metadata 字段
        }

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f)
            temp_path = f.name

        try:
            db = load_clauses_from_json(temp_path)
            assert db.metadata == {}
        finally:
            Path(temp_path).unlink()

    def test_clause_item_field_types(self):
        """测试条款各项字段类型正确转换"""
        data = {
            "clauses": [
                {
                    "id": "C001",
                    "category": "医疗质量",
                    "subcategory": "病历管理",
                    "title": "病历书写规范",
                    "description": "确保病历书写及时、完整、准确",
                    "priority": "normal",
                    "deadline": "2026-12-31",
                    "notes": "需要注意时效性",
                    "is_prepared": False,
                },
            ],
            "metadata": {},
        }

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f)
            temp_path = f.name

        try:
            db = load_clauses_from_json(temp_path)
            clause = db.get_clause("C001")
            assert isinstance(clause.id, str)
            assert isinstance(clause.category, str)
            assert isinstance(clause.title, str)
            assert isinstance(clause.description, str)
            assert isinstance(clause.is_prepared, bool)
            assert isinstance(clause.priority, str)
            assert clause.deadline == "2026-12-31"
            assert clause.notes == "需要注意时效性"
        finally:
            Path(temp_path).unlink()
