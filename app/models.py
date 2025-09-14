from typing import List, Dict, Any, Optional, Union
from pydantic import BaseModel, Field


# 通用响应模型
class CommandOutput(BaseModel):
    """Command execution output model."""
    stdout: str = ""
    stderr: str = ""
    returncode: int
    success: bool = False
    report_path: Optional[str] = None
    report_content: Optional[Dict[str, Any]] = None  # 存放JSON报告内容（如果请求返回）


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
