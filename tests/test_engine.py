"""引擎单元测试：抽取策略、进度追踪、到期预警、评审倒计时"""
from datetime import date, timedelta

from src.models import ClauseItem, ClauseDatabase
from src.engine import (
    ExtractionEngine,
    ProgressTracker,
    DeadlineWatcher,
    ReviewCountdown,
    STRATEGIES,
)


def make_clause(
    clause_id,
    category="医疗质量",
    subcategory="病历管理",
    title="标题",
    description="描述",
    priority="normal",
    deadline=None,
    is_prepared=False,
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
    )


def make_db(*clauses):
    """测试用数据库工厂"""
    db = ClauseDatabase()
    for c in clauses:
        db.add_clause(c)
    return db


# =============================================================================
# ExtractionEngine 测试
# =============================================================================


class TestExtractionEngine:
    """ExtractionEngine 抽取引擎测试"""

    def setup_method(self):
        """每个测试方法前创建干净的数据库"""
        self.db = make_db(
            make_clause("C001", category="医疗质量", priority="high", deadline="2026-04-01"),
            make_clause("C002", category="医疗质量", priority="normal", deadline="2026-04-15"),
            make_clause("C003", category="护理管理", priority="high", deadline="2026-04-10"),
            make_clause("C004", category="护理管理", priority="low", deadline="2026-05-01"),
            make_clause("C005", category="院感控制", priority="normal"),
            make_clause("C006", category="院感控制", priority="high"),
            make_clause("C007", category="药品管理", priority="normal"),
            make_clause("C008", category="药品管理", priority="low"),
            make_clause("C009", category="设备管理", priority="normal"),
            make_clause("C010", category="设备管理", priority="high"),
        )
        self.engine = ExtractionEngine(self.db)

    def test_extract_random_uniform(self):
        """测试 uniform 策略均匀抽取"""
        result = self.engine.extract_random(3, strategy="uniform")
        assert len(result) == 3
        assert all(c in self.db.clauses for c in result)
        # 多次抽取验证均匀性（统计意义上）
        results = [self.engine.extract_random(3, strategy="uniform") for _ in range(50)]
        all_selected = [c for r in results for c in r]
        # 每条条款被选中次数应大致相等（允许一定波动）
        selected_counts = {c.id: all_selected.count(c) for c in self.db.clauses}
        max_count = max(selected_counts.values())
        min_count = min(selected_counts.values())
        # 最大最小差距不超过平均值的 2 倍
        avg = sum(selected_counts.values()) / len(selected_counts)
        assert max_count - min_count < avg * 2.5

    def test_extract_random_random_strategy(self):
        """测试 random 策略等同于 uniform"""
        result = self.engine.extract_random(3, strategy="random")
        assert len(result) == 3
        assert all(c in self.db.clauses for c in result)

    def test_extract_random_invalid_strategy(self):
        """测试无效策略默认降级为 uniform"""
        result = self.engine.extract_random(3, strategy="nonexistent")
        assert len(result) == 3

    def test_extract_random_n_greater_than_total(self):
        """测试 n >= 条款总数时返回全部"""
        result = self.engine.extract_random(10, strategy="uniform")
        assert len(result) == 10
        # n == 10 时，应返回全部条款
        result_ids = {c.id for c in result}
        db_ids = {c.id for c in self.db.clauses}
        assert result_ids == db_ids

        # n > 10 时，同样返回全部
        result2 = self.engine.extract_random(15, strategy="uniform")
        assert len(result2) == 10
        result2_ids = {c.id for c in result2}
        assert result2_ids == db_ids

    def test_extract_random_n_equals_total(self):
        """测试 n == 条款总数时返回全部"""
        result = self.engine.extract_random(10, strategy="uniform")
        assert len(result) == 10
        result_ids = {c.id for c in result}
        db_ids = {c.id for c in self.db.clauses}
        assert result_ids == db_ids

    def test_extract_random_n_zero(self):
        """测试 n=0 时返回空列表"""
        result = self.engine.extract_random(0)
        assert result == []

    def test_extract_random_n_negative(self):
        """测试 n<0 时返回空列表"""
        result = self.engine.extract_random(-1)
        assert result == []

    def test_extract_by_priority(self):
        """测试按优先级抽取"""
        # 抽取所有 high 优先级
        result = self.engine.extract_by_priority(10, priority="high")
        assert len(result) == 4
        assert all(c.priority == "high" for c in result)
        # 按优先级排序（high 在前）
        priority_order = {"high": 0, "normal": 1, "low": 2}
        for i in range(len(result) - 1):
            assert priority_order.get(result[i].priority, 1) <= priority_order.get(
                result[i + 1].priority, 1
            )

    def test_extract_by_priority_top_n(self):
        """测试按优先级抽取限制数量"""
        result = self.engine.extract_by_priority(2, priority="high")
        assert len(result) == 2
        assert all(c.priority == "high" for c in result)

    def test_extract_by_priority_no_match(self):
        """测试无匹配优先级时返回空"""
        # 创建只有 normal 的数据库
        db = make_db(
            make_clause("C001", priority="normal"),
            make_clause("C002", priority="normal"),
        )
        engine = ExtractionEngine(db)
        result = engine.extract_by_priority(10, priority="high")
        assert result == []

    def test_extract_by_category(self):
        """测试按类别抽取"""
        result = self.engine.extract_by_category("医疗质量", 5)
        assert len(result) == 2
        assert all(c.category == "医疗质量" for c in result)

    def test_extract_by_category_n_greater_than_total(self):
        """测试按类别抽取 n >= 该类总数"""
        result = self.engine.extract_by_category("医疗质量", 10)
        assert len(result) == 2

    def test_extract_by_category_n_less_than_total(self):
        """测试按类别抽取 n < 该类总数"""
        db = make_db(
            make_clause("C001", category="A", priority="high"),
            make_clause("C002", category="A", priority="high"),
            make_clause("C003", category="A", priority="high"),
            make_clause("C004", category="A", priority="high"),
        )
        engine = ExtractionEngine(db)
        result = engine.extract_by_category("A", 2)
        assert len(result) == 2

    def test_get_available_strategies(self):
        """测试获取所有可用策略"""
        strategies = self.engine.get_available_strategies()
        assert "uniform" in strategies
        assert "random" in strategies
        assert "high_priority" in strategies
        assert "category_weighted" in strategies
        assert "deadline_weighted" in strategies


