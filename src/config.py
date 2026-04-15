"""配置加载器模块"""
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, Optional
import yaml


class ConfigError(Exception):
    """配置相关错误"""
    pass


class ConfigFileNotFoundError(ConfigError):
    """配置文件不存在"""
    pass


class ConfigValidationError(ConfigError):
    """配置验证失败"""
    pass


@dataclass
class CategoryWeights:
    """类别权重配置"""
    weights: Dict[str, float] = field(default_factory=lambda: {
        "医疗质量": 1.2,
        "护理管理": 1.0,
        "院感控制": 1.2,
        "药品管理": 1.0,
        "设备管理": 1.0,
        "后勤安全": 1.0,
        "信息系统": 1.1,
        "人员管理": 1.0,
    })


@dataclass
class ColorTheme:
    """颜色主题配置"""
    prepared: str = "green"
    unprepared: str = "red"
    overdue: str = "yellow"
    highlight: str = "cyan"


@dataclass
class DisplaySettings:
    """显示设置"""
    show_ascii_art: bool = True
    show_emoji: bool = True
    table_expand: bool = False


@dataclass
class FilePaths:
    """文件路径配置"""
    clauses: str = "data/sample_clauses.json"
    progress: str = "data/progress.json"
    history: str = "data/drill_history.json"


@dataclass
class AppConfig:
    """应用配置"""
    review_name: str = "三级医院等级评审"
    review_date: Optional[str] = None
    default_strategy: str = "uniform"
    default_count: int = 5
    category_weights: CategoryWeights = field(default_factory=CategoryWeights)
    colors: ColorTheme = field(default_factory=ColorTheme)
    display: DisplaySettings = field(default_factory=DisplaySettings)
    paths: FilePaths = field(default_factory=FilePaths)

    # 原始配置字典（用于调试）
    _raw: Optional[Dict] = field(default=None, repr=False)


class ConfigLoader:
    """配置加载器"""

    DEFAULT_CONFIG_PATH = Path(__file__).parent.parent / "data" / "config.yaml"

    def __init__(self, config_path: Optional[Path] = None):
        """
        初始化配置加载器

        Args:
            config_path: 配置文件路径，默认使用 data/config.yaml
        """
        self.config_path = config_path or self.DEFAULT_CONFIG_PATH
        self._config: Optional[AppConfig] = None

    def load(self) -> AppConfig:
        """
        加载配置文件

        Returns:
            AppConfig: 应用配置对象

        Raises:
            ConfigFileNotFoundError: 配置文件不存在
            ConfigValidationError: 配置验证失败
        """
        if not self.config_path.exists():
            # 如果配置文件不存在，返回默认配置
            return AppConfig()

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                raw_config = yaml.safe_load(f)

            if not raw_config:
                return AppConfig()

            # 解析配置
            config = self._parse_config(raw_config)
            config._raw = raw_config  # 保存原始配置供调试用
            self._config = config
            return config

        except yaml.YAMLError as e:
            raise ConfigValidationError(f"YAML 格式错误: {e}")
        except Exception as e:
            raise ConfigValidationError(f"配置解析失败: {e}")

    def _parse_config(self, raw: Dict) -> AppConfig:
        """解析原始配置字典"""
        # 解析评审信息
        review_name = raw.get("review_name", "三级医院等级评审")
        review_date = raw.get("review_date")

        # 解析默认抽取策略
        default_strategy = raw.get("default_strategy", "uniform")
        default_count = raw.get("default_count", 5)

        # 解析类别权重
        weights_raw = raw.get("category_weights", {})
        weights = {}
        for k, v in weights_raw.items():
            try:
                weights[k] = float(v)
            except (ValueError, TypeError):
                weights[k] = 1.0
        category_weights = CategoryWeights(weights=weights)

        # 解析颜色主题
        colors_raw = raw.get("colors", {})
        colors = ColorTheme(
            prepared=colors_raw.get("prepared", "green"),
            unprepared=colors_raw.get("unprepared", "red"),
            overdue=colors_raw.get("overdue", "yellow"),
            highlight=colors_raw.get("highlight", "cyan"),
        )

        # 解析显示设置
        display_raw = raw.get("display", {})
        display = DisplaySettings(
            show_ascii_art=display_raw.get("show_ascii_art", True),
            show_emoji=display_raw.get("show_emoji", True),
            table_expand=display_raw.get("table_expand", False),
        )

        # 解析文件路径
        paths_raw = raw.get("paths", {})
        paths = FilePaths(
            clauses=paths_raw.get("clauses", "data/sample_clauses.json"),
            progress=paths_raw.get("progress", "data/progress.json"),
            history=paths_raw.get("history", "data/drill_history.json"),
        )

        return AppConfig(
            review_name=review_name,
            review_date=review_date,
            default_strategy=default_strategy,
            default_count=default_count,
            category_weights=category_weights,
            colors=colors,
            display=display,
            paths=paths,
        )

    def get_config(self) -> AppConfig:
        """获取配置（带缓存）"""
        if self._config is None:
            self._config = self.load()
        return self._config

    def reload(self) -> AppConfig:
        """重新加载配置"""
        self._config = None
        return self.load()


def load_config(config_path: Optional[Path] = None) -> AppConfig:
    """
    便捷函数：加载配置

    Args:
        config_path: 配置文件路径

    Returns:
        AppConfig: 应用配置对象
    """
    loader = ConfigLoader(config_path)
    return loader.load()
