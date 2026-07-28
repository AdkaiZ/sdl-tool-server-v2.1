from sqlalchemy import create_engine, Column, String, DateTime, Integer, Text, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.sql import func
from datetime import datetime
from typing import Optional
import json

from .config import get_settings

Base = declarative_base()

class ScanTask(Base):
    """扫描任务数据库模型"""
    __tablename__ = "scan_tasks"
    
    task_id = Column(String(36), primary_key=True, index=True)
    tool_name = Column(String(50), nullable=False, index=True)
    status = Column(String(20), nullable=False, default="pending", index=True)
    scan_target = Column(Text, nullable=False)
    parameters = Column(Text, nullable=True)  # JSON字符串
    
    # 时间字段
    created_at = Column(DateTime, default=func.now(), nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    
    # 结果字段
    report_path = Column(String(500), nullable=True)
    report_format = Column(String(20), default="json")
    file_size = Column(Integer, nullable=True)
    execution_time = Column(Integer, nullable=True)  # 执行时间（秒）
    
    # 错误信息
    error_message = Column(Text, nullable=True)
    
    # 进度信息
    progress = Column(Integer, default=0)  # 0-100
    
    def set_parameters(self, params: dict):
        """设置参数（转换为JSON字符串）"""
        self.parameters = json.dumps(params, ensure_ascii=False)
    
    def get_parameters(self) -> dict:
        """获取参数（从JSON字符串解析）"""
        if self.parameters:
            try:
                return json.loads(self.parameters)
            except json.JSONDecodeError:
                return {}
        return {}
    
    def to_dict(self) -> dict:
        """转换为字典格式"""
        return {
            "task_id": self.task_id,
            "tool_name": self.tool_name,
            "status": self.status,
            "scan_target": self.scan_target,
            "parameters": self.get_parameters(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "report_path": self.report_path,
            "report_format": self.report_format,
            "file_size": self.file_size,
            "execution_time": self.execution_time,
            "error_message": self.error_message,
            "progress": self.progress
        }


class DatabaseManager:
    """数据库管理器"""
    
    def __init__(self):
        settings = get_settings()
        self.engine = create_engine(
            settings.database_url,
            connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {}
        )
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        
        # 创建表
        Base.metadata.create_all(bind=self.engine)
    
    def get_session(self):
        """获取数据库会话"""
        return self.SessionLocal()
    
    def create_task(self, task_id: str, tool_name: str, scan_target: str, parameters: dict = None) -> ScanTask:
        """创建新任务"""
        session = self.get_session()
        try:
            task = ScanTask(
                task_id=task_id,
                tool_name=tool_name,
                scan_target=scan_target,
                status="pending"
            )
            if parameters:
                task.set_parameters(parameters)
            
            session.add(task)
            session.commit()
            session.refresh(task)
            return task
        finally:
            session.close()
    
    def get_task(self, task_id: str) -> Optional[ScanTask]:
        """根据任务ID获取任务"""
        session = self.get_session()
        try:
            return session.query(ScanTask).filter(ScanTask.task_id == task_id).first()
        finally:
            session.close()
    
    def update_task_status(self, task_id: str, status: str, **kwargs):
        """更新任务状态"""
        session = self.get_session()
        try:
            task = session.query(ScanTask).filter(ScanTask.task_id == task_id).first()
            if task:
                task.status = status
                
                # 更新时间戳
                if status == "running" and not task.started_at:
                    task.started_at = datetime.now()
                elif status in ["completed", "failed"] and not task.completed_at:
                    task.completed_at = datetime.now()
                
                # 更新其他字段
                for key, value in kwargs.items():
                    if hasattr(task, key):
                        setattr(task, key, value)
                
                session.commit()
                session.refresh(task)
                return task
        finally:
            session.close()
    
    def get_tasks(self, tool_name: str = None, status: str = None, limit: int = 50, offset: int = 0):
        """获取任务列表"""
        session = self.get_session()
        try:
            query = session.query(ScanTask)
            
            if tool_name:
                query = query.filter(ScanTask.tool_name == tool_name)
            
            if status:
                query = query.filter(ScanTask.status == status)
            
            query = query.order_by(ScanTask.created_at.desc())
            query = query.offset(offset).limit(limit)
            
            return query.all()
        finally:
            session.close()
    
    def delete_task(self, task_id: str) -> bool:
        """删除任务"""
        session = self.get_session()
        try:
            task = session.query(ScanTask).filter(ScanTask.task_id == task_id).first()
            if task:
                session.delete(task)
                session.commit()
                return True
            return False
        finally:
            session.close()


# 全局数据库管理器实例
db_manager = DatabaseManager()

def get_db_manager() -> DatabaseManager:
    """获取数据库管理器实例"""
    return db_manager
