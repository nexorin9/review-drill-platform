"""进度数据持久化模块"""
import json
from pathlib import Path
from typing import Optional


class StorageError(Exception):
    """存储异常基类"""
    pass


class FileReadError(StorageError):
    """文件读取失败"""
    pass


class FileWriteError(StorageError):
    """文件写入失败"""
    pass


class JSONFileStorage:
    """基于 JSON 文件的进度存储"""

    def __init__(self, storage_path: Path):
        """
        初始化存储实例。

        Args:
            storage_path: 存储文件路径（如 data/progress.json）
        """
        self.storage_path = Path(storage_path)
        self._ensure_directory()

    def _ensure_directory(self):
        """确保存储目录存在"""
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> dict:
        """
        从 JSON 文件加载进度数据。

        Returns:
            字典 {clause_id: is_prepared}，若文件不存在或损坏则返回空字典
        """
        if not self.storage_path.exists():
            return {}

        try:
            with open(self.storage_path, encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, IOError) as e:
            # 文件不存在或损坏，返回空进度
            return {}

        if not isinstance(data, dict):
            return {}

        # 只保留有效的 clause_id -> is_prepared 映射
        result = {}
        for clause_id, prepared in data.items():
            if isinstance(clause_id, str) and isinstance(prepared, bool):
                result[clause_id] = prepared
            elif isinstance(clause_id, str) and prepared is None:
                result[clause_id] = False

        return result

    def save(self, progress: dict) -> None:
        """
        保存进度数据到 JSON 文件。

        Args:
            progress: 字典 {clause_id: is_prepared}
        """
        try:
            self._ensure_directory()
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(progress, f, ensure_ascii=False, indent=2)
        except (IOError, TypeError) as e:
            raise FileWriteError(f"保存进度失败: {e}")

    def apply_to_database(self, database) -> None:
        """
        将存储的进度应用到数据库。

        Args:
            database: ClauseDatabase 实例
        """
        progress = self.load()
        for clause in database.clauses:
            if clause.id in progress:
                clause.is_prepared = progress[clause.id]

    def save_from_database(self, database) -> None:
        """
        从数据库提取进度并保存。

        Args:
            database: ClauseDatabase 实例
        """
        progress = {clause.id: clause.is_prepared for clause in database.clauses}
        self.save(progress)


class DrillHistoryRecorder:
    """演练历史记录器"""

    def __init__(self, history_path: Path):
        """
        初始化历史记录器。

        Args:
            history_path: 历史记录文件路径（如 data/drill_history.json）
        """
        self.history_path = Path(history_path)
        self._ensure_directory()

    def _ensure_directory(self):
        """确保存储目录存在"""
        self.history_path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> list:
        """
        从 JSON 文件加载历史记录。

        Returns:
            历史记录列表，每条记录包含 timestamp, extracted_ids, results 等
        """
        if not self.history_path.exists():
            return []

        try:
            with open(self.history_path, encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, IOError):
            return []

        if not isinstance(data, list):
            return []

        return data

    def save(self, records: list) -> None:
        """
        保存历史记录到 JSON 文件。

        Args:
            records: 历史记录列表
        """
        try:
            self._ensure_directory()
            with open(self.history_path, "w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False, indent=2)
        except (IOError, TypeError) as e:
            raise FileWriteError(f"保存历史记录失败: {e}")

    def add_record(self, record: dict) -> None:
        """
        添加一条演练记录。

        Args:
            record: 演练记录字典，包含 timestamp, extracted_ids, results 等
        """
        records = self.load()
        records.append(record)
        # 保留最近 100 条记录
        if len(records) > 100:
            records = records[-100:]
        self.save(records)

    def get_history(self, limit: int = 10) -> list:
        """
        获取最近 N 条历史记录。

        Args:
            limit: 返回记录数量，默认 10

        Returns:
            最近 N 条历史记录
        """
        records = self.load()
        return records[-limit:] if records else []

    def clear(self) -> None:
        """清空所有历史记录"""
        self.save([])
