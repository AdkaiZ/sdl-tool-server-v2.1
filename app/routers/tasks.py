import os
import json
from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List, Optional
from datetime import datetime

from ..database import get_db_manager, DatabaseManager
from ..async_executor import get_async_executor, AsyncCommandExecutor
from ..models import TaskStatusResponse, TaskListResponse, ReportContentResponse
from ..config import get_settings, Settings

router = APIRouter(
    prefix="/api/tasks",
    tags=["tasks"],
    responses={404: {"description": "Not found"}},
)


@router.get("/{task_id}/status", response_model=TaskStatusResponse)
async def get_task_status(
    task_id: str,
    db_manager: DatabaseManager = Depends(get_db_manager)
):
    """
    获取任务状态
    
    Args:
        task_id: 任务ID
        
    Returns:
        任务状态信息
    """
    task = db_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    
    # 计算文件大小（如果报告存在）
    file_size = None
    if task.report_path and os.path.exists(task.report_path):
        try:
            file_size = os.path.getsize(task.report_path)
        except OSError:
            pass
    
    return TaskStatusResponse(
        task_id=task.task_id,
        tool_name=task.tool_name,
        status=task.status,
        scan_target=task.scan_target,
        progress=task.progress,
        created_at=task.created_at.isoformat() if task.created_at else "",
        started_at=task.started_at.isoformat() if task.started_at else None,
        completed_at=task.completed_at.isoformat() if task.completed_at else None,
        execution_time=task.execution_time,
        report_path=task.report_path,
        report_format=task.report_format,
        file_size=file_size,
        error_message=task.error_message,
        parameters=task.get_parameters()
    )


