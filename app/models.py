from typing import List, Dict, Any, Optional, Union
from pydantic import BaseModel, Field
from datetime import datetime


# 通用响应模型
class CommandOutput(BaseModel):
    """Command execution output model."""
    stdout: str = ""
    stderr: str = ""
    returncode: int
    success: bool = False
    report_path: Optional[str] = None
    report_content: Optional[Dict[str, Any]] = None  # 存放JSON报告内容（如果请求返回）


# 异步任务响应模型
class AsyncTaskResponse(BaseModel):
    """异步任务提交响应模型"""
    task_id: str = Field(..., description="任务唯一标识")
    status: str = Field("pending", description="任务状态")
    message: str = Field(..., description="状态描述")
    tool_name: str = Field(..., description="工具名称")
    scan_target: str = Field(..., description="扫描目标")
    created_at: str = Field(..., description="任务创建时间")
    estimated_duration: Optional[int] = Field(None, description="预估执行时间（秒）")


# 任务状态查询响应模型
class TaskStatusResponse(BaseModel):
    """任务状态查询响应模型"""
    task_id: str = Field(..., description="任务唯一标识")
    tool_name: str = Field(..., description="工具名称")
    status: str = Field(..., description="任务状态：pending/running/completed/failed/cancelled")
    scan_target: str = Field(..., description="扫描目标")
    progress: Optional[int] = Field(None, description="任务进度 0-100")
    created_at: str = Field(..., description="任务创建时间")
    started_at: Optional[str] = Field(None, description="任务开始时间")
    completed_at: Optional[str] = Field(None, description="任务完成时间")
    execution_time: Optional[int] = Field(None, description="执行时间（秒）")
    report_path: Optional[str] = Field(None, description="报告文件路径")
    report_format: str = Field("json", description="报告格式")
    file_size: Optional[int] = Field(None, description="报告文件大小（字节）")
    error_message: Optional[str] = Field(None, description="错误信息")
    parameters: Optional[Dict[str, Any]] = Field(None, description="任务参数")


# 扫描结果响应模型
class ScanResultResponse(BaseModel):
    """扫描结果响应模型（任务完成后）"""
    task_id: str = Field(..., description="任务唯一标识")
    tool_name: str = Field(..., description="工具名称")
    status: str = Field(..., description="任务状态")
    scan_target: str = Field(..., description="扫描目标")
    report_path: Optional[str] = Field(None, description="报告文件路径")
    report_format: str = Field("json", description="报告格式")
    execution_time: Optional[int] = Field(None, description="执行时间（秒）")
    file_size: Optional[int] = Field(None, description="报告文件大小（字节）")
    created_at: str = Field(..., description="任务创建时间")
    completed_at: Optional[str] = Field(None, description="任务完成时间")


# 报告内容响应模型
class ReportContentResponse(BaseModel):
    """报告内容响应模型"""
    task_id: str = Field(..., description="任务ID")
    tool_name: str = Field(..., description="工具名称")
    report_format: str = Field(..., description="报告格式")
    file_size: int = Field(..., description="文件大小（字节）")
    created_at: str = Field(..., description="创建时间")
    content: Dict[str, Any] = Field(..., description="JSON报告内容")
    summary: Optional[Dict[str, Any]] = Field(None, description="报告摘要信息")


# 任务列表响应模型
class TaskListResponse(BaseModel):
    """任务列表响应模型"""
    tasks: List[TaskStatusResponse] = Field(..., description="任务列表")
    total: int = Field(..., description="总任务数")
    page: int = Field(1, description="当前页码")
    page_size: int = Field(50, description="每页大小")


# 通用请求模型
class CommandRequest(BaseModel):
    """Request model for generic command execution."""
    command: str = Field(..., description="Command to execute")


# 文件上传响应模型
class FileUploadResponse(BaseModel):
    """Response model for file upload."""
    status: str
    message: str
    fileInfo: Dict[str, Any]


# Git工具相关模型
class GitCloneRequest(BaseModel):
    """Git克隆请求模型"""
    repository_url: str = Field(..., description="Git仓库地址")
    username: Optional[str] = Field(None, description="用户名（可选）")
    password: Optional[str] = Field(None, description="密码（可选）")
    branch: Optional[str] = Field("main", description="分支名称，默认为main")


class GitCloneResponse(BaseModel):
    """Git克隆响应模型"""
    success: bool = Field(..., description="操作是否成功")
    message: str = Field(..., description="操作结果消息")
    repository_path: Optional[str] = Field(None, description="克隆后的绝对路径")
    stdout: str = Field("", description="命令标准输出")
    stderr: str = Field("", description="命令错误输出")


# 后续将根据各个工具的需求，添加特定的请求和响应模型
# 例如：
# class JoernScanRequest(BaseModel):
#     inputPath: str
#     sinks: List[str]
#     sources: List[str]
#     vulnerability_name: Optional[str] = "vuln"
#     report_name: Optional[str] = None
