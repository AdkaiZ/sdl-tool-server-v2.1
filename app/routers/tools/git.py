import os
import re
import uuid
from datetime import datetime
from urllib.parse import urlparse
from fastapi import APIRouter, HTTPException, Depends
from typing import Optional
from pydantic import BaseModel, Field

from ...executor import run_command
from ...models import GitCloneRequest, GitCloneResponse
from ...config import get_settings, Settings

router = APIRouter(
    prefix="/api/tools/git",
    tags=["git"],
    responses={404: {"description": "Not found"}},
)


def extract_repo_name(repository_url: str) -> str:
    """从仓库URL中提取仓库名"""
    try:
        # 处理各种URL格式
        if repository_url.endswith('.git'):
            repo_name = repository_url.split('/')[-1][:-4]  # 移除.git
        else:
            repo_name = repository_url.split('/')[-1]
        
        # 清理特殊字符，确保目录名安全
        repo_name = re.sub(r'[^\w\-_.]', '_', repo_name)
        
        # 如果仓库名为空或只包含特殊字符，使用默认名称
        if not repo_name or repo_name.replace('_', '').replace('-', '').replace('.', '') == '':
            repo_name = "repository"
        
        return repo_name
    except Exception:
        return "repository"


def generate_clone_directory(repository_url: str, base_dir: str) -> str:
    """生成克隆目录的完整路径"""
    repo_name = extract_repo_name(repository_url)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    directory_name = f"{repo_name}_{timestamp}"
    return os.path.join(base_dir, directory_name)


def build_git_clone_command(request: GitCloneRequest, clone_path: str, git_path: str) -> str:
    """构建Git克隆命令"""
    # 基础克隆命令
    command_parts = [git_path, "clone"]
    
    # 添加分支参数
    if request.branch and request.branch != "main":
        command_parts.extend(["-b", request.branch])
    
    # 处理认证URL
    if request.username and request.password:
        # 解析URL并添加认证信息
        parsed_url = urlparse(request.repository_url)
        if parsed_url.scheme in ['http', 'https']:
            # 构建带认证的URL
            auth_url = f"{parsed_url.scheme}://{request.username}:{request.password}@{parsed_url.netloc}{parsed_url.path}"
            if parsed_url.query:
                auth_url += f"?{parsed_url.query}"
            if parsed_url.fragment:
                auth_url += f"#{parsed_url.fragment}"
            command_parts.append(auth_url)
        else:
            # 对于SSH等其他协议，直接使用原URL
            command_parts.append(request.repository_url)
    else:
        command_parts.append(request.repository_url)
    
    # 添加目标目录
    command_parts.append(clone_path)
    
    return " ".join(f'"{part}"' if " " in part else part for part in command_parts)


@router.post("/clone", response_model=GitCloneResponse)
def clone_repository(
    request: GitCloneRequest,
    settings: Settings = Depends(get_settings)
):
    """
    克隆Git仓库
    
    参数:
    - repository_url: Git仓库地址
    - username: 用户名（可选）
    - password: 密码（可选）
    - branch: 分支名称，默认为main
    
    返回:
    - 克隆结果，包含成功状态、消息和克隆后的绝对路径
    """
    # 获取Git工具路径
    git_path = settings.tools.git
    
    # 验证仓库URL
    if not request.repository_url or not request.repository_url.strip():
        raise HTTPException(
            status_code=400,
            detail="仓库URL不能为空"
        )
    
    # 生成克隆目录路径
    clone_path = generate_clone_directory(request.repository_url, settings.clones_dir)
    
    # 确保克隆基础目录存在
    os.makedirs(settings.clones_dir, exist_ok=True)
    
    # 检查目标目录是否已存在
    if os.path.exists(clone_path):
        raise HTTPException(
            status_code=400,
            detail=f"目标目录已存在: {clone_path}"
        )
    
    try:
        # 构建Git克隆命令
        command = build_git_clone_command(request, clone_path, git_path)
        
        # 执行克隆命令
        # 设置较长的超时时间，因为克隆可能需要较长时间
        clone_timeout = getattr(settings, 'clone_timeout', 600)  # 默认10分钟
        result = run_command(command, timeout=clone_timeout)
        
        # 检查克隆是否成功
        clone_success = result["success"] and os.path.exists(clone_path) and os.path.isdir(clone_path)
        
        if clone_success:
            # 获取克隆目录的绝对路径
            absolute_path = os.path.abspath(clone_path)
            
            response = GitCloneResponse(
                success=True,
                message="仓库克隆成功",
                repository_path=absolute_path,
                stdout=result["stdout"],
                stderr=result["stderr"]
            )
        else:
            # 克隆失败，清理可能创建的目录
            if os.path.exists(clone_path):
                try:
                    import shutil
                    shutil.rmtree(clone_path)
                except Exception as cleanup_error:
                    pass  # 忽略清理错误
            
            error_message = "仓库克隆失败"
            if result["stderr"]:
                error_message += f": {result['stderr']}"
            elif result["stdout"]:
                error_message += f": {result['stdout']}"
            
            response = GitCloneResponse(
                success=False,
                message=error_message,
                repository_path=None,
                stdout=result["stdout"],
                stderr=result["stderr"]
            )
        
        return response
        
    except Exception as e:
        # 处理其他异常
        error_message = f"克隆过程中发生错误: {str(e)}"
        
        # 清理可能创建的目录
        if os.path.exists(clone_path):
            try:
                import shutil
                shutil.rmtree(clone_path)
            except Exception:
                pass  # 忽略清理错误
        
        return GitCloneResponse(
            success=False,
            message=error_message,
            repository_path=None,
            stdout="",
            stderr=str(e)
        )


@router.get("/status")
def get_git_status(settings: Settings = Depends(get_settings)):
    """
    获取Git工具状态
    
    返回:
    - Git工具的可用性状态
    """
    git_path = settings.tools.git
    
    try:
        # 检查Git是否可用
        result = run_command(f"{git_path} --version", timeout=10)
        
        if result["success"]:
            return {
                "status": "available",
                "version": result["stdout"].strip(),
                "git_path": git_path,
                "clones_dir": os.path.abspath(settings.clones_dir)
            }
        else:
            return {
                "status": "unavailable",
                "error": result["stderr"] or "Git工具不可用",
                "git_path": git_path
            }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "git_path": git_path
        }
