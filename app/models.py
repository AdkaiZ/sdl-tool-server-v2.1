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


# 后续将根据各个工具的需求，添加特定的请求和响应模型
# 例如：
# class JoernScanRequest(BaseModel):
#     inputPath: str
#     sinks: List[str]
#     sources: List[str]
#     vulnerability_name: Optional[str] = "vuln"
#     report_name: Optional[str] = None
