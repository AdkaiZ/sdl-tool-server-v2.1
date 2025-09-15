import asyncio
import subprocess
import threading
import time
import logging
import uuid
from typing import Dict, List, Tuple, Optional, Any, Callable
from datetime import datetime
import os

from .database import get_db_manager

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("async-command-executor")

class AsyncCommandExecutor:
    """
    异步命令执行器，支持任务管理、进度跟踪和取消功能。
    """
    
    def __init__(self):
        self.running_tasks: Dict[str, asyncio.Task] = {}
        self.task_processes: Dict[str, subprocess.Popen] = {}
        self.db_manager = get_db_manager()
    
    async def execute_command_async(
        self, 
        task_id: str,
        command: str, 
        tool_name: str,
        scan_target: str,
        timeout: int = 300,
        progress_callback: Optional[Callable[[str, int], None]] = None
    ) -> Dict[str, Any]:
        """
        异步执行命令并返回结果。
        
        Args:
            task_id: 任务唯一标识
            command: 要执行的命令行字符串
            tool_name: 工具名称
            scan_target: 扫描目标
            timeout: 命令执行超时时间（秒）
            progress_callback: 进度回调函数
            
        Returns:
            包含stdout、stderr、returncode和success状态的字典
        """
        logger.info(f"开始执行异步任务 {task_id}: {command}")
        logger.info(f"超时设置: {timeout}秒")
        
        # 更新任务状态为运行中
        self.db_manager.update_task_status(task_id, "running", progress=0)
        
        start_time = datetime.now()
        
        try:
            # 创建进程
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                text=True
            )
            
            # 保存进程引用以便取消
            self.task_processes[task_id] = process
            
            # 输出缓存
            stdout_lines = []
            stderr_lines = []
            
            # 创建读取任务
            async def read_stream(stream, lines_list, stream_name):
                try:
                    while True:
                        line = await stream.readline()
                        if not line:
                            break
                        line_str = line.decode('utf-8') if isinstance(line, bytes) else line
                        lines_list.append(line_str)
                        logger.debug(f"{stream_name}: {line_str.strip()}")
                        
                        # 更新进度（简单的基于行数的进度估算）
                        if progress_callback and len(lines_list) % 10 == 0:
                            # 简单的进度估算，实际应用中可以根据工具特性优化
                            estimated_progress = min(90, len(lines_list) // 2)
                            progress_callback(task_id, estimated_progress)
                            
                except Exception as e:
                    logger.error(f"读取{stream_name}流时出错: {str(e)}")
            
            # 启动读取任务
            stdout_task = asyncio.create_task(
                read_stream(process.stdout, stdout_lines, "stdout")
            )
            stderr_task = asyncio.create_task(
                read_stream(process.stderr, stderr_lines, "stderr")
            )
            
            # 等待进程完成或超时
            try:
                returncode = await asyncio.wait_for(process.wait(), timeout=timeout)
                
                # 等待读取任务完成
                await asyncio.gather(stdout_task, stderr_task, return_exceptions=True)
                
                success = returncode == 0
                logger.info(f"任务 {task_id} 执行完成，返回码: {returncode}, 成功: {success}")
                
            except asyncio.TimeoutError:
                logger.error(f"任务 {task_id} 执行超时 ({timeout}秒)")
                
                # 终止进程
                try:
                    process.terminate()
                    await asyncio.sleep(1)  # 给进程一点时间来终止
                    
                    if process.returncode is None:  # 如果进程仍在运行
                        logger.warning(f"任务 {task_id} 进程未能正常终止，强制结束进程")
                        process.kill()
                        await process.wait()
                except Exception as e:
                    logger.error(f"终止任务 {task_id} 进程时出错: {str(e)}")
                
                # 取消读取任务
                stdout_task.cancel()
                stderr_task.cancel()
                
                returncode = -1  # 超时的返回码
                success = False
            
            # 合并输出
            stdout = ''.join(stdout_lines)
            stderr = ''.join(stderr_lines)
            
            # 计算执行时间
            end_time = datetime.now()
            execution_time = int((end_time - start_time).total_seconds())
            
            # 构建结果
            result = {
                "stdout": stdout,
                "stderr": stderr,
                "returncode": returncode,
                "success": success,
                "execution_time": execution_time
            }
            
            # 更新任务状态
            if success:
                self.db_manager.update_task_status(
                    task_id, 
                    "completed", 
                    progress=100,
                    execution_time=execution_time
                )
            else:
                self.db_manager.update_task_status(
                    task_id, 
                    "failed", 
                    progress=100,
                    execution_time=execution_time,
                    error_message=stderr or "命令执行失败"
                )
            
            return result
            
        except Exception as e:
            logger.error(f"执行任务 {task_id} 时出错: {str(e)}")
            
            # 更新任务状态为失败
            self.db_manager.update_task_status(
                task_id, 
                "failed", 
                error_message=str(e)
            )
            
            return {
                "stdout": "",
                "stderr": str(e),
                "returncode": -1,
                "success": False,
                "execution_time": 0
            }
        
        finally:
            # 清理
            if task_id in self.task_processes:
                del self.task_processes[task_id]
            if task_id in self.running_tasks:
                del self.running_tasks[task_id]
    
    async def cancel_task(self, task_id: str) -> bool:
        """
        取消正在运行的任务
        
        Args:
            task_id: 任务ID
            
        Returns:
            是否成功取消
        """
        logger.info(f"尝试取消任务: {task_id}")
        
        # 取消asyncio任务
        if task_id in self.running_tasks:
            task = self.running_tasks[task_id]
            task.cancel()
            logger.info(f"已取消asyncio任务: {task_id}")
        
        # 终止进程
        if task_id in self.task_processes:
            process = self.task_processes[task_id]
            try:
                process.terminate()
                await asyncio.sleep(1)
                
                if process.returncode is None:
                    process.kill()
                    
                logger.info(f"已终止任务进程: {task_id}")
            except Exception as e:
                logger.error(f"终止任务 {task_id} 进程时出错: {str(e)}")
        
        # 更新数据库状态
        self.db_manager.update_task_status(task_id, "cancelled")
        
        return True
    
    def get_running_tasks(self) -> List[str]:
        """获取正在运行的任务列表"""
        return list(self.running_tasks.keys())
    
    def is_task_running(self, task_id: str) -> bool:
        """检查任务是否正在运行"""
        return task_id in self.running_tasks
    
    async def submit_task(
        self,
        command: str,
        tool_name: str,
        scan_target: str,
        parameters: dict = None,
        timeout: int = 300
    ) -> str:
        """
        提交新的异步任务
        
        Args:
            command: 要执行的命令
            tool_name: 工具名称
            scan_target: 扫描目标
            parameters: 任务参数
            timeout: 超时时间
            
        Returns:
            任务ID
        """
        # 生成任务ID
        task_id = str(uuid.uuid4())
        
        # 在数据库中创建任务记录
        self.db_manager.create_task(
            task_id=task_id,
            tool_name=tool_name,
            scan_target=scan_target,
            parameters=parameters or {}
        )
        
        # 定义进度回调
        def progress_callback(tid: str, progress: int):
            self.db_manager.update_task_status(tid, "running", progress=progress)
        
        # 创建并启动异步任务
        task = asyncio.create_task(
            self.execute_command_async(
                task_id=task_id,
                command=command,
                tool_name=tool_name,
                scan_target=scan_target,
                timeout=timeout,
                progress_callback=progress_callback
            )
        )
        
        # 保存任务引用
        self.running_tasks[task_id] = task
        
        logger.info(f"已提交异步任务: {task_id}")
        return task_id


# 全局异步执行器实例
async_executor = AsyncCommandExecutor()

def get_async_executor() -> AsyncCommandExecutor:
    """获取异步执行器实例"""
    return async_executor

# 便捷函数
async def submit_async_command(
    command: str,
    tool_name: str,
    scan_target: str,
    parameters: dict = None,
    timeout: int = 300
) -> str:
    """提交异步命令的便捷函数"""
    return await async_executor.submit_task(
        command=command,
        tool_name=tool_name,
        scan_target=scan_target,
        parameters=parameters,
        timeout=timeout
    )

async def cancel_async_task(task_id: str) -> bool:
    """取消异步任务的便捷函数"""
    return await async_executor.cancel_task(task_id)
