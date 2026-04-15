"""条款数据 JSON 加载器"""
import json
from pathlib import Path
from typing import Optional

from models import ClauseItem, ClauseDatabase


class LoaderError(Exception):
    """加载器异常基类"""
    pass


class FileNotFoundError_(LoaderError):
    """文件不存在"""
    pass


class JSONFormatError(LoaderError):
    """JSON 格式错误"""
    pass


class SchemaValidationError(LoaderError):
    """Schema 验证失败"""
    pass


def load_clauses_from_json(path: str | Path) -> ClauseDatabase:
    """
    从 JSON 文件加载条款数据。

    Args:
        path: JSON 文件路径

    Returns:
        ClauseDatabase 实例

    Raises:
        FileNotFoundError_: 文件不存在
        JSONFormatError: JSON 格式错误
        SchemaValidationError: 必要字段缺失
    """
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError_(f"条款文件不存在: {path}")

    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise JSONFormatError(f"JSON 解析失败: {e}")

    if not isinstance(data, dict):
        raise JSONFormatError("根对象必须是字典，应包含 clauses 数组和 metadata")

    # 解析 clauses 数组
    clauses_raw = data.get("clauses", [])
    if not isinstance(clauses_raw, list):
        raise JSONFormatError("clauses 必须是数组")

    clauses = []
    for i, item in enumerate(clauses_raw):
        try:
            clause = _parse_clause_item(item)
            clauses.append(clause)
        except (KeyError, ValueError) as e:
            raise SchemaValidationError(f"条款 #{i + 1} 解析失败: {e}")

    # 解析 metadata
    metadata = data.get("metadata", {})
    if not isinstance(metadata, dict):
        metadata = {}

    db = ClauseDatabase(clauses=clauses, metadata=metadata)
    return db


def _parse_clause_item(item: dict) -> ClauseItem:
    """解析单个条款项，应用默认值"""
    if not isinstance(item, dict):
        raise SchemaValidationError("条款项必须是对象")

    # 必需字段
    id_ = _get_str(item, "id", required=True)
    category = _get_str(item, "category", required=True)
    subcategory = _get_str(item, "subcategory", required=True)
    title = _get_str(item, "title", required=True)
    description = _get_str(item, "description", required=True)

    # 可选字段及默认值
    priority_raw = _get_str(item, "priority", required=False, default="normal")
    priority = priority_raw.lower() if priority_raw else "normal"
    if priority not in ("high", "normal", "low"):
        priority = "normal"

    deadline = _get_str(item, "deadline", required=False, default=None)

    notes = _get_str(item, "notes", required=False, default="")

    # is_prepared 默认 False
    is_prepared = item.get("is_prepared", False)
    if not isinstance(is_prepared, bool):
        is_prepared = bool(is_prepared)

    return ClauseItem(
        id=id_,
        category=category,
        subcategory=subcategory,
        title=title,
        description=description,
        is_prepared=is_prepared,
        priority=priority,
        deadline=deadline,
        notes=notes,
    )


def _get_str(
    item: dict,
    key: str,
    required: bool = False,
    default: Optional[str] = None,
) -> Optional[str]:
    """从字典中获取字符串字段"""
    val = item.get(key)
    if val is None:
        if required:
            raise KeyError(f"缺少必需字段: {key}")
        return default
    if not isinstance(val, str):
        return str(val)
    return val
