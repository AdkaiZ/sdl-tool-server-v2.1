from fastapi import APIRouter, Path, Depends, HTTPException
from typing import Dict, Any, List

from ..models import CommandRequest, CommandOutput
from ..executor import run_command
from ..config import get_settings, Settings

router = APIRouter(
    prefix="/api/tools",
    tags=["system"],
    responses={404: {"description": "Not found"}},
)


@router.get("/check/{tool_name}", response_model=Dict[str, Any])
async def check_tool(
    tool_name: str = Path(..., description="要检查的工具名称"),
    settings: Settings = Depends(get_settings)
):
    """
    检查指定工具是否可用，并返回版本信息。
    
    支持的工具: joern, dependency-check, maven, nuclei, katana, syft
    """
    # 验证工具名称
    valid_tools = ["joern", "dependency-check", "maven", "nuclei", "katana", "syft"]
    if tool_name not in valid_tools:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的工具名称。支持的工具: {', '.join(valid_tools)}"
        )
    
    # 获取工具路径
    tool_paths = settings.tools.dict()
    tool_path = tool_paths.get(tool_name)
    
    if not tool_path:
        return {
            "tool": tool_name,
            "version": None,
            "install_path": None,
            "is_available": False,
            "check_method": None
        }
    
    # 根据工具类型确定检查命令
    check_method = "--help" if tool_name == "joern" else "--version"
    cmd = f"{tool_path} {check_method}"
    
    # 执行检查命令
    result = run_command(cmd, timeout=10)  # 给予足够短的超时时间
    
    # 解析版本信息（这里只是一个简单实现，可能需要根据不同工具调整）
    version = None
    if result["success"]:
        # 尝试从输出中提取版本号
        output = result["stdout"] + result["stderr"]
        import re
        version_match = re.search(r'(\d+\.\d+\.\d+)', output)
        if version_match:
            version = version_match.group(1)
    
    return {
        "tool": tool_name,
        "version": version,
        "install_path": tool_path,
        "is_available": result["success"],
        "check_method": check_method
    }


@router.post("/command", response_model=CommandOutput)
async def execute_command(
    request: CommandRequest,
    settings: Settings = Depends(get_settings)
):
    """
    执行任意命令并返回结果。
    
    注意：此接口仅供内部测试使用。
    """
    result = run_command(request.command, timeout=settings.default_timeout)
    return CommandOutput(
        stdout=result["stdout"],
        stderr=result["stderr"],
        returncode=result["returncode"],
        success=result["success"]
    )
