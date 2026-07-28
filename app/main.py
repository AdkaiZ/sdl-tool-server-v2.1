from fastapi import FastAPI
import logging
from fastapi.middleware.cors import CORSMiddleware

# 导入路由
from .routers import system, files, tasks
from .routers.tools import joern, dependency_check, maven, syft, nuclei, katana, git

# 配置
from .config import get_settings

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("sdl-tool-server")

# 创建FastAPI应用
app = FastAPI(
    title="SDL Tool Server",
    description="A server to expose security tools via a RESTful API.",
    version="1.0.0",
)

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许所有来源，在生产环境中应该限制
    allow_credentials=True,
    allow_methods=["*"],  # 允许所有方法
    allow_headers=["*"],  # 允许所有头
)

# 添加根路由
@app.get("/")
def read_root():
    """服务器欢迎页面"""
    return {"message": "Welcome to the SDL Tool Server"}

# 添加系统路由
app.include_router(system.router)

# 添加文件路由
app.include_router(files.router)

# 添加任务管理路由
app.include_router(tasks.router)

# 添加工具路由
app.include_router(joern.router)
app.include_router(dependency_check.router)
app.include_router(maven.router)
app.include_router(syft.router)
app.include_router(nuclei.router)
app.include_router(katana.router)
app.include_router(git.router)

# 启动时的事件
@app.on_event("startup")
async def startup_event():
    """服务器启动时的事件"""
    settings = get_settings()
    logger.info(f"服务器启动在端口 {settings.server_port}")
    logger.info(f"日志级别: {settings.log_level}")
    logger.info(f"报告目录: {settings.reports_dir}")
    logger.info(f"上传目录: {settings.uploads_dir}")
    logger.info(f"脚本目录: {settings.scripts_dir}")
    
    # 记录工具路径
    logger.info("工具路径:")
    logger.info(f"  Joern: {settings.tools.joern}")
    logger.info(f"  Dependency-Check: {settings.tools.dependency_check}")
    logger.info(f"  Maven: {settings.tools.maven}")
    logger.info(f"  Nuclei: {settings.tools.nuclei}")
    logger.info(f"  Katana: {settings.tools.katana}")
    logger.info(f"  Syft: {settings.tools.syft}")
    logger.info(f"  Git: {settings.tools.git}")
