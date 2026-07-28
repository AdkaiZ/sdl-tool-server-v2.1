# SDL Tool Server

SDL Tool Server 是一个对内个人使用的工具服务，为多个安全工具提供统一的 RESTful API 接口。

## 项目概述

本项目旨在通过 Python 语言将多个安全和开发工具的功能封装为完整可用的 Web 接口，使工具能够通过 HTTP 请求轻松调用。主要包括以下工具：

- **Joern**：代码静态分析工具
- **Dependency-Check**：依赖漏洞扫描工具
- **Maven**：项目构建工具，提供依赖分析功能
- **Nuclei**：漏洞扫描工具
- **Katana**：网站爬虫工具
- **Syft**：软件物料清单(SBOM)分析工具
- **Git**：代码版本控制工具，提供代码克隆功能

## 环境要求

- **操作系统:** CentOS 7.9
- **Python 版本:** 3.11.0+
- **依赖环境:**
  - Java (OpenJDK 11 或更高版本)
  - Go (最新稳定版，用于 Nuclei 和 Katana)

## 安装与配置

### 1. 安装依赖

首先，克隆本项目并安装所需的 Python 依赖：

```bash
# 克隆项目
git clone <repository-url> sdl-tool-server
cd sdl-tool-server

# 创建并激活虚拟环境 (推荐)
python3 -m venv venv
source venv/bin/activate  # Linux/MacOS
# 或
# venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置服务

服务器的配置通过 `config.yaml` 文件管理。默认配置如下，请根据实际环境修改：

```yaml
# 服务器设置
server_port: 8000
log_level: "INFO"

# 命令执行设置
default_timeout: 300  # 默认命令超时时间（秒）

# 路径设置
reports_dir: "./reports"
uploads_dir: "./uploads"
scripts_dir: "./scripts"

# 工具路径设置 (根据实际安装路径修改)
tools:
  joern: "/usr/local/bin/joern"
  dependency_check: "/usr/local/bin/dependency-check.sh"
  maven: "/usr/bin/mvn"
  nuclei: "/usr/local/bin/nuclei"
  katana: "/usr/local/bin/katana"
  syft: "/usr/local/bin/syft"
  git: "/usr/bin/git"
```

### 3. 启动服务

运行以下命令启动服务：

```bash
# 开发模式启动
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 生产模式启动
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

## API 概览

服务提供以下主要 API 端点：

### 通用 API

- `GET /api/tools/check/{tool_name}` - 检查工具状态
- `POST /api/tools/command` - 执行通用命令
- `POST /api/tools/upload` - 上传文件
- `GET /api/tools/report?path={report_path}` - 获取报告内容

### 工具专用 API

- **Joern**
  - `POST /api/tools/joern/scan` - 执行 Joern 代码分析

- **Dependency-Check**
  - `POST /api/tools/dependency-check/scan` - 执行依赖漏洞扫描

- **Maven**
  - `POST /api/tools/maven/scan` - 执行 Maven 依赖分析

- **Syft**
  - `POST /api/tools/syft/scan` - 执行软件物料清单分析

- **Nuclei**
  - `POST /api/tools/nuclei/scan` - 执行漏洞扫描
  - `POST /api/tools/nuclei/validate` - 验证模板格式

- **Katana**
  - `POST /api/tools/katana/scan` - 执行网站爬虫

- **Git**
  - `POST /api/tools/git/clone` - 克隆 Git 仓库
  - `GET /api/tools/git/status` - 检查 Git 工具状态

## 命令行参数

启动服务器时可以使用以下命令行参数覆盖配置文件中的设置：

- `--port` - 服务器监听端口
- `--log-level` - 日志级别（DEBUG、INFO、WARNING、ERROR、CRITICAL）
- `--timeout` - 默认命令执行超时时间（秒）
- `--config` - 配置文件路径

例如：

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --log-level debug
```

## 环境变量

配置也可以通过环境变量设置，所有环境变量都以 `SDL_TOOL_` 为前缀：

- `SDL_TOOL_SERVER_PORT` - 服务器监听端口
- `SDL_TOOL_LOG_LEVEL` - 日志级别
- `SDL_TOOL_DEFAULT_TIMEOUT` - 默认命令执行超时时间
- `SDL_TOOL_REPORTS_DIR` - 报告保存目录
- `SDL_TOOL_UPLOADS_DIR` - 上传文件保存目录
- `SDL_TOOL_SCRIPTS_DIR` - 脚本文件目录
- `SDL_TOOL_TOOL_JOERN` - Joern 工具路径
- `SDL_TOOL_TOOL_DEPENDENCY_CHECK` - Dependency-Check 工具路径
- `SDL_TOOL_TOOL_MAVEN` - Maven 工具路径
- `SDL_TOOL_TOOL_NUCLEI` - Nuclei 工具路径
- `SDL_TOOL_TOOL_KATANA` - Katana 工具路径
- `SDL_TOOL_TOOL_SYFT` - Syft 工具路径
- `SDL_TOOL_TOOL_GIT` - Git 工具路径

## 文档

- 有关 API 详细文档，请参阅 [TESTING.md](TESTING.md)
- 有关服务器部署指南，请参阅 [DEPLOYMENT.md](DEPLOYMENT.md)
- 交互式 API 文档可通过访问 `/docs` 获取
