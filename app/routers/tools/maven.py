import os
import uuid
import re
import json
from fastapi import APIRouter, HTTPException, Depends, Query
from typing import Optional, Dict, List, Any
from pydantic import BaseModel, Field

from ...executor import run_command
from ...models import CommandOutput
from ...config import get_settings, Settings

router = APIRouter(
    prefix="/api/tools/maven",
    tags=["maven"],
    responses={404: {"description": "Not found"}},
)


class MavenScanRequest(BaseModel):
    """Maven扫描请求模型"""
    project_path: str = Field(..., description="项目根目录路径")
    report_name: Optional[str] = Field(None, description="报告名称（非必须，默认系统生成）")


@router.post("/scan", response_model=CommandOutput)
def scan_with_maven(
    request: MavenScanRequest,
    return_content: bool = Query(False, description="是否返回报告内容（仅适用于JSON格式报告）"),
    settings: Settings = Depends(get_settings)
):
    """
    使用Maven执行dependency:tree命令，获取项目依赖
    
    参数:
    - project_path: 项目根目录路径
    - report_name: 报告名称（非必须，默认系统生成）
    - return_content: 如果为True，则返回报告JSON内容
    
    返回:
    - 执行结果，包含stdout、stderr、returncode、success和report_path
    """
    # 获取Maven工具路径
    maven_path = settings.tools.maven
    if not os.path.exists(maven_path):
        raise HTTPException(
            status_code=500,
            detail=f"Maven工具不存在: {maven_path}"
        )
    
    # 检查项目路径是否存在
    if not os.path.exists(request.project_path):
        raise HTTPException(
            status_code=400,
            detail=f"项目路径不存在: {request.project_path}"
        )
    
    # 检查项目路径是否包含pom.xml
    pom_path = os.path.join(request.project_path, "pom.xml")
    if not os.path.exists(pom_path):
        raise HTTPException(
            status_code=400,
            detail=f"项目路径不包含pom.xml文件: {pom_path}"
        )
    
    # 生成报告名称
    base_name = request.report_name or f"maven_{uuid.uuid4().hex}"
    txt_report_path = os.path.join(settings.reports_dir, f"{base_name}.txt")
    json_report_path = os.path.join(settings.reports_dir, f"{base_name}.json")
    
    # 构建命令：执行Maven dependency:tree并将输出重定向到文本文件
    command = f"{maven_path} -f \"{request.project_path}\" dependency:tree > \"{txt_report_path}\""
    
    # 执行命令
    result = run_command(command, timeout=settings.default_timeout)
    
    # 检查txt报告是否成功生成
    txt_report_exists = os.path.exists(txt_report_path) and os.path.getsize(txt_report_path) > 0
    
    # 如果txt报告生成成功，则将其转换为JSON格式
    json_report_exists = False
    if txt_report_exists:
        try:
            # 读取txt报告
            with open(txt_report_path, 'r') as f:
                txt_content = f.read()
            
            # 将依赖树转换为JSON
            dependencies_json = convert_dependency_tree_to_json(txt_content)
            
            # 保存JSON报告
            with open(json_report_path, 'w') as f:
                json.dump(dependencies_json, f, indent=2)
            
            json_report_exists = os.path.exists(json_report_path) and os.path.getsize(json_report_path) > 0
        except Exception as e:
            result["stderr"] += f"\n转换依赖树为JSON时出错: {str(e)}"
    
    # 构建响应
    response = CommandOutput(
        stdout=result["stdout"],
        stderr=result["stderr"],
        returncode=result["returncode"],
        success=result["success"] and txt_report_exists and json_report_exists
    )
    
    # 只在成功时添加报告路径（指向JSON报告）
    if response.success:
        response.report_path = json_report_path
        
        # 如果需要返回报告内容（Maven报告已经转换为JSON格式）
        if return_content:
            try:
                with open(json_report_path, 'r', encoding='utf-8') as f:
                    json_content = json.load(f)
                response.report_content = json_content
            except Exception as e:
                response.stderr += f"\n读取JSON报告内容时出错: {str(e)}"
    
    return response


