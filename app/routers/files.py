import os
import uuid
import shutil
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Query, HTTPException, Depends
from fastapi.responses import FileResponse
from typing import Dict, Any

from ..models import FileUploadResponse
from ..config import get_settings, Settings

router = APIRouter(
    prefix="/api/tools",
    tags=["files"],
    responses={404: {"description": "Not found"}},
)


@router.post("/upload", response_model=FileUploadResponse)
async def upload_file(
    file: UploadFile = File(..., description="要上传的文件"),
    settings: Settings = Depends(get_settings)
):
    """
    上传文件（支持 zip, yaml, yml, sc, jar 等格式）
    
    参数:
    - file: 要上传的文件
    
    返回:
    - 文件信息，包括保存路径
    """
    # 检查文件大小
    file_size = 0
    file_content = await file.read()
    file_size = len(file_content)
    await file.seek(0)  # 重置文件指针
    
    if file_size > settings.max_upload_size:
        raise HTTPException(
            status_code=413,
            detail=f"文件过大。最大允许大小: {settings.max_upload_size / 1024 / 1024} MB"
        )
    
    # 检查文件类型
    file_ext = Path(file.filename).suffix.lstrip('.').lower()
    if file_ext not in settings.allowed_file_types:
        raise HTTPException(
            status_code=415,
            detail=f"不支持的文件类型。支持的类型: {', '.join(settings.allowed_file_types)}"
        )
    
    # 生成唯一文件名，避免冲突
    original_filename = Path(file.filename).stem
    unique_filename = f"{original_filename}_{uuid.uuid4().hex}.{file_ext}"
    file_path = os.path.join(settings.uploads_dir, unique_filename)
    
    # 保存文件
    try:
        with open(file_path, "wb") as f:
            f.write(file_content)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"保存文件时出错: {str(e)}"
        )
    
    # 返回文件信息
    return FileUploadResponse(
        status="success",
        message="文件上传成功",
        fileInfo={
            "fileName": file.filename,
            "fileSize": file_size,
            "fileType": file_ext,
            "file_path": file_path
        }
    )


@router.get("/report")
async def get_report(
    path: str = Query(..., description="报告文件路径"),
    return_content: bool = Query(False, description="是否直接返回内容（仅适用于JSON文件）"),
    settings: Settings = Depends(get_settings)
):
    """
    根据路径获取报告文件内容
    
    参数:
    - path: 报告文件路径
    - return_content: 如果为True且是JSON文件，则直接返回JSON内容而非文件下载
    
    返回:
    - 报告文件内容或JSON响应
    """
    # 安全检查：确保路径在报告目录内
    abs_path = os.path.abspath(path)
    reports_dir = os.path.abspath(settings.reports_dir)
    
    if not abs_path.startswith(reports_dir):
        raise HTTPException(
            status_code=403,
            detail="只允许访问报告目录内的文件"
        )
    
    # 检查文件是否存在
    if not os.path.isfile(abs_path):
        raise HTTPException(
            status_code=404,
            detail=f"报告文件不存在: {path}"
        )
    
    # 检查是否返回JSON内容
    file_ext = Path(abs_path).suffix.lower()
    if return_content and file_ext == '.json':
        try:
            import json
            with open(abs_path, 'r', encoding='utf-8') as f:
                json_content = json.load(f)
            return json_content
        except json.JSONDecodeError:
            raise HTTPException(
                status_code=422,
                detail="JSON文件格式无效"
            )
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"读取JSON文件时出错: {str(e)}"
            )
    
    # 默认行为：直接返回文件下载
    return FileResponse(
        path=abs_path,
        filename=os.path.basename(abs_path),
        media_type=_get_content_type(abs_path)
    )


def _get_content_type(file_path: str) -> str:
    """根据文件扩展名确定内容类型"""
    ext = Path(file_path).suffix.lower()
    
    content_types = {
        '.json': 'application/json',
        '.html': 'text/html',
        '.xml': 'application/xml',
        '.txt': 'text/plain',
        '.yaml': 'application/x-yaml',
        '.yml': 'application/x-yaml',
    }
    
    return content_types.get(ext, 'application/octet-stream')
