import os
import subprocess
import threading
import time
import logging
from typing import Dict, List, Tuple, Optional, Any

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("command-executor")

class CommandExecutor:
    """
    用于执行外部命令行工具的执行器。
    支持实时捕获输出、超时管理和进程终止功能。
    """
    
    @staticmethod
    def run_command(command: str, timeout: int = 300) -> Dict[str, Any]:
        """
        执行命令并返回结果。
        
        Args:
            command: 要执行的命令行字符串
            timeout: 命令执行超时时间（秒），默认为300秒（5分钟）
            
        Returns:
            包含stdout、stderr、returncode和success状态的字典
        """
        logger.info(f"执行命令: {command}")
        logger.info(f"超时设置: {timeout}秒")
        
        # 输出缓存
        stdout_lines = []
        stderr_lines = []
        
        # 创建进程
        process = subprocess.Popen(
            command,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            # 在Windows上不支持preexec_fn=os.setsid，所以我们跳过这一步
        )
        
        # 创建线程来读取输出
        def read_output(pipe, lines_list):
            for line in iter(pipe.readline, ''):
                if line:
                    lines_list.append(line)
                    logger.debug(line.strip())
            pipe.close()
        
        # 启动读取线程
        stdout_thread = threading.Thread(target=read_output, args=(process.stdout, stdout_lines))
        stderr_thread = threading.Thread(target=read_output, args=(process.stderr, stderr_lines))
        
        stdout_thread.daemon = True
        stderr_thread.daemon = True
        
        stdout_thread.start()
        stderr_thread.start()
        
        # 等待进程完成或超时
        try:
            returncode = process.wait(timeout=timeout)
            stdout_thread.join()
            stderr_thread.join()
            
            success = returncode == 0
            logger.info(f"命令执行完成，返回码: {returncode}, 成功: {success}")
            
        except subprocess.TimeoutExpired:
            logger.error(f"命令执行超时 ({timeout}秒)")
            
            # 终止进程
            try:
                process.terminate()
                time.sleep(1)  # 给进程一点时间来终止
                
                if process.poll() is None:  # 如果进程仍在运行
                    logger.warning("进程未能正常终止，强制结束进程")
                    process.kill()  # 强制结束
            except Exception as e:
                logger.error(f"终止进程时出错: {str(e)}")
            
            # 确保线程结束
            stdout_thread.join(1)
            stderr_thread.join(1)
            
            returncode = -1  # 超时的返回码
            success = False
        
        # 合并输出
        stdout = ''.join(stdout_lines)
        stderr = ''.join(stderr_lines)
        
        return {
            "stdout": stdout,
            "stderr": stderr,
            "returncode": returncode,
            "success": success
        }

# 便捷函数，可以直接导入使用
def run_command(command: str, timeout: int = 300) -> Dict[str, Any]:
    """执行命令的便捷函数"""
    return CommandExecutor.run_command(command, timeout)
