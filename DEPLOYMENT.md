# SDL Tool Server 部署指南

本文档提供在 CentOS 7.9 环境下部署 SDL Tool Server 的详细步骤。

## 系统要求

- **操作系统**: CentOS 7.9
- **Python 版本**: 3.11.0+
- **工具依赖**:
  - Java (OpenJDK 11+)
  - Go (最新稳定版)
  - 其他各工具的依赖

## 基础环境配置

### 1. 更新系统

```bash
sudo yum update -y
sudo yum install -y epel-release
sudo yum update -y
```

### 2. 安装基础开发工具

```bash
sudo yum groupinstall -y "Development Tools"
sudo yum install -y wget curl vim git
```

### 3. 安装 Python 3.11

CentOS 7.9 默认的 Python 版本较旧，需要安装 Python 3.11:

```bash
# 安装依赖
sudo yum install -y openssl-devel bzip2-devel libffi-devel xz-devel

# 下载并编译 Python 3.11
cd /tmp
wget https://www.python.org/ftp/python/3.11.0/Python-3.11.0.tgz
tar xf Python-3.11.0.tgz
cd Python-3.11.0
./configure --enable-optimizations
sudo make altinstall  # 使用 altinstall 避免覆盖系统 Python

# 验证安装
python3.11 --version
```

### 4. 安装 Java (OpenJDK 11)

```bash
sudo yum install -y java-11-openjdk java-11-openjdk-devel

# 验证安装
java -version
```

### 5. 安装 Go

```bash
cd /tmp
wget https://go.dev/dl/go1.21.0.linux-amd64.tar.gz
sudo tar -C /usr/local -xzf go1.21.0.linux-amd64.tar.gz

# 配置环境变量
echo 'export PATH=$PATH:/usr/local/go/bin' | sudo tee -a /etc/profile.d/go.sh
source /etc/profile.d/go.sh

# 验证安装
go version
```

## 安装工具

### 1. 安装 Joern

```bash
# 安装依赖
sudo yum install -y unzip

# 下载并安装 Joern
cd /tmp
wget https://github.com/joernio/joern/releases/latest/download/joern-install.sh
chmod +x joern-install.sh
sudo ./joern-install.sh --install-dir /usr/local/joern

# 添加到 PATH
echo 'export PATH=$PATH:/usr/local/joern/joern-cli' | sudo tee -a /etc/profile.d/joern.sh
source /etc/profile.d/joern.sh

# 验证安装
joern --help
```

### 2. 安装 Dependency-Check

```bash
# 下载并安装 Dependency-Check
cd /tmp
wget https://github.com/jeremylong/DependencyCheck/releases/download/v7.4.4/dependency-check-7.4.4-release.zip
unzip dependency-check-7.4.4-release.zip -d /opt
sudo mv /opt/dependency-check /usr/local/

# 添加到 PATH
echo 'export PATH=$PATH:/usr/local/dependency-check/bin' | sudo tee -a /etc/profile.d/dependency-check.sh
source /etc/profile.d/dependency-check.sh

# 验证安装
dependency-check.sh --version
```

### 3. 安装 Maven

```bash
# 下载并安装 Maven
cd /tmp
wget https://dlcdn.apache.org/maven/maven-3/3.9.5/binaries/apache-maven-3.9.5-bin.tar.gz
sudo tar -xf apache-maven-3.9.5-bin.tar.gz -C /opt
sudo ln -s /opt/apache-maven-3.9.5 /opt/maven

# 添加到 PATH
echo 'export MAVEN_HOME=/opt/maven' | sudo tee -a /etc/profile.d/maven.sh
echo 'export PATH=$PATH:$MAVEN_HOME/bin' | sudo tee -a /etc/profile.d/maven.sh
source /etc/profile.d/maven.sh

# 验证安装
mvn -version
```

### 4. 安装 Nuclei

```bash
# 使用 Go 安装 Nuclei
go install -v github.com/projectdiscovery/nuclei/v2/cmd/nuclei@latest

# 添加 Go bin 目录到 PATH
echo 'export PATH=$PATH:$HOME/go/bin' | sudo tee -a /etc/profile.d/go-bins.sh
source /etc/profile.d/go-bins.sh

# 验证安装
nuclei -version
```

### 5. 安装 Katana

```bash
# 使用 Go 安装 Katana
go install github.com/projectdiscovery/katana/cmd/katana@latest

# 验证安装
katana -version
```

### 6. 安装 Syft

```bash
# 下载并安装 Syft
curl -sSfL https://raw.githubusercontent.com/anchore/syft/main/install.sh | sh -s -- -b /usr/local/bin

# 验证安装
syft version
```

### 7. 安装 Git

```bash
# 安装 Git
sudo yum install -y git

# 验证安装
git --version
```

## 部署 SDL Tool Server

### 1. 克隆项目

```bash
# 创建应用目录
sudo mkdir -p /opt/sdl-tool-server
sudo chown $(whoami) /opt/sdl-tool-server

# 克隆项目
git clone <repository-url> /opt/sdl-tool-server
cd /opt/sdl-tool-server
```

### 2. 创建 Python 虚拟环境并安装依赖

```bash
# 创建虚拟环境
python3.11 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 3. 配置服务

编辑 `config.yaml` 文件，配置工具路径和服务器设置：

```yaml
# 服务器设置
server_port: 8000
log_level: "INFO"