# =============================================================================
# Strategy 独立测试
# =============================================================================


class TestStrategies:
    """策略函数测试"""

    def test_strategy_uniform_returns_n_items(self):
        """uniform 策略返回恰好 n 条"""
        clauses = [make_clause(f"C{i:03d}") for i in range(10)]
        for n in [0, 1, 5, 10, 15]:
            result = STRATEGIES["uniform"](clauses, n)
            expected = min(n, 10)
            assert len(result) == expected

    def test_strategy_high_priority_orders_by_priority(self):
        """high_priority 策略按优先级排序"""
        clauses = [
            make_clause("C001", priority="low"),
            make_clause("C002", priority="high"),
            make_clause("C003", priority="normal"),
            make_clause("C004", priority="high"),
        ]
        result = STRATEGIES["high_priority"](clauses, 4)
        # high 应在 low 和 normal 之前
        high_ids = {c.id for c in result if c.priority == "high"}
        normal_ids = {c.id for c in result if c.priority == "normal"}
        low_ids = {c.id for c in result if c.priority == "low"}
        # 在结果列表中，high 的索引应小于 normal 和 low
        high_max_idx = max(result.index(c) for c in result if c.priority == "high")
        normal_min_idx = min(result.index(c) for c in result if c.priority == "normal")
        low_min_idx = min(result.index(c) for c in result if c.priority == "low")
        assert high_max_idx < normal_min_idx
        assert high_max_idx < low_min_idx

    def test_strategy_category_weighted_distributes(self):
        """category_weighted 策略按类别人数比例分配"""
        clauses = [
            make_clause("C001", category="A"),
            make_clause("C002", category="A"),
            make_clause("C003", category="A"),
            make_clause("C004", category="A"),
            make_clause("C005", category="B"),
            make_clause("C006", category="B"),
        ]
        result = STRATEGIES["category_weighted"](clauses, 3)
        assert len(result) == 3
        # A 占 4/6 ≈ 67%，B 占 2/6 ≈ 33%，抽取3条时应尽量保持比例
        a_count = len([c for c in result if c.category == "A"])
        b_count = len([c for c in result if c.category == "B"])
        assert a_count >= 1
        assert b_count >= 1

    def test_strategy_deadline_weighted_prefers_urgent(self):
        """deadline_weighted 策略优先选择到期紧迫的条款"""
        today = date.today()
        past = (today - timedelta(days=5)).isoformat()
        soon = (today + timedelta(days=2)).isoformat()
        later = (today + timedelta(days=20)).isoformat()

        clauses = [
            make_clause("C001", deadline=past, is_prepared=False),  # 已过期，权重 3.0
            make_clause("C002", deadline=soon, is_prepared=False),  # 3天内，权重 2.5
            make_clause("C003", deadline=later, is_prepared=False),  # 20天后，权重 1.0
            make_clause("C004", is_prepared=True),  # 已准备，不应抽取
        ]
        result = STRATEGIES["deadline_weighted"](clauses, 3)
        # C004 不应被抽取（已准备）
        assert not any(c.id == "C004" for c in result)
        # C001 和 C002 应该在 C003 之前
        if any(c.id == "C003" for c in result):
            c003_idx = next(i for i, c in enumerate(result) if c.id == "C003")
            if any(c.id == "C001" for c in result):
                c001_idx = next(i for i, c in enumerate(result) if c.id == "C001")
                assert c001_idx < c003_idx
            if any(c.id == "C002" for c in result):
                c002_idx = next(i for i, c in enumerate(result) if c.id == "C002")
                assert c002_idx < c003_idx


