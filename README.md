# 百度网盘自动上传工具

一个Python脚本，支持自动将本地文件上传到百度网盘。

## 功能特性

- ✅ 单文件上传
- ✅ 批量上传（整个文件夹）
- ✅ 大文件分片上传（支持超过4MB的文件）
- ✅ 秒传支持（相同文件秒传）
- ✅ 上传进度显示
- ✅ 查看网盘空间
- ✅ 列出网盘文件

## 安装依赖

```bash
pip install requests
```

## 首次使用配置

### 1. 申请百度网盘开发者应用

1. 访问 [百度网盘开放平台](https://pan.baidu.com/union/doc/)
2. 注册/登录开发者账号
3. 创建应用，获取 `APP_KEY` 和 `SECRET_KEY`
4. 将应用类型设置为"软件"，确保有文件API权限

### 2. 配置应用信息

编辑 `config.json` 文件，填入你的应用信息：

```json
{
  "app_key": "你的APP_KEY",
  "secret_key": "你的SECRET_KEY",
  "access_token": ""
}
```

### 3. 进行授权

运行授权命令：

```bash
python baidu_netdisk_uploader.py auth
```

按照提示：
1. 在浏览器中打开显示的授权链接
2. 登录百度账号并授权
3. 复制授权后显示的授权码
4. 粘贴到程序中

授权成功后，`access_token` 会自动保存到 `config.json`。

## 使用方法

### 命令行使用

```bash
# 查看帮助
python baidu_netdisk_uploader.py help

# 上传单个文件
python baidu_netdisk_uploader.py upload -f "C:\Documents\test.txt"

# 上传文件到指定目录
python baidu_netdisk_uploader.py upload -f "C:\Documents\report.pdf" -r "/工作文件"

# 上传整个文件夹
python baidu_netdisk_uploader.py upload -f "C:\Documents\MyProject" -r "/项目备份"

# 查看网盘空间
python baidu_netdisk_uploader.py quota

# 列出网盘文件
python baidu_netdisk_uploader.py list -d "/"
```

### Python代码中使用

```python
from baidu_netdisk_uploader import BaiduNetdiskUploader

# 创建上传器实例（自动从config.json读取配置）
uploader = BaiduNetdiskUploader()

# 上传单个文件
result = uploader.upload_file(
    local_path="C:/Documents/test.txt",
    remote_path="/我的资源/备份"
)
print(result)

# 上传整个文件夹
results = uploader.upload_folder(
    local_folder="C:/Documents/MyFolder",
    remote_folder="/项目备份"
)

# 查看网盘空间
quota = uploader.get_quota()
print(f"已用空间: {quota['used'] / 1024**3:.2f} GB")

# 列出文件
files = uploader.list_files("/我的资源")
for f in files.get('list', []):
    print(f['server_filename'])
```

### 带进度回调的上传

```python
def progress_callback(uploaded, total, percent):
    print(f"上传进度: {percent:.1f}% ({uploaded}/{total} bytes)")

uploader.upload_file(
    "large_file.zip",
    "/备份",
    callback=progress_callback
)
```

## 定时自动上传

可以配合Windows任务计划程序实现定时自动上传：

1. 创建批处理文件 `auto_upload.bat`：

```batch
@echo off
cd /d C:\Users\HP\Desktop\python
python baidu_netdisk_uploader.py upload -f "C:\要备份的文件夹" -r "/自动备份"
```

2. 打开"任务计划程序"
3. 创建基本任务，设置触发时间
4. 操作选择"启动程序"，选择上面的批处理文件

## 常见问题

### Q: 提示"access_token无效"
A: 授权token已过期，需要重新运行 `python baidu_netdisk_uploader.py auth` 进行授权

### Q: 上传大文件很慢
A: 这是正常现象，大文件需要分片上传。可以检查网络状况

### Q: 提示"errno: 31034"
A: 命中接口频控，请稍后再试

### Q: 如何上传到网盘的指定目录？
A: 使用 `-r` 参数指定目标目录，例如 `-r "/工作/项目文件"`

## API限制说明

- 普通用户每天API调用次数有限制
- 单个文件需要分片上传（每片4MB）
- 建议不要频繁调用，避免触发限流

## 文件说明

- `baidu_netdisk_uploader.py` - 主程序
- `config.json` - 配置文件（存储API密钥）
- `README.md` - 使用说明

## License

MIT License
