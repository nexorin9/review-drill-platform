"""评审条款抽取引擎和进度追踪引擎"""
import random
from dataclasses import dataclass
from typing import Optional

from .models import ClauseItem, ClauseDatabase


# 策略注册表
STRATEGIES = {}


def register_strategy(name: str):
    """策略装饰器"""
    def decorator(func):
        STRATEGIES[name] = func
        return func
    return decorator


@register_strategy("uniform")
def strategy_uniform(clauses: list, n: int, **kwargs) -> list:
    """均匀随机策略：从所有条款中均匀随机抽取"""
    if n >= len(clauses):
        return list(clauses)
    return random.sample(clauses, n)


@register_strategy("random")
def strategy_random(clauses: list, n: int, **kwargs) -> list:
    """纯随机策略：与 uniform 相同，但语义上强调完全随机"""
    return strategy_uniform(clauses, n)


@register_strategy("high_priority")
def strategy_high_priority(clauses: list, n: int, **kwargs) -> list:
    """高优先级优先策略：先按优先级分组，高优先级 > 正常 > 低优先级"""
    priority_order = {"high": 0, "normal": 1, "low": 2}
    sorted_clauses = sorted(clauses, key=lambda c: priority_order.get(c.priority, 1))

    # 从高优先级开始选取
    result = []
    for clause in sorted_clauses:
        if len(result) >= n:
            break
        result.append(clause)

    # 如果还不够，随机补充
    if len(result) < n:
        remaining = [c for c in clauses if c not in result]
        needed = n - len(result)
        result.extend(random.sample(remaining, min(needed, len(remaining))))

    return result


@register_strategy("category_weighted")
def strategy_category_weighted(clauses: list, n: int, **kwargs) -> list:
    """按类别权重策略：每类按比例抽取，确保各分类都有代表"""
    categories = {}
    for clause in clauses:
        if clause.category not in categories:
            categories[clause.category] = []
        categories[clause.category].append(clause)

    # 计算每类应抽取数量（按比例）
    total = len(clauses)
    result = []
    remaining_n = n

    for category, cat_clauses in categories.items():
        if remaining_n <= 0:
            break
        # 按该类占总条款的比例分配名额
        proportion = len(cat_clauses) / total
        quota = max(1, int(round(n * proportion)))
        quota = min(quota, len(cat_clauses), remaining_n)

        selected = random.sample(cat_clauses, quota)
        result.extend(selected)
        remaining_n -= quota

    # 如果还不够，随机补充
    if len(result) < n:
        unselected = [c for c in clauses if c not in result]
        needed = n - len(result)
        result.extend(random.sample(unselected, min(needed, len(unselected))))

    return result


class ExtractionEngine:
    """条款随机抽取引擎"""

    def __init__(self, database: ClauseDatabase):
        self.database = database
        self.strategies = STRATEGIES

    def extract_random(self, n: int, strategy: str = "uniform") -> list:
        """
        随机抽取 n 条条款。

        Args:
            n: 抽取数量
            strategy: 抽取策略名，支持 uniform/random/high_priority/category_weighted

        Returns:
            抽取的条款列表
        """
        if n <= 0:
            return []

        clauses = self.database.clauses
        if n >= len(clauses):
            return list(clauses)

        strategy_func = self.strategies.get(strategy)
        if strategy_func is None:
            # 默认使用 uniform
            strategy_func = strategy_uniform

        return strategy_func(clauses, n)

    def extract_by_priority(self, top_n: int, priority: str = "high") -> list:
        """
        按优先级抽取条款。

        Args:
            top_n: 抽取数量
            priority: 优先级筛选 (high/normal/low)

        Returns:
            符合条件且已按优先级排序的条款列表
        """
        filtered = [c for c in self.database.clauses if c.priority == priority]
        priority_order = {"high": 0, "normal": 1, "low": 2}
        sorted_clauses = sorted(filtered, key=lambda c: priority_order.get(c.priority, 1))

        return sorted_clauses[:top_n]

    def extract_by_category(self, category: str, n: int) -> list:
        """
        按类别抽取条款。

        Args:
            category: 类别名称
            n: 抽取数量

        Returns:
            该类别下的条款列表
        """
        cat_clauses = self.database.get_by_category(category)
        if n >= len(cat_clauses):
            return list(cat_clauses)
        return random.sample(cat_clauses, n)

    def get_available_strategies(self) -> list:
        """获取所有可用策略名称"""
        return list(self.strategies.keys())