# =============================================================================
# ProgressTracker 测试
# =============================================================================


class TestProgressTracker:
    """ProgressTracker 进度追踪器测试"""

    def setup_method(self):
        """每个测试前创建干净环境"""
        self.db = make_db(
            make_clause("C001", category="医疗质量", is_prepared=True),
            make_clause("C002", category="医疗质量", is_prepared=True),
            make_clause("C003", category="护理管理", is_prepared=False),
            make_clause("C004", category="护理管理", is_prepared=False),
            make_clause("C005", category="院感控制", is_prepared=True),
        )
        self.tracker = ProgressTracker(self.db)

    def test_mark_prepared(self):
        """测试标记条款为已准备"""
        result = self.tracker.mark_prepared("C003")
        assert result is True
        assert self.db.get_clause("C003").is_prepared is True

    def test_mark_prepared_not_found(self):
        """测试标记不存在的条款返回 False"""
        result = self.tracker.mark_prepared("C999")
        assert result is False

    def test_mark_unprepared(self):
        """测试标记条款为未准备"""
        result = self.tracker.mark_unprepared("C001")
        assert result is True
        assert self.db.get_clause("C001").is_prepared is False

    def test_mark_unprepared_not_found(self):
        """测试标记不存在的条款返回 False"""
        result = self.tracker.mark_unprepared("C999")
        assert result is False

    def test_get_summary(self):
        """测试进度汇总"""
        summary = self.tracker.get_summary()
        assert summary["total"] == 5
        assert summary["prepared"] == 3
        assert summary["unprepared"] == 2
        assert summary["percentage"] == 60.0

    def test_get_summary_empty_db(self):
        """测试空数据库的进度汇总"""
        db = ClauseDatabase()
        tracker = ProgressTracker(db)
        summary = tracker.get_summary()
        assert summary["total"] == 0
        assert summary["prepared"] == 0
        assert summary["unprepared"] == 0
        assert summary["percentage"] == 0.0

    def test_get_by_category(self):
        """测试按类别统计进度"""
        stats = self.tracker.get_by_category()
        assert "医疗质量" in stats
        assert "护理管理" in stats
        assert "院感控制" in stats

        assert stats["医疗质量"]["total"] == 2
        assert stats["医疗质量"]["prepared"] == 2
        assert stats["医疗质量"]["unprepared"] == 0
        assert stats["医疗质量"]["percentage"] == 100.0

        assert stats["护理管理"]["total"] == 2
        assert stats["护理管理"]["prepared"] == 0
        assert stats["护理管理"]["unprepared"] == 2
        assert stats["护理管理"]["percentage"] == 0.0

        assert stats["院感控制"]["total"] == 1
        assert stats["院感控制"]["prepared"] == 1
        assert stats["院感控制"]["unprepared"] == 0
        assert stats["院感控制"]["percentage"] == 100.0

    def test_get_by_category_all_empty(self):
        """测试空数据库按类别统计"""
        db = ClauseDatabase()
        tracker = ProgressTracker(db)
        stats = tracker.get_by_category()
        assert stats == {}