# 命令执行设置
default_timeout: 300

# 路径设置
reports_dir: "/opt/sdl-tool-server/reports"
uploads_dir: "/opt/sdl-tool-server/uploads"
scripts_dir: "/opt/sdl-tool-server/scripts"

# 工具路径设置
tools:
  joern: "/usr/local/joern/joern-cli/joern"
  dependency_check: "/usr/local/dependency-check/bin/dependency-check.sh"
  maven: "/opt/maven/bin/mvn"
  nuclei: "$HOME/go/bin/nuclei"
  katana: "$HOME/go/bin/katana"
  syft: "/usr/local/bin/syft"
  git: "/usr/bin/git"
```

### 4. 创建必要的目录

```bash
mkdir -p /opt/sdl-tool-server/reports
mkdir -p /opt/sdl-tool-server/uploads
```

### 5. 配置为 systemd 服务

创建 systemd 服务文件:

```bash
sudo tee /etc/systemd/system/sdl-tool-server.service > /dev/null << 'EOF'
[Unit]
Description=SDL Tool Server
After=network.target

[Service]
User=<your-username>
Group=<your-group>
WorkingDirectory=/opt/sdl-tool-server
ExecStart=/opt/sdl-tool-server/venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
Restart=on-failure
RestartSec=5
Environment="PYTHONPATH=/opt/sdl-tool-server"

[Install]
WantedBy=multi-user.target
EOF
```

替换 `<your-username>` 和 `<your-group>` 为适当的用户和组。

### 6. 启动服务并设置开机自启

```bash
# 重新加载 systemd 配置
sudo systemctl daemon-reload

# 启动服务
sudo systemctl start sdl-tool-server

# 检查服务状态
sudo systemctl status sdl-tool-server

# 设置开机自启
sudo systemctl enable sdl-tool-server
```

## 使用 Nginx 作为反向代理 (可选)

为提高安全性和性能，可以配置 Nginx 作为反向代理：

### 1. 安装 Nginx

```bash
sudo yum install -y nginx
```

### 2. 配置 Nginx

创建配置文件:

```bash
sudo tee /etc/nginx/conf.d/sdl-tool-server.conf > /dev/null << 'EOF'
server {
    listen 80;
    server_name your-server-name.com;  # 替换为您的域名或IP地址

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # 提高上传文件大小限制 (默认为1m)
    client_max_body_size 50m;
}
EOF
```

### 3. 启动 Nginx 并设置开机自启

```bash
# 检查配置语法
sudo nginx -t

# 启动 Nginx
sudo systemctl start nginx

# 设置开机自启
sudo systemctl enable nginx
```

## 防火墙配置

如果开启了防火墙，需要放行相应端口：

```bash
# 放行HTTP端口(80)和应用端口(8000)
sudo firewall-cmd --permanent --add-port=80/tcp
sudo firewall-cmd --permanent --add-port=8000/tcp
sudo firewall-cmd --reload
```

## 日志管理

服务的日志可以通过以下命令查看：

```bash
# 查看服务日志
sudo journalctl -u sdl-tool-server -f
```

## 更新服务

当需要更新服务时，执行以下步骤：

```bash
# 进入项目目录
cd /opt/sdl-tool-server

# 拉取最新代码
git pull

# 激活虚拟环境
source venv/bin/activate

# 更新依赖
pip install -r requirements.txt

# 重启服务
sudo systemctl restart sdl-tool-server
```

## 故障排除

### 1. 服务无法启动

检查日志:

```bash
sudo journalctl -u sdl-tool-server -e
```

常见问题：
- 依赖工具路径错误
- 权限问题
- Python 版本不兼容

### 2. 工具执行失败

检查各工具是否能正常执行:

```bash
# 检查各工具版本
joern --help
dependency-check.sh --version
mvn -version
nuclei -version
katana -version
syft version
```

### 3. 文件上传问题

检查上传目录权限:

```bash
ls -la /opt/sdl-tool-server/uploads
```

确保目录有正确的所有者和权限:

```bash
sudo chown -R <your-username>:<your-group> /opt/sdl-tool-server/uploads
sudo chmod -R 755 /opt/sdl-tool-server/uploads
```

## 性能优化

对于高负载场景，可以考虑以下优化：

1. 增加 Uvicorn workers 数量（通常设置为 CPU 核心数的 2 倍）
2. 启用 Nginx 缓存
3. 使用 Redis 作为缓存服务，避免重复执行相同的工具命令
4. 配置更大的超时时间，以适应大型项目的分析需求

## 自动清理报告和上传文件 (可选)

为避免磁盘空间耗尽，可以设置定期清理旧文件的 cron 任务：

```bash
# 编辑 crontab
crontab -e

# 添加以下行（每天凌晨 2 点删除 7 天前的报告和上传文件）
0 2 * * * find /opt/sdl-tool-server/reports -type f -mtime +7 -delete
0 2 * * * find /opt/sdl-tool-server/uploads -type f -mtime +7 -delete
```

## 监控与警报 (可选)

对于生产环境，建议配置基本的监控:

1. CPU 和内存使用率
2. 磁盘空间使用情况
3. HTTP 响应时间和错误率
4. 进程存活检测

可以使用 Prometheus + Grafana 或简单的脚本来实现监控和警报。
