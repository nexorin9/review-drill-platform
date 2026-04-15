"""ClauseItem 和 ClauseDatabase 数据模型单元测试"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from models import ClauseItem, ClauseDatabase


class TestClauseItem:
    """ClauseItem 数据类测试"""

    def test_create_minimal_clause(self):
        """测试创建最小化条款（仅必需字段）"""
        clause = ClauseItem(
            id="C001",
            category="医疗质量",
            subcategory="病历管理",
            title="病历书写规范",
            description="确保病历书写及时、完整、准确",
        )
        assert clause.id == "C001"
        assert clause.category == "医疗质量"
        assert clause.subcategory == "病历管理"
        assert clause.title == "病历书写规范"
        assert clause.description == "确保病历书写及时、完整、准确"
        assert clause.is_prepared is False
        assert clause.priority == "normal"
        assert clause.deadline is None
        assert clause.notes == ""

    def test_create_full_clause(self):
        """测试创建完整条款（含所有字段）"""
        clause = ClauseItem(
            id="C002",
            category="护理管理",
            subcategory="护理安全",
            title="患者身份识别",
            description="严格执行患者身份识别制度",
            is_prepared=True,
            priority="high",
            deadline="2026-06-01",
            notes="已通过护理部检查",
        )
        assert clause.id == "C002"
        assert clause.is_prepared is True
        assert clause.priority == "high"
        assert clause.deadline == "2026-06-01"
        assert clause.notes == "已通过护理部检查"

    def test_priority_normalization(self):
        """测试优先级规范化（__post_init__）"""
        # 大写转小写
        clause = ClauseItem(
            id="C003",
            category="院感控制",
            subcategory="消毒隔离",
            title="手卫生管理",
            description="加强手卫生管理",
            priority="HIGH",
        )
        assert clause.priority == "high"

        # 无效优先级默认为 normal
        clause2 = ClauseItem(
            id="C004",
            category="院感控制",
            subcategory="消毒隔离",
            title="环境监测",
            description="定期进行环境监测",
            priority="invalid_priority",
        )
        assert clause2.priority == "normal"

    def test_is_prepared_bool_conversion(self):
        """测试 is_prepared 布尔转换"""
        # 字符串 "true" 应转为 True
        clause = ClauseItem(
            id="C005",
            category="药品管理",
            subcategory="处方管理",
            title="处方审核",
            description="加强处方审核",
            is_prepared="true",  # 传入字符串
        )
        assert clause.is_prepared is True

        # 数字 1 应转为 True
        clause2 = ClauseItem(
            id="C006",
            category="药品管理",
            subcategory="处方管理",
            title="合理用药",
            description="促进合理用药",
            is_prepared=1,
        )
        assert clause2.is_prepared is True

        # 数字 0 应转为 False
        clause3 = ClauseItem(
            id="C007",
            category="药品管理",
            subcategory="药品库存",
            title="库存盘点",
            description="定期进行药品库存盘点",
            is_prepared=0,
        )
        assert clause3.is_prepared is False


class TestClauseDatabase:
    """ClauseDatabase 总类测试"""

    def test_create_empty_database(self):
        """测试创建空条款库"""
        db = ClauseDatabase()
        assert db.total_count() == 0
        assert db.prepared_count() == 0
        assert db.unprepared_count() == 0
        assert db.preparation_rate() == 0.0

    def test_add_clause(self):
        """测试添加条款"""
        db = ClauseDatabase()
        clause = ClauseItem(
            id="C001",
            category="医疗质量",
            subcategory="病历管理",
            title="病历书写规范",
            description="确保病历书写及时、完整、准确",
        )
        db.add_clause(clause)
        assert db.total_count() == 1
        assert db.clauses[0].id == "C001"

    def test_get_clause(self):
        """测试根据ID获取条款"""
        db = ClauseDatabase()
        clause1 = ClauseItem(
            id="C001",
            category="医疗质量",
            subcategory="病历管理",
            title="病历书写规范",
            description="确保病历书写及时、完整、准确",
        )
        clause2 = ClauseItem(
            id="C002",
            category="护理管理",
            subcategory="护理安全",
            title="患者身份识别",
            description="严格执行患者身份识别制度",
        )
        db.add_clause(clause1)
        db.add_clause(clause2)

        found = db.get_clause("C001")
        assert found is not None
        assert found.id == "C001"
        assert found.title == "病历书写规范"

        not_found = db.get_clause("C999")
        assert not_found is None

    def test_get_by_category(self):
        """测试按类别筛选"""
        db = ClauseDatabase()
        db.add_clause(ClauseItem(
            id="C001", category="医疗质量", subcategory="病历管理",
            title="t1", description="d1"
        ))
        db.add_clause(ClauseItem(
            id="C002", category="护理管理", subcategory="护理安全",
            title="t2", description="d2"
        ))
        db.add_clause(ClauseItem(
            id="C003", category="医疗质量", subcategory="临床路径",
            title="t3", description="d3"
        ))

        quality_clauses = db.get_by_category("医疗质量")
        assert len(quality_clauses) == 2
        assert all(c.category == "医疗质量" for c in quality_clauses)

    def test_get_by_status(self):
        """测试按准备状态筛选"""
        db = ClauseDatabase()
        db.add_clause(ClauseItem(
            id="C001", category="c", subcategory="s",
            title="t", description="d", is_prepared=True
        ))
        db.add_clause(ClauseItem(
            id="C002", category="c", subcategory="s",
            title="t", description="d", is_prepared=False
        ))

        prepared = db.get_by_status(True)
        assert len(prepared) == 1
        assert prepared[0].id == "C001"

        unprepared = db.get_by_status(False)
        assert len(unprepared) == 1
        assert unprepared[0].id == "C002"

    def test_get_prepared_and_unprepared(self):
        """测试便捷方法 get_prepared() 和 get_unprepared()"""
        db = ClauseDatabase()
        db.add_clause(ClauseItem(
            id="C001", category="c", subcategory="s",
            title="t", description="d", is_prepared=True
        ))
        db.add_clause(ClauseItem(
            id="C002", category="c", subcategory="s",
            title="t", description="d", is_prepared=False
        ))
        db.add_clause(ClauseItem(
            id="C003", category="c", subcategory="s",
            title="t", description="d", is_prepared=True
        ))

        assert len(db.get_prepared()) == 2
        assert len(db.get_unprepared()) == 1

    def test_preparation_rate(self):
        """测试准备率计算"""
        db = ClauseDatabase()
        assert db.preparation_rate() == 0.0

        db.add_clause(ClauseItem(
            id="C001", category="c", subcategory="s",
            title="t", description="d", is_prepared=True
        ))
        db.add_clause(ClauseItem(
            id="C002", category="c", subcategory="s",
            title="t", description="d", is_prepared=False
        ))
        # 1/2 = 50%
        assert db.preparation_rate() == 50.0

        db.add_clause(ClauseItem(
            id="C003", category="c", subcategory="s",
            title="t", description="d", is_prepared=True
        ))
        # 2/3 ≈ 66.67%
        assert abs(db.preparation_rate() - 66.67) < 0.01