class ProgressTracker:
    """条款准备进度追踪器"""

    def __init__(self, database: ClauseDatabase):
        self.database = database

    def mark_prepared(self, clause_id: str) -> bool:
        """
        标记条款为已准备。

        Args:
            clause_id: 条款ID

        Returns:
            是否成功标记（条款存在则返回 True）
        """
        clause = self.database.get_clause(clause_id)
        if clause is None:
            return False
        clause.is_prepared = True
        return True

    def mark_unprepared(self, clause_id: str) -> bool:
        """
        标记条款为未准备。

        Args:
            clause_id: 条款ID

        Returns:
            是否成功标记（条款存在则返回 True）
        """
        clause = self.database.get_clause(clause_id)
        if clause is None:
            return False
        clause.is_prepared = False
        return True

    def get_summary(self) -> dict:
        """
        获取进度汇总。

        Returns:
            包含 total, prepared, unprepared, percentage 的字典
        """
        total = self.database.total_count()
        prepared = self.database.prepared_count()
        unprepared = self.database.unprepared_count()
        percentage = self.database.preparation_rate()

        return {
            "total": total,
            "prepared": prepared,
            "unprepared": unprepared,
            "percentage": round(percentage, 1),
        }

    def get_by_category(self) -> dict:
        """
        获取分类进度汇总。

        Returns:
            按类别统计的字典 {category: {total, prepared, unprepared, percentage}}
        """
        categories = {}
        for clause in self.database.clauses:
            cat = clause.category
            if cat not in categories:
                categories[cat] = {"total": 0, "prepared": 0, "unprepared": 0}

            categories[cat]["total"] += 1
            if clause.is_prepared:
                categories[cat]["prepared"] += 1
            else:
                categories[cat]["unprepared"] += 1

        # 计算百分比
        for cat, stats in categories.items():
            total = stats["total"]
            if total > 0:
                stats["percentage"] = round(stats["prepared"] / total * 100, 1)
            else:
                stats["percentage"] = 0.0

        return categories


class DeadlineWatcher:
    """条款到期预警监视器"""

    def __init__(self, database: ClauseDatabase):
        self.database = database

    def check_overdue(self, clauses: Optional[list] = None) -> list:
        """
        检查已到期的条款。

        Args:
            clauses: 要检查的条款列表，默认检查全部

        Returns:
            已到期条款列表
        """
        from datetime import datetime, date

        today = date.today()
        overdue = []

        check_clauses = clauses if clauses is not None else self.database.clauses

        for clause in check_clauses:
            if clause.deadline:
                try:
                    deadline = datetime.strptime(clause.deadline, "%Y-%m-%d").date()
                    if deadline < today and not clause.is_prepared:
                        overdue.append(clause)
                except ValueError:
                    # 日期格式错误，跳过
                    pass

        return overdue

    def get_upcoming(self, days: int = 7, clauses: Optional[list] = None) -> list:
        """
        获取即将到期的条款。

        Args:
            days: 天数范围
            clauses: 要检查的条款列表，默认检查全部

        Returns:
            未来 N 天内到期的条款列表，按紧急程度排序
        """
        from datetime import datetime, date, timedelta

        today = date.today()
        future_date = today + timedelta(days=days)
        upcoming = []

        check_clauses = clauses if clauses is not None else self.database.clauses

        for clause in check_clauses:
            if clause.deadline and not clause.is_prepared:
                try:
                    deadline = datetime.strptime(clause.deadline, "%Y-%m-%d").date()
                    if today <= deadline <= future_date:
                        upcoming.append(clause)
                except ValueError:
                    pass

        # 按日期排序（越近越紧急）
        upcoming.sort(key=lambda c: c.deadline)
        return upcoming


