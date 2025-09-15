import os
import uuid
import json
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends, Body, Query
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

from ...async_executor import get_async_executor, AsyncCommandExecutor
from ...models import CommandOutput, AsyncTaskResponse
from ...config import get_settings, Settings
from ...database import get_db_manager, DatabaseManager

router = APIRouter(
    prefix="/api/tools/joern",
    tags=["joern"],
    responses={404: {"description": "Not found"}},
)


class JoernScanRequest(BaseModel):
    """Joern扫描请求模型"""
    inputPath: str = Field(..., description="源码所在路径")
    sinks: List[str] = Field(..., description="风险点数组")
    sources: List[str] = Field(..., description="执行点数组")
    vulnerability_name: Optional[str] = Field("vuln", description="风险名称（选填，默认为vuln）")
    report_name: Optional[str] = Field(None, description="报告名称（非必须，默认系统生成）")


@router.post("/scan", response_model=AsyncTaskResponse)
async def scan_with_joern(
    request: JoernScanRequest,
    settings: Settings = Depends(get_settings),
    async_executor: AsyncCommandExecutor = Depends(get_async_executor),
    db_manager: DatabaseManager = Depends(get_db_manager)
):
    """
    使用Joern执行源码静态分析（异步）
    
    参数:
    - inputPath: 源码所在路径
    - sinks: 风险点数组
    - sources: 执行点数组
    - vulnerability_name: 风险名称（选填，默认为vuln）
    - report_name: 报告名称（非必须，默认系统生成）
    
    返回:
    - 异步任务响应，包含task_id用于查询任务状态
    """
    # 获取Joern工具路径
    joern_path = settings.tools.joern
    if not os.path.exists(joern_path):
        raise HTTPException(
            status_code=500,
            detail=f"Joern工具不存在: {joern_path}"
        )
    
    # 检查输入路径是否存在
    if not os.path.exists(request.inputPath):
        raise HTTPException(
            status_code=400,
            detail=f"输入路径不存在: {request.inputPath}"
        )
    
    # 生成报告名称（如果未提供）
    report_name = request.report_name
    if not report_name:
        report_name = f"joern_{uuid.uuid4().hex}.json"
    
    # 确保报告名称以.json结尾
    if not report_name.endswith('.json'):
        report_name += '.json'
    
    # 构造报告路径
    report_path = os.path.join(settings.reports_dir, report_name)
    
    # 构建sinks和sources参数字符串
    sinks_str = '|'.join(request.sinks)
    sources_str = '|'.join(request.sources)
    
    # 构建Joern命令
    # 注意：我们使用固定的脚本GenericDataflowScanner.sc
    script_path = os.path.join(settings.scripts_dir, "GenericDataflowScanner.sc")
    
    # 检查脚本文件是否存在
    if not os.path.exists(script_path):
        raise HTTPException(
            status_code=500,
            detail=f"Joern脚本文件不存在: {script_path}"
        )
    
    # 构建命令行
    command = (
        f"{joern_path} --script {script_path} "
        f"--param inputPath={request.inputPath} "
        f"--param outputPath={report_path} "
        f"--param \"sinks={sinks_str}\" "
        f"--param \"sources={sources_str}\" "
        f"--param vulnerabilityName=\"{request.vulnerability_name}\""
    )
    
    # 准备任务参数
    task_parameters = {
        "inputPath": request.inputPath,
        "sinks": request.sinks,
        "sources": request.sources,
        "vulnerability_name": request.vulnerability_name,
        "report_name": report_name,
        "report_path": report_path
    }
    
    # 提交异步任务
    task_id = await async_executor.submit_task(
        command=command,
        tool_name="joern",
        scan_target=request.inputPath,
        parameters=task_parameters,
        timeout=settings.default_timeout
    )
    
    # 更新任务的报告路径
    db_manager.update_task_status(task_id, "pending", report_path=report_path)
    
    # 返回异步任务响应
    return AsyncTaskResponse(
        task_id=task_id,
        status="pending",
        message="Joern扫描任务已提交，正在等待执行",
        tool_name="joern",
        scan_target=request.inputPath,
        created_at=datetime.now().isoformat(),
        estimated_duration=300  # 预估5分钟
    )


@router.post("/scan-sync", response_model=CommandOutput)
def scan_with_joern_sync(
    request: JoernScanRequest,
    return_content: bool = Query(False, description="是否返回报告内容（仅适用于JSON格式报告）"),
    settings: Settings = Depends(get_settings)
):
    """
    使用Joern执行源码静态分析（同步，保留兼容性）
    
    参数:
    - inputPath: 源码所在路径
    - sinks: 风险点数组
    - sources: 执行点数组
    - vulnerability_name: 风险名称（选填，默认为vuln）
    - report_name: 报告名称（非必须，默认系统生成）
    - return_content: 如果为True，则返回报告JSON内容
    
    返回:
    - 执行结果，包含stdout、stderr、returncode、success和report_path
    """
    from ...executor import run_command
    
    # 获取Joern工具路径
    joern_path = settings.tools.joern
    if not os.path.exists(joern_path):
        raise HTTPException(
            status_code=500,
            detail=f"Joern工具不存在: {joern_path}"
        )
    
    # 生成报告名称（如果未提供）
    report_name = request.report_name
    if not report_name:
        report_name = f"joern_{uuid.uuid4().hex}.json"
    
    # 确保报告名称以.json结尾
    if not report_name.endswith('.json'):
        report_name += '.json'
    
    # 构造报告路径
    report_path = os.path.join(settings.reports_dir, report_name)
    
    # 构建sinks和sources参数字符串
    sinks_str = '|'.join(request.sinks)
    sources_str = '|'.join(request.sources)
    
    # 构建Joern命令
    # 注意：我们使用固定的脚本GenericDataflowScanner.sc
    script_path = os.path.join(settings.scripts_dir, "GenericDataflowScanner.sc")
    
    # 构建命令行
    command = (
        f"{joern_path} --script {script_path} "
        f"--param inputPath={request.inputPath} "
        f"--param outputPath={report_path} "
        f"--param \"sinks={sinks_str}\" "
        f"--param \"sources={sources_str}\" "
        f"--param vulnerabilityName=\"{request.vulnerability_name}\""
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
        
        # 如果需要返回报告内容（Joern报告总是JSON格式）
        if return_content:
            try:
                with open(report_path, 'r', encoding='utf-8') as f:
                    json_content = json.load(f)
                response.report_content = json_content
            except Exception as e:
                response.stderr += f"\n读取JSON报告内容时出错: {str(e)}"
    
    return response
