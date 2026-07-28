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
    prefix="/api/tools/nuclei",
    tags=["nuclei"],
    responses={404: {"description": "Not found"}},
)


class NucleiScanRequest(BaseModel):
    """Nuclei扫描请求模型"""
    yaml_src: str = Field(..., description="YAML规则文件的绝对路径")
    target: str = Field(..., description="扫描目标（如URL、IP地址）")
    report_name: Optional[str] = Field(None, description="报告名称（非必须，默认系统生成）")


class NucleiValidateRequest(BaseModel):
    """Nuclei模板验证请求模型"""
    yaml_src: str = Field(..., description="YAML规则文件的绝对路径")


@router.post("/scan", response_model=CommandOutput)
def scan_with_nuclei(
    request: NucleiScanRequest,
    return_content: bool = Query(False, description="是否返回报告内容（仅适用于JSON格式报告）"),
    settings: Settings = Depends(get_settings)
):
    """
    使用Nuclei执行漏洞扫描
    
    参数:
    - yaml_src: YAML规则文件的绝对路径
    - target: 扫描目标（如URL、IP地址）
    - report_name: 报告名称（非必须，默认系统生成）
    - return_content: 如果为True，则返回报告JSON内容
    
    返回:
    - 执行结果，包含stdout、stderr、returncode、success和report_path
    """
    # 获取Nuclei工具路径
    nuclei_path = settings.tools.nuclei
    if not os.path.exists(nuclei_path):
        raise HTTPException(
            status_code=500,
            detail=f"Nuclei工具不存在: {nuclei_path}"
        )
    
    # 检查YAML规则文件是否存在
    if not os.path.exists(request.yaml_src):
        raise HTTPException(
            status_code=400,
            detail=f"YAML规则文件不存在: {request.yaml_src}"
        )
    
    # 生成报告名称（如果未提供）
    report_name = request.report_name
    if not report_name:
        report_name = f"nuclei_{uuid.uuid4().hex}.json"
    
    # 确保报告名称以.json结尾
    if not report_name.endswith('.json'):
        report_name += '.json'
    
    # 构造报告路径
    report_path = os.path.join(settings.reports_dir, report_name)
    
    # 构建Nuclei命令
    # 使用-je参数输出JSON格式报告
    command = f"{nuclei_path} -u {request.target} -t {request.yaml_src} -je {report_path}"
    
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
        
        # 如果需要返回报告内容（Nuclei报告总是JSON格式）
        if return_content:
            try:
                with open(report_path, 'r', encoding='utf-8') as f:
                    json_content = json.load(f)
                response.report_content = json_content
            except Exception as e:
                response.stderr += f"\n读取JSON报告内容时出错: {str(e)}"
    
    return response


@router.post("/validate", response_model=CommandOutput)
def validate_nuclei_template(
    request: NucleiValidateRequest,
    settings: Settings = Depends(get_settings)
):
    """
    验证Nuclei模板是否符合要求
    
    参数:
    - yaml_src: YAML规则文件的绝对路径
    
    返回:
    - 执行结果，包含stdout、stderr、returncode和success
    """
    # 获取Nuclei工具路径
    nuclei_path = settings.tools.nuclei
    if not os.path.exists(nuclei_path):
        raise HTTPException(
            status_code=500,
            detail=f"Nuclei工具不存在: {nuclei_path}"
        )
    
    # 检查YAML规则文件是否存在
    if not os.path.exists(request.yaml_src):
        raise HTTPException(
            status_code=400,
            detail=f"YAML规则文件不存在: {request.yaml_src}"
        )
    
    # 构建Nuclei验证命令
    command = f"{nuclei_path} -validate -t {request.yaml_src}"
    
    # 执行命令
    result = run_command(command, timeout=60)  # 验证通常很快，给60秒超时
    
    # 构建响应
    response = CommandOutput(
        stdout=result["stdout"],
        stderr=result["stderr"],
        returncode=result["returncode"],
        success=result["success"]
    )
    
    return response