class ReviewCountdown:
    """评审倒计时计算器"""

    def __init__(self, review_date: Optional[str] = None):
        """
        初始化倒计时器。

        Args:
            review_date: 评审日期，格式 YYYY-MM-DD
        """
        self.review_date = None
        if review_date:
            try:
                from datetime import datetime
                self.review_date = datetime.strptime(review_date, "%Y-%m-%d").date()
            except ValueError:
                pass

    def get_days_until(self) -> Optional[int]:
        """
        获取距离评审的天数。

        Returns:
            天数（负数表示已过期），None 表示未设置评审日期
        """
        if self.review_date is None:
            return None
        from datetime import date
        today = date.today()
        return (self.review_date - today).days

    def get_countdown_text(self) -> str:
        """
        获取倒计时文本描述。

        Returns:
            倒计时描述文本
        """
        days = self.get_days_until()
        if days is None:
            return "未设置评审日期"
        if days < 0:
            return f"已过期 {abs(days)} 天"
        elif days == 0:
            return "今天评审！"
        elif days == 1:
            return "明天评审！"
        else:
            return f"距评审还有 {days} 天"

    def is_imminent(self, threshold: int = 7) -> bool:
        """
        判断评审是否即将到来。

        Args:
            threshold: 阈值天数（默认7天）

        Returns:
            是否即将到来
        """
        days = self.get_days_until()
        if days is None:
            return False
        return 0 <= days <= threshold

    def is_overdue(self) -> bool:
        """
        判断评审是否已过期。

        Returns:
            是否已过期
        """
        days = self.get_days_until()
        if days is None:
            return False
        return days < 0


@register_strategy("deadline_weighted")
def strategy_deadline_weighted(clauses: list, n: int, **kwargs) -> list:
    """
    到期日加权策略：对即将到期的条款和已到期条款增加权重。

    加权规则：
    - 已过期条款：权重 3.0
    - 3天内到期：权重 2.5
    - 7天内到期：权重 2.0
    - 14天内到期：权重 1.5
    - 其他条款：权重 1.0
    """
    from datetime import datetime, date, timedelta

    today = date.today()

    def get_weight(clause: ClauseItem) -> float:
        if clause.is_prepared:
            return 0.0  # 已准备条款不抽取
        if not clause.deadline:
            return 1.0  # 无截止日期的条款权重为1.0
        try:
            deadline = datetime.strptime(clause.deadline, "%Y-%m-%d").date()
            days_until = (deadline - today).days
            if days_until < 0:
                return 3.0  # 已过期
            elif days_until <= 3:
                return 2.5  # 3天内到期
            elif days_until <= 7:
                return 2.0  # 7天内到期
            elif days_until <= 14:
                return 1.5  # 14天内到期
            else:
                return 1.0
        except ValueError:
            return 1.0

    # 计算每条条款的权重
    weighted = [(clause, get_weight(clause)) for clause in clauses]
    # 按权重降序排序
    weighted.sort(key=lambda x: x[1], reverse=True)

    # 选取高权重条款
    result = []
    for clause, weight in weighted:
        if len(result) >= n:
            break
        if weight > 0:
            result.append(clause)

    # 如果还不够，随机补充（从剩余未准备条款中）
    if len(result) < n:
        selected_ids = {c.id for c in result}
        remaining = [c for c in clauses if c.id not in selected_ids and not c.is_prepared]
        needed = n - len(result)
        result.extend(random.sample(remaining, min(needed, len(remaining))))

    return result
