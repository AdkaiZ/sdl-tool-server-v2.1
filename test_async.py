#!/usr/bin/env python3
"""
异步功能测试脚本
"""

import asyncio
import json
import requests
import time
from typing import Dict, Any

# 服务器配置
SERVER_URL = "http://localhost:8000"

def test_sync_vs_async():
    """测试同步和异步接口的差异"""
    print("=== SDL Tool Server 异步功能测试 ===\n")
    
    # 测试数据
    test_request = {
        "inputPath": "/tmp/test_code",
        "sinks": ["exec", "eval"],
        "sources": ["request.args", "request.form"],
        "vulnerability_name": "test_vuln"
    }
    
    print("1. 测试异步Joern扫描接口")
    print("-" * 40)
    
    try:
        # 提交异步任务
        print("提交异步扫描任务...")
        response = requests.post(
            f"{SERVER_URL}/api/tools/joern/scan",
            json=test_request,
            timeout=10
        )
        
        if response.status_code == 200:
            task_data = response.json()
            task_id = task_data["task_id"]
            print(f"✓ 任务提交成功")
            print(f"  任务ID: {task_id}")
            print(f"  状态: {task_data['status']}")
            print(f"  工具: {task_data['tool_name']}")
            print(f"  目标: {task_data['scan_target']}")
            
            # 查询任务状态
            print(f"\n查询任务状态...")
            status_response = requests.get(
                f"{SERVER_URL}/api/tasks/{task_id}/status"
            )
            
            if status_response.status_code == 200:
                status_data = status_response.json()
                print(f"✓ 任务状态查询成功")
                print(f"  状态: {status_data['status']}")
                print(f"  进度: {status_data.get('progress', 0)}%")
                print(f"  创建时间: {status_data['created_at']}")
                
                # 如果任务正在运行，等待一段时间再查询
                if status_data['status'] in ['pending', 'running']:
                    print(f"\n等待任务执行...")
                    time.sleep(5)
                    
                    # 再次查询状态
                    final_response = requests.get(
                        f"{SERVER_URL}/api/tasks/{task_id}/status"
                    )
                    if final_response.status_code == 200:
                        final_data = final_response.json()
                        print(f"✓ 最终状态: {final_data['status']}")
                        if final_data.get('error_message'):
                            print(f"  错误信息: {final_data['error_message']}")
            else:
                print(f"✗ 任务状态查询失败: {status_response.status_code}")
                
        else:
            print(f"✗ 任务提交失败: {response.status_code}")
            print(f"  错误信息: {response.text}")
            
    except requests.exceptions.ConnectionError:
        print("✗ 无法连接到服务器，请确保服务器正在运行")
        print("  启动命令: uvicorn app.main:app --reload --port 8000")
    except Exception as e:
        print(f"✗ 测试过程中出错: {str(e)}")
    
    print("\n2. 测试任务列表接口")
    print("-" * 40)
    
    try:
        # 获取任务列表
        list_response = requests.get(f"{SERVER_URL}/api/tasks")
        
        if list_response.status_code == 200:
            list_data = list_response.json()
            print(f"✓ 任务列表获取成功")
            print(f"  总任务数: {list_data['total']}")
            print(f"  当前页: {list_data['page']}")
            
            if list_data['tasks']:
                print(f"  最近任务:")
                for task in list_data['tasks'][:3]:  # 显示前3个任务
                    print(f"    - {task['task_id'][:8]}... ({task['tool_name']}) - {task['status']}")
            else:
                print(f"  暂无任务记录")
        else:
            print(f"✗ 任务列表获取失败: {list_response.status_code}")
            
    except Exception as e:
        print(f"✗ 获取任务列表时出错: {str(e)}")
    
    print("\n3. 测试服务器基本功能")
    print("-" * 40)
    
    try:
        # 测试根路径
        root_response = requests.get(f"{SERVER_URL}/")
        if root_response.status_code == 200:
            print("✓ 服务器根路径正常")
        else:
            print(f"✗ 服务器根路径异常: {root_response.status_code}")
            
        # 测试系统信息
        system_response = requests.get(f"{SERVER_URL}/api/system/info")
        if system_response.status_code == 200:
            print("✓ 系统信息接口正常")
        else:
            print(f"✗ 系统信息接口异常: {system_response.status_code}")
            
    except Exception as e:
        print(f"✗ 测试基本功能时出错: {str(e)}")
    
    print("\n=== 测试完成 ===")
    print("\n使用说明:")
    print("1. 异步接口返回task_id，需要通过任务状态接口查询结果")
    print("2. 同步接口（如/scan-sync）直接返回执行结果")
    print("3. 可以通过 /api/tasks 查看所有任务")
    print("4. 可以通过 /api/tasks/{task_id}/report/content 获取报告内容")

if __name__ == "__main__":
    test_sync_vs_async()