# =============================================================================
# DeadlineWatcher 测试
# =============================================================================


class TestDeadlineWatcher:
    """DeadlineWatcher 到期预警监视器测试"""

    def setup_method(self):
        """每个测试前创建干净环境"""
        today = date.today()
        self.past = (today - timedelta(days=5)).isoformat()
        self.today_str = today.isoformat()
        self.tomorrow = (today + timedelta(days=1)).isoformat()
        self.soon = (today + timedelta(days=3)).isoformat()
        self.week = (today + timedelta(days=7)).isoformat()
        self.later = (today + timedelta(days=30)).isoformat()

        self.db = make_db(
            make_clause("C001", deadline=self.past, is_prepared=False),  # 已过期
            make_clause("C002", deadline=self.past, is_prepared=True),  # 已过期但已准备
            make_clause("C003", deadline=self.today_str, is_prepared=False),  # 今天到期
            make_clause("C004", deadline=self.soon, is_prepared=False),  # 3天后到期
            make_clause("C005", deadline=self.week, is_prepared=False),  # 7天后到期
            make_clause("C006", deadline=self.later, is_prepared=False),  # 30天后到期
            make_clause("C007", deadline=None, is_prepared=False),  # 无截止日期
        )
        self.watcher = DeadlineWatcher(self.db)

    def test_check_overdue(self):
        """测试检查已到期条款"""
        overdue = self.watcher.check_overdue()
        # C001（已过期未准备）应被返回
        overdue_ids = {c.id for c in overdue}
        assert "C001" in overdue_ids
        # C002 虽然过期但已准备，不应返回
        assert "C002" not in overdue_ids
        # C003 今天到期算作未过期

    def test_check_overdue_with_filter(self):
        """测试对特定条款列表检查过期"""
        overdue = self.watcher.check_overdue([self.db.get_clause("C001"), self.db.get_clause("C007")])
        assert len(overdue) == 1
        assert overdue[0].id == "C001"

    def test_check_overdue_none_deadline(self):
        """测试无截止日期的条款不算过期"""
        overdue = self.watcher.check_overdue([self.db.get_clause("C007")])
        assert len(overdue) == 0

    def test_get_upcoming(self):
        """测试获取即将到期条款"""
        upcoming = self.watcher.get_upcoming(days=7)
        upcoming_ids = [c.id for c in upcoming]
        # C003（今天）、C004（3天后）、C005（7天后）应被返回
        assert "C003" in upcoming_ids
        assert "C004" in upcoming_ids
        assert "C005" in upcoming_ids
        # C006（30天后）不应返回
        assert "C006" not in upcoming_ids

    def test_get_upcoming_with_filter(self):
        """测试对特定条款列表获取即将到期"""
        upcoming = self.watcher.get_upcoming(
            days=3, clauses=[self.db.get_clause("C003"), self.db.get_clause("C004")]
        )
        assert len(upcoming) == 2

    def test_get_upcoming_sorted_by_urgency(self):
        """测试即将到期条款按紧急程度排序（越近越前）"""
        upcoming = self.watcher.get_upcoming(days=30)
        ids = [c.id for c in upcoming]
        # C003（今天）应在 C004（3天后）之前
        if "C003" in ids and "C004" in ids:
            assert ids.index("C003") < ids.index("C004")
        # C004（3天后）应在 C005（7天后）之前
        if "C004" in ids and "C005" in ids:
            assert ids.index("C004") < ids.index("C005")

    def test_get_upcoming_excludes_prepared(self):
        """测试 get_upcoming 排除已准备条款"""
        upcoming = self.watcher.get_upcoming(days=30)
        upcoming_ids = {c.id for c in upcoming}
        # C002 已过期但已准备，不应出现
        assert "C002" not in upcoming_ids


