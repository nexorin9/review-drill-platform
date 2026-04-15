"""数据模型：评审条款和条款库"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ClauseItem:
    """评审条款数据类"""
    id: str
    category: str
    subcategory: str
    title: str
    description: str
    is_prepared: bool = False
    priority: str = "normal"  # high, normal, low
    deadline: Optional[str] = None  # ISO format: YYYY-MM-DD
    notes: str = ""

    def __post_init__(self):
        """规范化字段值"""
        self.priority = self.priority.lower()
        if self.priority not in ("high", "normal", "low"):
            self.priority = "normal"
        self.is_prepared = bool(self.is_prepared)


@dataclass
class ClauseDatabase:
    """条款库总类"""
    clauses: list = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    def add_clause(self, clause: ClauseItem):
        """添加条款"""
        self.clauses.append(clause)

    def get_clause(self, clause_id: str) -> Optional[ClauseItem]:
        """根据ID获取条款"""
        for clause in self.clauses:
            if clause.id == clause_id:
                return clause
        return None

    def get_by_category(self, category: str) -> list:
        """按类别筛选条款"""
        return [c for c in self.clauses if c.category == category]

    def get_by_status(self, prepared: bool) -> list:
        """按准备状态筛选"""
        return [c for c in self.clauses if c.is_prepared == prepared]

    def get_unprepared(self) -> list:
        """获取所有未准备条款"""
        return self.get_by_status(False)

    def get_prepared(self) -> list:
        """获取所有已准备条款"""
        return self.get_by_status(True)

    def total_count(self) -> int:
        """条款总数"""
        return len(self.clauses)

    def prepared_count(self) -> int:
        """已准备条款数"""
        return len(self.get_prepared())

    def unprepared_count(self) -> int:
        """未准备条款数"""
        return len(self.get_unprepared())

    def preparation_rate(self) -> float:
        """准备率"""
        total = self.total_count()
        if total == 0:
            return 0.0
        return self.prepared_count() / total * 100
