# SDL Tool Server API 测试文档

本文档提供 SDL Tool Server 所有 API 接口的详细使用说明和测试示例。您可以使用这些示例来测试服务器是否正常工作，以及如何正确调用各个接口。

## 交互式 API 文档

启动服务器后，您可以访问以下地址查看交互式 API 文档：

```
http://localhost:8000/docs
```

这个页面由 FastAPI 自动生成，提供完整的 API 规范，并允许您直接从浏览器测试各个接口。

## 通用测试工具

推荐使用以下工具进行 API 测试：

- **curl**: 命令行工具，适合基本的 API 测试和自动化脚本
- **Postman**: 图形界面工具，适合复杂的 API 测试和团队协作
- **n8n**: 工作流自动化工具，适合创建复杂的 API 工作流

## 通用 API 测试

### 检查工具状态

**接口**: `GET /api/tools/check/{tool_name}`

**curl 示例**:

```bash
# 检查 joern 工具状态
curl -X GET "http://localhost:8000/api/tools/check/joern"

# 检查 nuclei 工具状态
curl -X GET "http://localhost:8000/api/tools/check/nuclei"
```

**预期响应**:

```json
{
  "tool": "joern",
  "version": "1.1.0",
  "install_path": "/usr/local/bin/joern",
  "is_available": true,
  "check_method": "--help"
}
```

### 执行通用命令

**接口**: `POST /api/tools/command`

**curl 示例**:

```bash
# 执行 ls 命令
curl -X POST "http://localhost:8000/api/tools/command" \
     -H "Content-Type: application/json" \
     -d '{"command": "ls -la"}'

# 执行 echo 命令
curl -X POST "http://localhost:8000/api/tools/command" \
     -H "Content-Type: application/json" \
     -d '{"command": "echo Hello, World!"}'
```

**预期响应**:

```json
{
  "stdout": "Hello, World!\n",
  "stderr": "",
  "returncode": 0,
  "success": true
}
```

### 上传文件

**接口**: `POST /api/tools/upload`

**curl 示例**:

```bash
# 上传 YAML 文件
curl -X POST "http://localhost:8000/api/tools/upload" \
     -H "Content-Type: multipart/form-data" \
     -F "file=@/path/to/your/file.yaml"

# 上传 ZIP 文件
curl -X POST "http://localhost:8000/api/tools/upload" \
     -H "Content-Type: multipart/form-data" \
     -F "file=@/path/to/your/archive.zip"
```

**预期响应**:

```json
{
  "status": "success",
  "message": "文件上传成功",
  "fileInfo": {
    "fileName": "file.yaml",
    "fileSize": 2048,
    "fileType": "yaml",
    "file_path": "/path/to/uploads/file_abcdef123456.yaml"
  }
}
```

### 获取报告内容

**接口**: `GET /api/tools/report`

**curl 示例**:

```bash
# 获取报告内容
curl -X GET "http://localhost:8000/api/tools/report?path=/path/to/reports/report.json"
```

**预期响应**: 返回报告文件的原始内容（视文件类型而定）

## 工具专用 API 测试

### Joern 代码分析

**接口**: `POST /api/tools/joern/scan`

**curl 示例**:

```bash
curl -X POST "http://localhost:8000/api/tools/joern/scan" \
     -H "Content-Type: application/json" \
     -d '{
       "inputPath": "/path/to/source/code",
       "sinks": ["com.thoughtworks.xstream.XStream.*"],
       "sources": [".*getParameter.*", ".*getQueryString.*", ".*getHeader.*", ".*getReader.*", ".*getInputStream.*"],
       "vulnerability_name": "XStream Deserialization"
     }'
```

**预期响应**:

```json
{
  "stdout": "Joern 执行的输出内容...",
  "stderr": "",
  "returncode": 0,
  "success": true,
  "report_path": "/path/to/reports/joern_abcdef123456.json"
}
```

### Dependency-Check 漏洞扫描

**接口**: `POST /api/tools/dependency-check/scan`

**curl 示例**:

