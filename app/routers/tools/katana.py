import os
import json
import re
from fastapi import APIRouter, HTTPException, Depends
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

from ...executor import run_command
from ...models import CommandOutput
from ...config import get_settings, Settings

router = APIRouter(
    prefix="/api/tools/katana",
    tags=["katana"],
    responses={404: {"description": "Not found"}},
)


class KatanaScanRequest(BaseModel):
    """Katana扫描请求模型"""
    target: str = Field(..., description="要扫描的目标网址")
    depth: Optional[int] = Field(1, description="最大爬网深度（最大5，默认1）")


class KatanaResponseData(BaseModel):
    """Katana响应数据模型"""
    task_id: str
    results: List[Dict[str, Any]]


class KatanaResponse(BaseModel):
    """Katana响应模型，扩展自CommandOutput，添加结构化数据"""
    raw_output: CommandOutput
    data: KatanaResponseData


@router.post("/scan", response_model=KatanaResponse)
def scan_with_katana(
    request: KatanaScanRequest,
    settings: Settings = Depends(get_settings)
):
    """
    使用Katana执行网站爬虫
    
    参数:
    - target: 要扫描的目标网址
    - depth: 最大爬网深度（最大5，默认1）
    
    返回:
    - 包含爬虫原始输出和结构化数据的响应
    """
    # 获取Katana工具路径
    katana_path = settings.tools.katana
    if not os.path.exists(katana_path):
        raise HTTPException(
            status_code=500,
            detail=f"Katana工具不存在: {katana_path}"
        )
    
    # 验证目标URL
    if not request.target.startswith(('http://', 'https://')):
        raise HTTPException(
            status_code=400,
            detail="目标URL必须以http://或https://开头"
        )
    
    # 验证爬取深度
    depth = request.depth
    if depth < 1:
        depth = 1
    elif depth > 5:
        depth = 5
    
    # 生成唯一的任务ID
    import uuid
    task_id = str(uuid.uuid4())
    
    # 构建Katana命令
    # -json 输出JSON格式结果
    # -d 设置爬取深度
    # -no-colors 禁用彩色输出，便于解析
    command = f"{katana_path} -u {request.target} -d {depth} -json -no-colors"
    
    # 执行命令
    result = run_command(command, timeout=settings.default_timeout)
    
    # 解析输出，将其转换为结构化的JSON
    endpoints = []
    
    # 如果命令执行成功
    if result["success"]:
        try:
            # Katana的JSON输出每行是一个JSON对象
            json_lines = [line for line in result["stdout"].splitlines() if line.strip()]
            
            for line in json_lines:
                try:
                    # 解析每一行JSON
                    endpoint_data = json.loads(line)
                    endpoints.append(endpoint_data)
                except json.JSONDecodeError:
                    # 跳过无法解析的行
                    continue
        except Exception as e:
            result["stderr"] += f"\n解析输出时出错: {str(e)}"
            result["success"] = False
    
    # 构建原始命令输出响应
    raw_output = CommandOutput(
        stdout=result["stdout"],
        stderr=result["stderr"],
        returncode=result["returncode"],
        success=result["success"]
    )
    
    # 构建结构化结果数据
    # 将所有端点按照来源URL组织
    urls_by_source = {}
    for endpoint in endpoints:
        url = endpoint.get("url", "")
        source = endpoint.get("source", "")
        tag = endpoint.get("tag", "")
        
        if url and source:
            if source not in urls_by_source:
                urls_by_source[source] = []
            
            urls_by_source[source].append({
                "url": url,
                "tag": tag,
                "source": source
            })
    
    # 合并为最终结构化数据
    structured_results = [{
        "target": request.target,
        "status": "completed" if result["success"] else "failed",
        "summary": {
            "endpoints_found": len(endpoints),
            "scan_duration_ms": None  # Katana输出中可能没有这个信息
        },
        "endpoints": endpoints
    }]
    
    # 构建最终响应
    response = KatanaResponse(
        raw_output=raw_output,
        data=KatanaResponseData(
            task_id=task_id,
            results=structured_results
        )
    )
    
    return response
