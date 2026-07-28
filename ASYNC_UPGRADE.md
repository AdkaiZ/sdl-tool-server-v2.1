# SDL Tool Server 异步化改造说明

## 概述

本次改造将SDL Tool Server从同步执行模式升级为异步执行模式，大大提升了系统的并发处理能力和用户体验。

## 主要改进

### 1. 异步任务执行
- **之前**: 扫描工具同步执行，用户需要等待扫描完成
- **现在**: 扫描任务异步执行，立即返回任务ID，用户可以查询进度

### 2. 任务管理系统
- 完整的任务生命周期管理
- 任务状态跟踪（pending/running/completed/failed/cancelled）
- 任务进度监控
- 任务取消功能

### 3. 报告管理
- 统一的报告存储和查询
- JSON格式报告内容获取
- 报告下载功能
- 报告摘要生成

## 新增接口

### 任务管理接口

#### 1. 获取任务状态
```
GET /api/tasks/{task_id}/status
```
返回任务的详细状态信息，包括进度、执行时间、报告路径等。

#### 2. 获取任务列表
```
GET /api/tasks?tool_name={tool}&status={status}&page={page}&page_size={size}
```
支持按工具类型、状态筛选，分页查询任务列表。

#### 3. 取消任务
```
DELETE /api/tasks/{task_id}
```
取消正在运行或等待中的任务。

#### 4. 获取任务日志
```
GET /api/tasks/{task_id}/logs
```
获取任务执行日志信息。

### 报告管理接口

#### 1. 获取报告内容
```
GET /api/tasks/{task_id}/report/content
```
获取JSON格式的报告内容，包含报告摘要。

#### 2. 下载报告文件
```
GET /api/tasks/{task_id}/report/download
```
下载原始报告文件。

### 工具接口变化

#### Joern工具示例

**异步接口（推荐）:**
```
POST /api/tools/joern/scan
```
返回：
```json
{
  "task_id": "uuid",
  "status": "pending",
  "message": "任务已提交",
  "tool_name": "joern",
  "scan_target": "/path/to/code",
  "created_at": "2023-12-15T10:30:00",
  "estimated_duration": 300
}
```

**同步接口（兼容性）:**
```
POST /api/tools/joern/scan-sync
```
保持原有的同步行为，直接返回执行结果。

## 使用流程

### 异步扫描流程

1. **提交扫描任务**
   ```bash
   curl -X POST "http://localhost:8000/api/tools/joern/scan" \
        -H "Content-Type: application/json" \
        -d '{
          "inputPath": "/path/to/source",
          "sinks": ["exec", "eval"],
          "sources": ["request.args"]
        }'
   ```

2. **查询任务状态**
   ```bash
   curl "http://localhost:8000/api/tasks/{task_id}/status"
   ```

3. **获取报告内容**
   ```bash
   curl "http://localhost:8000/api/tasks/{task_id}/report/content"
   ```

### 任务状态说明

- **pending**: 任务已提交，等待执行
- **running**: 任务正在执行中
- **completed**: 任务执行成功
- **failed**: 任务执行失败
- **cancelled**: 任务被取消

## 配置说明

### 新增配置项

```yaml
# 异步任务设置
redis_url: "redis://localhost:6379/0"
celery_broker_url: "redis://localhost:6379/0"
celery_result_backend: "redis://localhost:6379/0"
max_concurrent_tasks: 5
task_result_expires: 3600

# 数据库设置
database_url: "sqlite:///./database/tasks.db"
database_dir: "./database"
```

### 环境变量支持

```bash
export SDL_TOOL_REDIS_URL="redis://localhost:6379/0"
export SDL_TOOL_MAX_CONCURRENT_TASKS=10
export SDL_TOOL_DATABASE_URL="sqlite:///./database/tasks.db"
```

## 部署说明

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 启动Redis（可选）
```bash
# 如果需要使用Celery，启动Redis
redis-server
```

### 3. 启动服务器
```bash
uvicorn app.main:app --reload --port 8000
```

### 4. 测试功能
```bash
python test_async.py
```

## 数据库

系统使用SQLite数据库存储任务信息，数据库文件位于 `./database/tasks.db`。

### 任务表结构
- task_id: 任务唯一标识
- tool_name: 工具名称
- status: 任务状态
- scan_target: 扫描目标
- parameters: 任务参数（JSON）
- created_at/started_at/completed_at: 时间戳
- report_path: 报告文件路径
- execution_time: 执行时间
- error_message: 错误信息
- progress: 进度百分比

## 兼容性

### 向后兼容
- 保留所有原有的同步接口（添加`-sync`后缀）
- 原有的API调用方式仍然有效
- 配置文件格式保持兼容

### 迁移建议
1. 新的集成建议使用异步接口
2. 现有集成可以逐步迁移到异步模式
3. 可以同时使用同步和异步接口

## 性能优化

### 并发控制
- 通过`max_concurrent_tasks`控制同时运行的任务数量
- 避免系统资源过载

### 资源管理
- 自动清理过期的任务结果
- 报告文件的生命周期管理

## 监控和日志

### 任务监控
- 实时任务状态跟踪
- 任务执行时间统计
- 失败任务分析

### 日志记录
- 详细的任务执行日志
- 错误信息记录
- 性能指标收集

## 故障排除

### 常见问题

1. **任务一直处于pending状态**
   - 检查异步执行器是否正常工作
   - 查看服务器日志

2. **报告文件不存在**
   - 检查报告目录权限
   - 确认任务是否执行成功

3. **数据库连接错误**
   - 检查数据库文件路径
   - 确认目录权限

### 调试命令

```bash
# 查看任务列表
curl "http://localhost:8000/api/tasks"

# 查看特定任务状态
curl "http://localhost:8000/api/tasks/{task_id}/status"

# 查看系统信息
curl "http://localhost:8000/api/system/info"
```

## 未来扩展

### 计划功能
1. WebSocket实时通信
2. 任务优先级队列
3. 分布式任务执行
4. 更多工具的异步支持
5. 任务执行统计和分析

### 扩展接口
- 批量任务提交
- 任务依赖管理
- 自定义任务调度
- 结果聚合分析

## 总结

异步化改造显著提升了SDL Tool Server的性能和可用性：

- **响应速度**: 接口响应时间从分钟级降低到毫秒级
- **并发能力**: 支持多个扫描任务同时执行
- **用户体验**: 任务状态实时查询，无需长时间等待
- **系统稳定性**: 更好的资源管理和错误处理
- **可扩展性**: 为未来功能扩展奠定基础

通过这次改造，SDL Tool Server已经具备了企业级应用的基础架构，能够更好地支持大规模的安全扫描需求。