# def convert_dependency_tree_to_json(tree_text: str) -> Dict[str, Any]:
#     """
#     将Maven dependency:tree的文本输出转换为JSON格式
#
#     参数:
#     - tree_text: Maven dependency:tree的文本输出
#
#     返回:
#     - 转换后的JSON对象
#     """
#     # 查找项目信息行
#     project_info_match = re.search(r'^\[INFO\] ([^:]+):([^:]+):([^:]+):([^:]+)(?::([^:]+))?', tree_text, re.MULTILINE)
#
#     if not project_info_match:
#         # 如果没有找到项目信息，则创建一个空的根节点
#         root = {
#             "groupId": "unknown",
#             "artifactId": "unknown",
#             "version": "unknown",
#             "dependencies": []
#         }
#     else:
#         # 提取项目信息
#         groups = project_info_match.groups()
#         root = {
#             "groupId": groups[0],
#             "artifactId": groups[1],
#             "version": groups[3],
#             "dependencies": []
#         }
#
#         # 如果有类型，则添加类型
#         if len(groups) > 4 and groups[4]:
#             root["type"] = groups[4]
#
#     # 查找依赖树部分
#     dependency_section_match = re.search(r'\[INFO\] --- maven-dependency-plugin:[^:]+:tree[^:]+? ---(.+?)(?:\[INFO\] -+|\Z)', tree_text, re.DOTALL)
#
#     if not dependency_section_match:
#         return root
#
#     dependency_section = dependency_section_match.group(1)
#
#     # 解析依赖树
#     dependency_lines = [line for line in dependency_section.split('\n') if '[INFO]' in line and '+- ' in line or '\\- ' in line]
#
#     # 解析每一行依赖
#     current_path = []  # 用于跟踪当前依赖路径
#     depth_map = {}     # 用于存储每个深度的依赖对象
#
#     for line in dependency_lines:
#         # 跳过不包含依赖信息的行
#         if not ('+- ' in line or '\\- ' in line):
#             continue
#
#         # 计算当前行的深度（每个缩进计为1）
#         depth = line.count('   ')
#
#         # 提取依赖信息
#         dep_match = re.search(r'[+\\]- ([^:]+):([^:]+):([^:]+)(?::([^:]+))?(?::([^:]+))?', line)
#         if not dep_match:
#             continue
#
#         groups = dep_match.groups()
#         dependency = {
#             "groupId": groups[0],
#             "artifactId": groups[1],
#             "version": groups[2],
#             "dependencies": []
#         }
#
#         # 如果有类型，则添加类型
#         if len(groups) > 3 and groups[3]:
#             dependency["type"] = groups[3]
#
#         # 如果有scope，则添加scope
#         if len(groups) > 4 and groups[4]:
#             dependency["scope"] = groups[4]
#
#         # 更新当前路径和深度映射
#         if depth == 0:
#             # 顶级依赖，直接添加到根节点
#             root["dependencies"].append(dependency)
#             current_path = [0]  # 重置路径，指向当前添加的依赖
#             depth_map[0] = dependency
#         else:
#             # 非顶级依赖
#             # 修剪当前路径，使其长度与当前深度匹配
#             current_path = current_path[:depth]
#
#             # 获取父依赖
#             parent_depth = depth - 1
#             parent = depth_map[parent_depth]
#
#             # 添加当前依赖到父依赖
#             parent["dependencies"].append(dependency)
#
#             # 更新路径和深度映射
#             current_path.append(len(parent["dependencies"]) - 1)
#             depth_map[depth] = dependency
#
#     return root
# def convert_dependency_tree_to_json(tree_text: str) -> Dict[str, Any]:
#     """
#     适配maven.py的函数：将Maven dependency:tree的文本输出转换为JSON格式
#     基于test.py的解析逻辑，保留test scope过滤和层级解析，适配目标数据结构
#     """
#     # -------------------------- 1. 过滤有效依赖行 --------------------------
#     valid_lines: List[tuple[int, str]] = []  # (行号, 行内容)
#     for line_num, line in enumerate(tree_text.split('\n'), 1):
#         stripped_line = line.strip()
#         # 保留依赖行，排除无关INFO（复用test.py的过滤逻辑）
#         if (":jar:" in stripped_line or ":war:" in stripped_line) and \
#                 not any(kw in stripped_line for kw in ["Scanning", "BUILD SUCCESS", "Total time", "Finished at"]):
#             valid_lines.append((line_num, line.rstrip('\n')))
#
#     if not valid_lines:
#         # 无有效依赖时返回默认根节点（适配maven.py的容错逻辑）
#         return {
#             "groupId": "unknown",
#             "artifactId": "unknown",
#             "version": "unknown",
#             "dependencies": [],
#             "directDependencies": [],
#             "transitiveDependencies": []
#         }
#
#     # -------------------------- 2. 复用正则表达式  ------------------------------------
#     # 依赖行正则（含层级和GAV信息）
#     dep_pattern = re.compile(
#         r"^\[INFO\]\s*"
#         r"(?:\|\s+)*"  # 层级竖线
#         r"(\+|\\-)\s*"  # 依赖符号
#         r"([^:]+):([^:]+):([^:]+):([^:]+)"  # groupId:artifactId:type:version
#         r"(?::([^:]+))?$"  # 可选scope
#     )
#     # 根项目正则（首行）
#     root_pattern = re.compile(r"^\[INFO\]\s*([^:]+):([^:]+):([^:]+):([^:]+)$")
#
#     # -------------------------- 3. 初始化数据（适配maven.py的结构） --------------------------
#     dep_stack: List[tuple[int, Dict]] = []  # (当前层级, 依赖字典)
#     root: Dict[str, Any] = {
#         "groupId": "",
#         "artifactId": "",
#         "version": "",
#         "type": "",
#         "dependencies": [],  # 嵌套依赖树
#         "directDependencies": [],  # 扁平化直接依赖
#         "transitiveDependencies": []  # 扁平化间接依赖
#     }
#
#     # -------------------------- 4. 解析根项目（首行） --------------------------
#     root_line_num, root_line = valid_lines[0]
#     root_match = root_pattern.match(root_line)
#     if not root_match:
#         # 根项目解析失败时返回默认根节点（兼容maven.py的容错）
#         return {
#             "groupId": "unknown",
#             "artifactId": "unknown",
#             "version": "unknown",
#             "dependencies": [],
#             "directDependencies": [],
#             "transitiveDependencies": []
#         }
#
#     root_g, root_a, root_t, root_v = root_match.groups()
#     root.update({
#         "groupId": root_g.strip(),
#         "artifactId": root_a.strip(),
#         "version": root_v.strip(),
#         "type": root_t.strip()
#     })
#     dep_stack.append((0, root))  # 根项目层级为0
#
#     # -------------------------- 5. 解析所有依赖行（从第二行开始） --------------------------
#     for line_num, line in valid_lines[1:]:
#         # 5.1 计算当前依赖的层级（复用test.py的逻辑）
#         info_end = line.find("[INFO]") + len("[INFO]")
#         content_after_info = line[info_end:]
#         symbol_match = re.search(r"\+|\\-", content_after_info)
#         if not symbol_match:
#             continue  # 跳过无依赖符号的行
#         symbol_start = symbol_match.start()
#         indent_level = symbol_start  # 层级 = 符号前的字符长度
#
#         # 5.2 提取依赖字段（复用test.py的正则匹配）
#         dep_match = dep_pattern.match(line)
#         if not dep_match:
#             continue  # 跳过匹配失败的行
#         symbol, group_id, artifact_id, dep_type, version, scope = dep_match.groups()
#         scope = scope.strip() if (scope and scope.strip()) else "compile"
#
#         # 5.3 过滤test依赖（保留test.py的核心功能）
#         if scope.lower() == "test":
#             continue
#
#         # 5.4 调整栈结构，找到父依赖
#         while dep_stack and dep_stack[-1][0] >= indent_level:
#             dep_stack.pop()
#         if not dep_stack:
#             continue  # 无父依赖时跳过
#
#         parent_level, parent_dep = dep_stack[-1]
#
#         # 5.5 构建当前依赖字典（适配maven.py的结构）
#         current_dep: Dict[str, Any] = {
#             "groupId": group_id.strip(),
#             "artifactId": artifact_id.strip(),
#             "version": version.strip(),
#             "type": dep_type.strip(),
#             "scope": scope.strip(),
#             "dependencies": []  # 子依赖列表（替换test.py的indirectDependencies）
#         }
#
#         # 5.6 挂载依赖到父节点，并更新扁平化列表
#         parent_dep["dependencies"].append(current_dep)  # 嵌套依赖树
#         # 区分直接依赖（父级是根项目）和间接依赖
#         if parent_level == 0:
#             root["directDependencies"].append({
#                 "groupId": current_dep["groupId"],
#                 "artifactId": current_dep["artifactId"],
#                 "version": current_dep["version"]
#             })
#         else:
#             root["transitiveDependencies"].append({
#                 "groupId": current_dep["groupId"],
#                 "artifactId": current_dep["artifactId"],
#                 "version": current_dep["version"]
#             })
#
#         # 当前依赖入栈（作为子依赖的父节点）
#         dep_stack.append((indent_level, current_dep))
#
#     return root
def convert_dependency_tree_to_json(tree_text: str) -> Dict[str, Any]:
    """
    适配maven.py的函数：将Maven dependency:tree的文本输出转换为JSON格式
    增加依赖深度（depth）字段，体现组件引入的层数
    """
    # -------------------------- 1. 过滤有效依赖行 --------------------------
    valid_lines: List[tuple[int, str]] = []  # (行号, 行内容)
    for line_num, line in enumerate(tree_text.split('\n'), 1):
        stripped_line = line.strip()
        if (":jar:" in stripped_line or ":war:" in stripped_line) and \
                not any(kw in stripped_line for kw in ["Scanning", "BUILD SUCCESS", "Total time", "Finished at"]):
            valid_lines.append((line_num, line.rstrip('\n')))

    if not valid_lines:
        return {
            "groupId": "unknown",
            "artifactId": "unknown",
            "version": "unknown",
            "dependencies": [],
            "directDependencies": [],
            "transitiveDependencies": [],
            "depth": 0  # 根节点默认0层
        }

    # -------------------------- 2. 正则表达式定义 --------------------------
    dep_pattern = re.compile(
        r"^\[INFO\]\s*"
        r"(?:\|\s+)*"  # 层级竖线
        r"(\+|\\-)\s*"  # 依赖符号
        r"([^:]+):([^:]+):([^:]+):([^:]+)"  # groupId:artifactId:type:version
        r"(?::([^:]+))?$"  # 可选scope
    )
    root_pattern = re.compile(r"^\[INFO\]\s*([^:]+):([^:]+):([^:]+):([^:]+)$")

    # -------------------------- 3. 初始化数据（包含根节点深度） --------------------------
    dep_stack: List[tuple[int, Dict]] = []  # (当前层级标识, 依赖字典)
    root: Dict[str, Any] = {
        "groupId": "",
        "artifactId": "",
        "version": "",
        "type": "",
        "dependencies": [],
        "directDependencies": [],
        "transitiveDependencies": [],
        "depth": 0  # 根项目为0层
    }

    # -------------------------- 4. 解析根项目 --------------------------
    root_line_num, root_line = valid_lines[0]
    root_match = root_pattern.match(root_line)
    if not root_match:
        return {
            "groupId": "unknown",
            "artifactId": "unknown",
            "version": "unknown",
            "dependencies": [],
            "directDependencies": [],
            "transitiveDependencies": [],
            "depth": 0
        }

    root_g, root_a, root_t, root_v = root_match.groups()
    root.update({
        "groupId": root_g.strip(),
        "artifactId": root_a.strip(),
        "version": root_v.strip(),
        "type": root_t.strip()
    })
    dep_stack.append((0, root))  # 根项目层级标识为0

    # -------------------------- 5. 解析依赖行（包含深度计算） --------------------------
    for line_num, line in valid_lines[1:]:
        # 计算层级标识（用于找父节点）
        info_end = line.find("[INFO]") + len("[INFO]")
        content_after_info = line[info_end:]
        symbol_match = re.search(r"\+|\\-", content_after_info)
        if not symbol_match:
            continue
        symbol_start = symbol_match.start()
        indent_level = symbol_start  # 层级标识=符号前的字符长度

        # 提取依赖信息
        dep_match = dep_pattern.match(line)
        if not dep_match:
            continue
        symbol, group_id, artifact_id, dep_type, version, scope = dep_match.groups()
        scope = scope.strip() if (scope and scope.strip()) else "compile"

        # 过滤test依赖
        if scope.lower() == "test":
            continue

        # 找到父依赖（通过层级标识）
        while dep_stack and dep_stack[-1][0] >= indent_level:
            dep_stack.pop()
        if not dep_stack:
            continue

        parent_level, parent_dep = dep_stack[-1]

        # 计算当前依赖深度：父依赖深度 + 1
        current_depth = parent_dep["depth"] + 1

        # 构建当前依赖字典（包含depth字段）
        current_dep: Dict[str, Any] = {
            "groupId": group_id.strip(),
            "artifactId": artifact_id.strip(),
            "version": version.strip(),
            "type": dep_type.strip(),
            "scope": scope.strip(),
            "dependencies": [],
            "depth": current_depth  # 新增：依赖深度
        }

        # 挂载到父节点
        parent_dep["dependencies"].append(current_dep)
        if parent_level == 0:
            root["directDependencies"].append({
                "groupId": current_dep["groupId"],
                "artifactId": current_dep["artifactId"],
                "version": current_dep["version"],
                "depth": current_depth  # 直接依赖也添加深度
            })
        else:
            root["transitiveDependencies"].append({
                "groupId": current_dep["groupId"],
                "artifactId": current_dep["artifactId"],
                "version": current_dep["version"],
                "depth": current_depth  # 间接依赖也添加深度
            })

        dep_stack.append((indent_level, current_dep))

    return root
