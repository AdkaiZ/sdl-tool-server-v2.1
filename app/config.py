import os
import yaml
import argparse
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

class ToolPaths(BaseModel):
    """各工具的可执行文件路径配置"""
    joern: str = "/usr/local/bin/joern"
    dependency_check: str = "/usr/local/bin/dependency-check.sh"
    maven: str = "/usr/bin/mvn"
    nuclei: str = "/usr/local/bin/nuclei"
    katana: str = "/usr/local/bin/katana"
    syft: str = "/usr/local/bin/syft"
    git: str = "git"


class Settings(BaseModel):
    """应用程序配置设置"""
    # 服务器设置
    server_port: int = Field(8000, description="服务器监听端口")
    log_level: str = Field("DEBUG", description="日志级别")
    
    # 命令执行设置
    default_timeout: int = Field(300, description="默认命令执行超时时间（秒）")
    
    # 路径设置
    reports_dir: str = Field("./reports", description="报告保存目录")
    uploads_dir: str = Field("./uploads", description="上传文件保存目录")
    scripts_dir: str = Field("./scripts", description="脚本文件目录")
    clones_dir: str = Field("./clones", description="Git克隆目录")
    database_dir: str = Field("./database", description="数据库文件目录")
    
    # 工具路径设置
    tools: ToolPaths = Field(default_factory=ToolPaths)
    
    # 异步任务设置
    redis_url: str = Field("redis://localhost:6379/0", description="Redis连接URL")
    celery_broker_url: str = Field("redis://localhost:6379/0", description="Celery消息代理URL")
    celery_result_backend: str = Field("redis://localhost:6379/0", description="Celery结果后端URL")
    max_concurrent_tasks: int = Field(5, description="最大并发任务数")
    task_result_expires: int = Field(3600, description="任务结果过期时间（秒）")
    
    # 数据库设置
    database_url: str = Field("sqlite:///./database/tasks.db", description="数据库连接URL")
    
    # 高级设置
    max_upload_size: int = Field(30 * 1024 * 1024, description="最大上传文件大小（字节）")
    allowed_file_types: list = Field(
        default_factory=lambda: ["zip", "yaml", "yml", "sc", "jar"],
        description="允许上传的文件类型"
    )


class ConfigManager:
    """配置管理器：从配置文件、环境变量和命令行参数加载配置"""
    
    def __init__(self):
        self.settings = Settings()
        self.config_file_path = "config.yaml"
    
    def load_config(self, config_file: Optional[str] = None) -> Settings:
        """加载所有配置源，并返回最终的设置"""
        # 1. 加载默认配置（在Settings类中已定义）
        settings_dict = self.settings.dict()
        
        # 2. 从配置文件加载（如果存在）
        file_path = config_file or self.config_file_path
        file_config = self._load_from_file(file_path)
        if file_config:
            settings_dict.update(self._flatten_dict(file_config))
        
        # 3. 从环境变量加载
        env_config = self._load_from_env()
        settings_dict.update(env_config)
        
        # 4. 从命令行参数加载
        cli_config = self._load_from_cli()
        settings_dict.update(cli_config)
        
        # 创建并返回最终的Settings对象
        self.settings = Settings(**settings_dict)
        
        # 确保目录存在
        self._ensure_directories()
        
        return self.settings
    
    def _load_from_file(self, file_path: str) -> Dict[str, Any]:
        """从YAML配置文件加载配置"""
        try:
            if os.path.exists(file_path):
                with open(file_path, "r", encoding='utf-8') as f:
                    return yaml.safe_load(f) or {}
        except Exception as e:
            print(f"加载配置文件错误: {str(e)}")
        return {}
    
    def _load_from_env(self) -> Dict[str, Any]:
        """从环境变量加载配置"""
        config = {}
        prefix = "SDL_TOOL_"
        
        # 基本设置
        if os.getenv(f"{prefix}SERVER_PORT"):
            config["server_port"] = int(os.getenv(f"{prefix}SERVER_PORT"))
        
        if os.getenv(f"{prefix}LOG_LEVEL"):
            config["log_level"] = os.getenv(f"{prefix}LOG_LEVEL")
        
        if os.getenv(f"{prefix}DEFAULT_TIMEOUT"):
            config["default_timeout"] = int(os.getenv(f"{prefix}DEFAULT_TIMEOUT"))
        
        # 目录设置
        if os.getenv(f"{prefix}REPORTS_DIR"):
            config["reports_dir"] = os.getenv(f"{prefix}REPORTS_DIR")
        
        if os.getenv(f"{prefix}UPLOADS_DIR"):
            config["uploads_dir"] = os.getenv(f"{prefix}UPLOADS_DIR")
        
        if os.getenv(f"{prefix}SCRIPTS_DIR"):
            config["scripts_dir"] = os.getenv(f"{prefix}SCRIPTS_DIR")
        
        if os.getenv(f"{prefix}CLONES_DIR"):
            config["clones_dir"] = os.getenv(f"{prefix}CLONES_DIR")
        
        # 工具路径设置
        tools_config = {}
        for tool in ["JOERN", "DEPENDENCY_CHECK", "MAVEN", "NUCLEI", "KATANA", "SYFT", "GIT"]:
            env_var = f"{prefix}TOOL_{tool}"
            if os.getenv(env_var):
                tools_config[tool.lower()] = os.getenv(env_var)
        
        if tools_config:
            config["tools"] = tools_config
        
        return config
    
    def _load_from_cli(self) -> Dict[str, Any]:
        """从命令行参数加载配置"""
        parser = argparse.ArgumentParser(description="SDL Tool Server")
        
        # 添加参数
        parser.add_argument("--port", type=int, help="服务器监听端口")
        parser.add_argument("--log-level", type=str, choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], 
                           help="日志级别")
        parser.add_argument("--timeout", type=int, help="默认命令执行超时时间（秒）")
        parser.add_argument("--config", type=str, help="配置文件路径")
        
        # 解析已知参数（忽略未知参数，避免与其他库冲突）
        args, _ = parser.parse_known_args()
        
        # 转换为字典
        config = {}
        if args.port is not None:
            config["server_port"] = args.port
        
        if args.log_level is not None:
            config["log_level"] = args.log_level
        
        if args.timeout is not None:
            config["default_timeout"] = args.timeout
        
        if args.config is not None:
            self.config_file_path = args.config
        
        return config
    
    def _flatten_dict(self, d: Dict[str, Any], parent_key: str = '') -> Dict[str, Any]:
        """将嵌套字典展平为单级字典，用于更新Settings"""
        items = []
        for k, v in d.items():
            new_key = f"{parent_key}_{k}" if parent_key else k
            
            if isinstance(v, dict):
                # 特殊处理tools字典，保持其嵌套结构
                if new_key == "tools":
                    items.append((new_key, v))
                else:
                    items.extend(self._flatten_dict(v, new_key).items())
            else:
                items.append((new_key, v))
        
        return dict(items)
    
    def _ensure_directories(self):
        """确保必要的目录存在"""
        directories = [
            self.settings.reports_dir,
            self.settings.uploads_dir,
            self.settings.scripts_dir,
            self.settings.clones_dir,
            self.settings.database_dir
        ]
        
        for directory in directories:
            if not os.path.exists(directory):
                os.makedirs(directory, exist_ok=True)
                print(f"创建目录: {directory}")


# 全局配置实例
config_manager = ConfigManager()
settings = config_manager.load_config()

# 导出便捷函数
def get_settings() -> Settings:
    """获取当前设置"""
    return settings
