import os
import uuid
import json
from fastapi import APIRouter, HTTPException, Depends, Query
from typing import Optional
from pydantic import BaseModel, Field

from ...executor import run_command
from ...models import CommandOutput
from ...config import get_settings, Settings

router = APIRouter(
    prefix="/api/tools/dependency-check",
    tags=["dependency-check"],
    responses={404: {"description": "Not found"}},
)


class DependencyCheckScanRequest(BaseModel):
    """Dependency-Check扫描请求模型"""
    project_path: str = Field(..., description="项目制品的绝对路径")
    outputPath: Optional[str] = Field(None, description="报告输出路径（非必需，默认固定路径）")
    format: Optional[str] = Field("HTML", description="输出格式，可选: HTML, XML, JSON（默认HTML）")


@router.post("/scan", response_model=CommandOutput)
def scan_with_dependency_check(
    request: DependencyCheckScanRequest,
    return_content: bool = Query(False, description="是否返回报告内容（仅适用于JSON格式报告）"),
    settings: Settings = Depends(get_settings)
):
    """
    使用Dependency-Check扫描项目的组件漏洞
    
    参数:
    - project_path: 项目制品的绝对路径
    - outputPath: 报告输出路径（非必需，默认固定路径）
    - format: 输出格式，可选: HTML, XML, JSON（默认HTML）
    - return_content: 如果为True且是JSON格式，则返回报告内容
    
    返回:
    - 执行结果，包含stdout、stderr、returncode、success和report_path
    """
    # 获取工具路径
    dc_path = settings.tools.dependency_check
    if not os.path.exists(dc_path):
        raise HTTPException(
            status_code=500,
            detail=f"Dependency-Check工具不存在: {dc_path}"
        )
    
    # 检查项目路径是否存在
    if not os.path.exists(request.project_path):
        raise HTTPException(
            status_code=400,
            detail=f"项目路径不存在: {request.project_path}"
        )
    
    # 处理输出格式
    output_format = request.format.upper()
    if output_format not in ["HTML", "XML", "JSON"]:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的输出格式: {output_format}，支持的格式: HTML, XML, JSON"
        )
    
    # 处理输出扩展名
    format_extensions = {
        "HTML": "html",
        "XML": "xml",
        "JSON": "json"
    }
    file_extension = format_extensions.get(output_format, "html")
    
    # 生成报告名称和路径
    report_name = f"dependency-check_{uuid.uuid4().hex}.{file_extension}"
    report_path = os.path.join(settings.reports_dir, report_name)
    
    # 如果用户提供了自定义路径，则使用用户提供的路径
    if request.outputPath:
        report_path = request.outputPath
        # 确保输出目录存在
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
    
    # 构建命令
    command = (
        f"{dc_path} --scan \"{request.project_path}\" "
        f"-f {output_format} "
        f"-o \"{report_path}\" "
        f"-n"  # 不更新 NVD 数据库，加快扫描速度（根据需要可以移除）
    )
    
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
        
        # 如果需要返回报告内容且是JSON格式报告
        if return_content and file_extension == 'json':
            try:
                with open(report_path, 'r', encoding='utf-8') as f:
                    json_content = json.load(f)
                response.report_content = json_content
            except Exception as e:
                response.stderr += f"\n读取JSON报告内容时出错: {str(e)}"
    
    return response