```bash
curl -X POST "http://localhost:8000/api/tools/dependency-check/scan" \
     -H "Content-Type: application/json" \
     -d '{
       "project_path": "/path/to/project.jar",
       "format": "JSON"
     }'
```

**预期响应**:

```json
{
  "stdout": "Dependency-Check 执行的输出内容...",
  "stderr": "",
  "returncode": 0,
  "success": true,
  "report_path": "/path/to/reports/dependency-check_abcdef123456.json"
}
```

### Maven 依赖分析

**接口**: `POST /api/tools/maven/scan`

**curl 示例**:

```bash
curl -X POST "http://localhost:8000/api/tools/maven/scan" \
     -H "Content-Type: application/json" \
     -d '{
       "project_path": "/path/to/maven/project"
     }'
```

**预期响应**:

```json
{
  "stdout": "Maven 执行的输出内容...",
  "stderr": "",
  "returncode": 0,
  "success": true,
  "report_path": "/path/to/reports/maven_abcdef123456.json"
}
```

### Syft SBOM 分析

**接口**: `POST /api/tools/syft/scan`

**curl 示例**:

```bash
curl -X POST "http://localhost:8000/api/tools/syft/scan" \
     -H "Content-Type: application/json" \
     -d '{
       "project_path": "/path/to/project"
     }'
```

**预期响应**:

```json
{
  "stdout": "Syft 执行的输出内容...",
  "stderr": "",
  "returncode": 0,
  "success": true,
  "report_path": "/path/to/reports/syft_abcdef123456.json"
}
```

### Nuclei 漏洞扫描

**接口**: `POST /api/tools/nuclei/scan`

**curl 示例**:

```bash
curl -X POST "http://localhost:8000/api/tools/nuclei/scan" \
     -H "Content-Type: application/json" \
     -d '{
       "yaml_src": "/path/to/rules.yaml",
       "target": "https://example.com"
     }'
```

**预期响应**:

```json
{
  "stdout": "Nuclei 执行的输出内容...",
  "stderr": "",
  "returncode": 0,
  "success": true,
  "report_path": "/path/to/reports/nuclei_abcdef123456.json"
}
```

### Nuclei 模板验证

**接口**: `POST /api/tools/nuclei/validate`

**curl 示例**:

```bash
curl -X POST "http://localhost:8000/api/tools/nuclei/validate" \
     -H "Content-Type: application/json" \
     -d '{
       "yaml_src": "/path/to/rules.yaml"
     }'
```

**预期响应**:

```json
{
  "stdout": "[INF] All templates validated successfully",
  "stderr": "",
  "returncode": 0,
  "success": true
}
```

### Katana 网站爬虫

**接口**: `POST /api/tools/katana/scan`

**curl 示例**:

```bash
curl -X POST "http://localhost:8000/api/tools/katana/scan" \
     -H "Content-Type: application/json" \
     -d '{
       "target": "https://example.com",
       "depth": 2
     }'
```

**预期响应**:

```json
{
  "raw_output": {
    "stdout": "Katana 执行的输出内容...",
    "stderr": "",
    "returncode": 0,
    "success": true
  },
  "data": {
    "task_id": "e4a2f8b5-3c1d-4b7e-9f0a-6d5c8e1a9b3f",
    "results": [
      {
        "target": "https://example.com",
        "status": "completed",
        "summary": {
          "endpoints_found": 42,
          "scan_duration_ms": 5000
        },
        "endpoints": [
          {
            "url": "https://example.com/page1.html",
            "tag": "a",
            "source": "https://example.com"
          },
          {
            "url": "https://example.com/page2.html",
            "tag": "a",
            "source": "https://example.com"
          }
        ]
      }
    ]
  }
}
```

## 使用 n8n 或其他工作流工具

本服务器的 API 设计很适合与 n8n 等工作流自动化工具集成。例如，您可以创建一个工作流，先使用 Joern 分析代码，然后使用 Dependency-Check 扫描依赖，最后将两个报告合并为一个综合的安全评估报告。

### MCP 集成

本服务器可以作为 MCP (Model Context Protocol) 服务使用。它为大语言模型提供了强大的工具集成能力，通过简单的 API 接口即可调用各种安全和开发工具。