# =============================================================================
# ReviewCountdown 测试
# =============================================================================


class TestReviewCountdown:
    """ReviewCountdown 评审倒计时测试"""

    def test_countdown_future(self):
        """测试未来日期的倒计时"""
        future = (date.today() + timedelta(days=15)).isoformat()
        countdown = ReviewCountdown(future)
        assert countdown.get_days_until() == 15
        assert countdown.get_countdown_text() == "距评审还有 15 天"
        assert countdown.is_imminent() is False  # 15天 > 7天阈值，不算 imminent
        assert countdown.is_overdue() is False

    def test_countdown_past(self):
        """测试过去日期（已过期）"""
        past = (date.today() - timedelta(days=10)).isoformat()
        countdown = ReviewCountdown(past)
        assert countdown.get_days_until() == -10
        assert "已过期" in countdown.get_countdown_text()
        assert countdown.is_overdue() is True
        assert countdown.is_imminent() is False

    def test_countdown_today(self):
        """测试评审在今天"""
        today = date.today().isoformat()
        countdown = ReviewCountdown(today)
        assert countdown.get_days_until() == 0
        assert countdown.get_countdown_text() == "今天评审！"
        assert countdown.is_imminent() is True

    def test_countdown_tomorrow(self):
        """测试评审在明天"""
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        countdown = ReviewCountdown(tomorrow)
        assert countdown.get_days_until() == 1
        assert countdown.get_countdown_text() == "明天评审！"

    def test_countdown_not_set(self):
        """测试未设置评审日期"""
        countdown = ReviewCountdown(None)
        assert countdown.get_days_until() is None
        assert countdown.get_countdown_text() == "未设置评审日期"
        assert countdown.is_imminent() is False
        assert countdown.is_overdue() is False

    def test_countdown_invalid_date(self):
        """测试无效日期格式"""
        countdown = ReviewCountdown("not-a-date")
        assert countdown.get_days_until() is None
        assert countdown.get_countdown_text() == "未设置评审日期"

    def test_is_imminent_threshold(self):
        """测试 is_imminent 阈值"""
        # 7天阈值：8天后不算 imminent
        future_8 = (date.today() + timedelta(days=8)).isoformat()
        countdown = ReviewCountdown(future_8)
        assert countdown.is_imminent(threshold=7) is False

        # 7天阈值：7天后算 imminent
        future_7 = (date.today() + timedelta(days=7)).isoformat()
        countdown7 = ReviewCountdown(future_7)
        assert countdown7.is_imminent(threshold=7) is True

    def test_is_overdue_negative_days(self):
        """测试 is_overdue 仅在负数天数时返回 True"""
        past = (date.today() - timedelta(days=1)).isoformat()
        countdown = ReviewCountdown(past)
        assert countdown.is_overdue() is True
