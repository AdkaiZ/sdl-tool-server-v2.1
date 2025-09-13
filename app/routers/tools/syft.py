import os
import uuid
from fastapi import APIRouter, HTTPException, Depends
from typing import Optional
from pydantic import BaseModel, Field

from ...executor import run_command
from ...models import CommandOutput
from ...config import get_settings, Settings

router = APIRouter(
    prefix="/api/tools/syft",
    tags=["syft"],
    responses={404: {"description": "Not found"}},
)


class SyftScanRequest(BaseModel):
    """Syft扫描请求模型"""
    project_path: str = Field(..., description="被扫描代码或文件的绝对路径")
    report_name: Optional[str] = Field(None, description="报告名称（非必须，默认系统生成）")


@router.post("/scan", response_model=CommandOutput)
def scan_with_syft(
    request: SyftScanRequest,
    settings: Settings = Depends(get_settings)
):
    """
    使用Syft执行开源组件成分分析
    
    参数:
    - project_path: 被扫描代码或文件的绝对路径
    - report_name: 报告名称（非必须，默认系统生成）
    
    返回:
    - 执行结果，包含stdout、stderr、returncode、success和report_path
    """
    # 获取Syft工具路径
    syft_path = settings.tools.syft
    if not os.path.exists(syft_path):
        raise HTTPException(
            status_code=500,
            detail=f"Syft工具不存在: {syft_path}"
        )
    
    # 检查项目路径是否存在
    if not os.path.exists(request.project_path):
        raise HTTPException(
            status_code=400,
            detail=f"项目路径不存在: {request.project_path}"
        )
    
    # 生成报告名称（如果未提供）
    report_name = request.report_name
    if not report_name:
        report_name = f"syft_{uuid.uuid4().hex}.json"
    
    # 确保报告名称以.json结尾
    if not report_name.endswith('.json'):
        report_name += '.json'
    
    # 构造报告路径
    report_path = os.path.join(settings.reports_dir, report_name)
    
    # 构建Syft命令
    # 使用cyclonedx-json格式导出SBOM报告
    command = f"{syft_path} scan {request.project_path} -o cyclonedx-json={report_path}"
    
    # 执行命令
    result = run_command(command, timeout=settings.default_timeout)
    
    # 检查报告是否成功生成
    report_exists = os.path.exists(report_path) and os.path.getsize(report_path) > 0
    
    # 构建响应
    response = CommandOutput(
        stdout=result["stdout"],
        stderr=result["stderr"],
        returncode=result["returncode"],
        success=result["success"] and report_exists
    )
    
    # 只在成功时添加报告路径
    if response.success:
        response.report_path = report_path
    
    return response