@router.get("", response_model=TaskListResponse)
async def get_tasks(
    tool_name: Optional[str] = Query(None, description="按工具名称筛选"),
    status: Optional[str] = Query(None, description="按状态筛选"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(50, ge=1, le=100, description="每页大小"),
    db_manager: DatabaseManager = Depends(get_db_manager)
):
    """
    获取任务列表
    
    Args:
        tool_name: 工具名称筛选
        status: 状态筛选
        page: 页码
        page_size: 每页大小
        
    Returns:
        任务列表
    """
    offset = (page - 1) * page_size
    tasks = db_manager.get_tasks(
        tool_name=tool_name,
        status=status,
        limit=page_size,
        offset=offset
    )
    
    # 转换为响应模型
    task_responses = []
    for task in tasks:
        # 计算文件大小
        file_size = None
        if task.report_path and os.path.exists(task.report_path):
            try:
                file_size = os.path.getsize(task.report_path)
            except OSError:
                pass
        
        task_responses.append(TaskStatusResponse(
            task_id=task.task_id,
            tool_name=task.tool_name,
            status=task.status,
            scan_target=task.scan_target,
            progress=task.progress,
            created_at=task.created_at.isoformat() if task.created_at else "",
            started_at=task.started_at.isoformat() if task.started_at else None,
            completed_at=task.completed_at.isoformat() if task.completed_at else None,
            execution_time=task.execution_time,
            report_path=task.report_path,
            report_format=task.report_format,
            file_size=file_size,
            error_message=task.error_message,
            parameters=task.get_parameters()
        ))
    
    # 获取总数（简化实现，实际应该单独查询总数）
    total = len(task_responses)
    
    return TaskListResponse(
        tasks=task_responses,
        total=total,
        page=page,
        page_size=page_size
    )


@router.delete("/{task_id}")
async def cancel_task(
    task_id: str,
    db_manager: DatabaseManager = Depends(get_db_manager),
    async_executor: AsyncCommandExecutor = Depends(get_async_executor)
):
    """
    取消任务
    
    Args:
        task_id: 任务ID
        
    Returns:
        操作结果
    """
    task = db_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    
    # 如果任务正在运行，尝试取消
    if task.status in ["pending", "running"]:
        if async_executor.is_task_running(task_id):
            await async_executor.cancel_task(task_id)
        else:
            # 如果任务不在运行中，直接更新状态
            db_manager.update_task_status(task_id, "cancelled")
    
    return {"message": f"任务 {task_id} 已取消"}


@router.get("/{task_id}/logs")
async def get_task_logs(
    task_id: str,
    db_manager: DatabaseManager = Depends(get_db_manager)
):
    """
    获取任务日志（简化实现）
    
    Args:
        task_id: 任务ID
        
    Returns:
        任务日志
    """
    task = db_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    
    # 简化实现：返回基本的状态信息作为日志
    logs = []
    
    if task.created_at:
        logs.append(f"[{task.created_at.isoformat()}] 任务创建")
    
    if task.started_at:
        logs.append(f"[{task.started_at.isoformat()}] 任务开始执行")
    
    if task.status == "running":
        logs.append(f"[{datetime.now().isoformat()}] 任务运行中，进度: {task.progress}%")
    
    if task.completed_at:
        logs.append(f"[{task.completed_at.isoformat()}] 任务完成")
    
    if task.error_message:
        logs.append(f"[ERROR] {task.error_message}")
    
    return {
        "task_id": task_id,
        "logs": "\n".join(logs)
    }


@router.get("/{task_id}/report/content", response_model=ReportContentResponse)
async def get_report_content(
    task_id: str,
    db_manager: DatabaseManager = Depends(get_db_manager)
):
    """
    获取报告内容（JSON格式）
    
    Args:
        task_id: 任务ID
        
    Returns:
        报告内容
    """
    task = db_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    
    if not task.report_path:
        raise HTTPException(status_code=404, detail=f"任务 {task_id} 没有生成报告")
    
    if not os.path.exists(task.report_path):
        raise HTTPException(status_code=404, detail=f"报告文件不存在: {task.report_path}")
    
    # 检查文件格式
    if not task.report_path.endswith('.json'):
        raise HTTPException(status_code=400, detail="只支持JSON格式的报告内容获取")
    
    try:
        # 读取JSON报告内容
        with open(task.report_path, 'r', encoding='utf-8') as f:
            content = json.load(f)
        
        # 获取文件大小
        file_size = os.path.getsize(task.report_path)
        
        # 生成报告摘要（根据不同工具可以定制）
        summary = _generate_report_summary(task.tool_name, content)
        
        return ReportContentResponse(
            task_id=task_id,
            tool_name=task.tool_name,
            report_format=task.report_format,
            file_size=file_size,
            created_at=task.completed_at.isoformat() if task.completed_at else task.created_at.isoformat(),
            content=content,
            summary=summary
        )
        
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=500, detail=f"报告文件格式错误: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"读取报告文件时出错: {str(e)}")


@router.get("/{task_id}/report/download")
async def download_report(
    task_id: str,
    db_manager: DatabaseManager = Depends(get_db_manager)
):
    """
    下载报告文件
    
    Args:
        task_id: 任务ID
        
    Returns:
        文件下载响应
    """
    from fastapi.responses import FileResponse
    
    task = db_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    
    if not task.report_path:
        raise HTTPException(status_code=404, detail=f"任务 {task_id} 没有生成报告")
    
    if not os.path.exists(task.report_path):
        raise HTTPException(status_code=404, detail=f"报告文件不存在: {task.report_path}")
    
    # 生成下载文件名
    filename = f"{task.tool_name}_{task_id}_{task.report_format}.{task.report_format}"
    
    return FileResponse(
        path=task.report_path,
        filename=filename,
        media_type='application/octet-stream'
    )


def _generate_report_summary(tool_name: str, content: dict) -> dict:
    """
    根据工具类型生成报告摘要
    
    Args:
        tool_name: 工具名称
        content: 报告内容
        
    Returns:
        报告摘要
    """
    summary = {
        "tool_name": tool_name,
        "generated_at": datetime.now().isoformat()
    }
    
    try:
        if tool_name == "nuclei":
            # Nuclei报告摘要
            if isinstance(content, list):
                summary["total_findings"] = len(content)
                severity_counts = {}
                for finding in content:
                    severity = finding.get("info", {}).get("severity", "unknown")
                    severity_counts[severity] = severity_counts.get(severity, 0) + 1
                summary["severity_distribution"] = severity_counts
            
        elif tool_name == "joern":
            # Joern报告摘要
            if isinstance(content, dict):
                summary["vulnerabilities_found"] = len(content.get("vulnerabilities", []))
                summary["scan_target"] = content.get("target", "unknown")
            
        elif tool_name == "syft":
            # Syft SBOM报告摘要
            if isinstance(content, dict):
                components = content.get("components", [])
                summary["total_components"] = len(components)
                summary["component_types"] = {}
                for comp in components:
                    comp_type = comp.get("type", "unknown")
                    summary["component_types"][comp_type] = summary["component_types"].get(comp_type, 0) + 1
        
        elif tool_name == "dependency-check":
            # Dependency-Check报告摘要
            if isinstance(content, dict):
                dependencies = content.get("dependencies", [])
                summary["total_dependencies"] = len(dependencies)
                vulnerability_count = 0
                for dep in dependencies:
                    vulnerabilities = dep.get("vulnerabilities", [])
                    vulnerability_count += len(vulnerabilities)
                summary["total_vulnerabilities"] = vulnerability_count
        
        # 可以继续添加其他工具的摘要逻辑
        
    except Exception as e:
        summary["summary_error"] = f"生成摘要时出错: {str(e)}"
    
    return summary
