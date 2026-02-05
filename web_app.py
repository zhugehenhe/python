"""
百度网盘上传工具 - Flask Web界面
提供可视化的文件上传操作界面
"""
import os
import sys
import json
import shutil
import hashlib
import threading
import time
from pathlib import Path
from datetime import datetime
from flask import Flask, render_template_string, request, jsonify, Response
from werkzeug.utils import secure_filename

try:
    import py7zr
except ImportError:
    py7zr = None

try:
    from bypy import ByPy
except ImportError:
    ByPy = None


app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024 * 1024  # 10GB 最大上传限制
app.config['UPLOAD_FOLDER'] = '/data'  # 数据目录

# 全局上传任务状态
upload_tasks = {}

# HTML 模板
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>百度网盘上传工具</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        
        .container {
            max-width: 800px;
            margin: 0 auto;
            background: white;
            border-radius: 20px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }
        
        .header {
            background: linear-gradient(135deg, #2193b0, #6dd5ed);
            color: white;
            padding: 30px;
            text-align: center;
        }
        
        .header h1 {
            font-size: 28px;
            margin-bottom: 10px;
        }
        
        .header p {
            opacity: 0.9;
            font-size: 14px;
        }
        
        .content {
            padding: 30px;
        }
        
        .upload-area {
            border: 3px dashed #ddd;
            border-radius: 15px;
            padding: 40px;
            text-align: center;
            transition: all 0.3s;
            cursor: pointer;
            margin-bottom: 20px;
        }
        
        .upload-area:hover, .upload-area.dragover {
            border-color: #667eea;
            background: #f8f9ff;
        }
        
        .upload-icon {
            font-size: 60px;
            margin-bottom: 15px;
        }
        
        .upload-text {
            color: #666;
            margin-bottom: 10px;
        }
        
        .upload-hint {
            color: #999;
            font-size: 12px;
        }
        
        .form-group {
            margin-bottom: 20px;
        }
        
        .form-group label {
            display: block;
            margin-bottom: 8px;
            font-weight: 600;
            color: #333;
        }
        
        .form-group input, .form-group select {
            width: 100%;
            padding: 12px 15px;
            border: 2px solid #eee;
            border-radius: 10px;
            font-size: 14px;
            transition: border-color 0.3s;
        }
        
        .form-group input:focus, .form-group select:focus {
            outline: none;
            border-color: #667eea;
        }
        
        .form-row {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 15px;
        }
        
        .file-list {
            margin: 20px 0;
            max-height: 200px;
            overflow-y: auto;
        }
        
        .file-item {
            display: flex;
            align-items: center;
            padding: 10px 15px;
            background: #f8f9fa;
            border-radius: 8px;
            margin-bottom: 8px;
        }
        
        .file-item .file-name {
            flex: 1;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }
        
        .file-item .file-size {
            color: #666;
            font-size: 12px;
            margin-left: 10px;
        }
        
        .file-item .remove-btn {
            background: #ff6b6b;
            color: white;
            border: none;
            border-radius: 50%;
            width: 24px;
            height: 24px;
            cursor: pointer;
            margin-left: 10px;
        }
        
        .btn {
            width: 100%;
            padding: 15px;
            border: none;
            border-radius: 10px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s;
        }
        
        .btn-primary {
            background: linear-gradient(135deg, #667eea, #764ba2);
            color: white;
        }
        
        .btn-primary:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 20px rgba(102, 126, 234, 0.4);
        }
        
        .btn-primary:disabled {
            background: #ccc;
            cursor: not-allowed;
            transform: none;
            box-shadow: none;
        }
        
        .progress-section {
            margin-top: 20px;
            display: none;
        }
        
        .progress-section.active {
            display: block;
        }
        
        .progress-header {
            display: flex;
            justify-content: space-between;
            margin-bottom: 10px;
        }
        
        .progress-bar {
            height: 20px;
            background: #eee;
            border-radius: 10px;
            overflow: hidden;
        }
        
        .progress-fill {
            height: 100%;
            background: linear-gradient(90deg, #667eea, #764ba2);
            border-radius: 10px;
            transition: width 0.3s;
            width: 0%;
        }
        
        .status-log {
            margin-top: 15px;
            background: #f8f9fa;
            border-radius: 10px;
            padding: 15px;
            max-height: 200px;
            overflow-y: auto;
            font-family: monospace;
            font-size: 13px;
        }
        
        .status-log .log-item {
            padding: 5px 0;
            border-bottom: 1px solid #eee;
        }
        
        .status-log .log-item:last-child {
            border-bottom: none;
        }
        
        .status-log .log-time {
            color: #999;
            margin-right: 10px;
        }
        
        .status-log .log-success {
            color: #28a745;
        }
        
        .status-log .log-error {
            color: #dc3545;
        }
        
        .status-log .log-info {
            color: #17a2b8;
        }
        
        .checkbox-group {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        
        .checkbox-group input[type="checkbox"] {
            width: 20px;
            height: 20px;
        }
        
        .auth-section {
            background: #fff3cd;
            border: 1px solid #ffc107;
            border-radius: 10px;
            padding: 15px;
            margin-bottom: 20px;
        }
        
        .auth-section h3 {
            color: #856404;
            margin-bottom: 10px;
        }
        
        .auth-section p {
            color: #856404;
            font-size: 14px;
        }
        
        @media (max-width: 600px) {
            .form-row {
                grid-template-columns: 1fr;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📤 百度网盘上传工具</h1>
            <p>支持分包压缩 | 密码加密 | 后缀修改</p>
        </div>
        
        <div class="content">
            <!-- 授权状态检查 -->
            <div id="authSection" class="auth-section" style="display: none;">
                <h3>⚠️ 需要授权</h3>
                <p>首次使用请在终端运行 <code>python baidu_uploader.py --auth</code> 完成百度网盘授权</p>
            </div>
            
            <!-- 文件选择区域 -->
            <div class="upload-area" id="uploadArea" onclick="document.getElementById('fileInput').click()">
                <div class="upload-icon">📁</div>
                <div class="upload-text">点击选择文件或拖拽文件到此处</div>
                <div class="upload-hint">支持任意文件格式，大文件会自动分包</div>
            </div>
            <input type="file" id="fileInput" multiple style="display: none;" onchange="handleFiles(this.files)">
            
            <!-- 已选文件列表 -->
            <div class="file-list" id="fileList"></div>
            
            <!-- 配置选项 -->
            <div class="form-row">
                <div class="form-group">
                    <label>🔐 压缩密码（可选）</label>
                    <input type="password" id="password" placeholder="留空则不加密">
                </div>
                <div class="form-group">
                    <label>📦 分包大小（MB）</label>
                    <input type="number" id="splitSize" value="100" min="10" max="2000">
                </div>
            </div>
            
            <div class="form-row">
                <div class="form-group">
                    <label>📝 文件后缀</label>
                    <select id="suffix">
                        <option value=".dat">.dat（推荐）</option>
                        <option value=".bin">.bin</option>
                        <option value=".bak">.bak</option>
                        <option value="">保持原后缀</option>
                    </select>
                </div>
                <div class="form-group">
                    <label>📂 远程目录</label>
                    <input type="text" id="remoteDir" value="/backup" placeholder="/backup">
                </div>
            </div>
            
            <div class="form-group">
                <div class="checkbox-group">
                    <input type="checkbox" id="compress" checked>
                    <label for="compress">启用压缩（推荐）</label>
                </div>
            </div>
            
            <!-- 上传按钮 -->
            <button class="btn btn-primary" id="uploadBtn" onclick="startUpload()" disabled>
                开始上传
            </button>
            
            <!-- 进度显示 -->
            <div class="progress-section" id="progressSection">
                <div class="progress-header">
                    <span id="progressText">准备中...</span>
                    <span id="progressPercent">0%</span>
                </div>
                <div class="progress-bar">
                    <div class="progress-fill" id="progressFill"></div>
                </div>
                <div class="status-log" id="statusLog"></div>
            </div>
        </div>
    </div>
    
    <script>
        let selectedFiles = [];
        let uploadTaskId = null;
        
        // 拖拽文件支持
        const uploadArea = document.getElementById('uploadArea');
        
        uploadArea.addEventListener('dragover', (e) => {
            e.preventDefault();
            uploadArea.classList.add('dragover');
        });
        
        uploadArea.addEventListener('dragleave', () => {
            uploadArea.classList.remove('dragover');
        });
        
        uploadArea.addEventListener('drop', (e) => {
            e.preventDefault();
            uploadArea.classList.remove('dragover');
            handleFiles(e.dataTransfer.files);
        });
        
        // 处理文件选择
        function handleFiles(files) {
            for (let file of files) {
                if (!selectedFiles.find(f => f.name === file.name && f.size === file.size)) {
                    selectedFiles.push(file);
                }
            }
            updateFileList();
        }
        
        // 更新文件列表显示
        function updateFileList() {
            const fileList = document.getElementById('fileList');
            const uploadBtn = document.getElementById('uploadBtn');
            
            if (selectedFiles.length === 0) {
                fileList.innerHTML = '';
                uploadBtn.disabled = true;
                return;
            }
            
            uploadBtn.disabled = false;
            fileList.innerHTML = selectedFiles.map((file, index) => `
                <div class="file-item">
                    <span class="file-name">📄 ${file.name}</span>
                    <span class="file-size">${formatSize(file.size)}</span>
                    <button class="remove-btn" onclick="removeFile(${index})">×</button>
                </div>
            `).join('');
        }
        
        // 移除文件
        function removeFile(index) {
            selectedFiles.splice(index, 1);
            updateFileList();
        }
        
        // 格式化文件大小
        function formatSize(bytes) {
            if (bytes < 1024) return bytes + ' B';
            if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
            if (bytes < 1024 * 1024 * 1024) return (bytes / 1024 / 1024).toFixed(1) + ' MB';
            return (bytes / 1024 / 1024 / 1024).toFixed(2) + ' GB';
        }
        
        // 开始上传
        async function startUpload() {
            if (selectedFiles.length === 0) return;
            
            const formData = new FormData();
            for (let file of selectedFiles) {
                formData.append('files', file);
            }
            formData.append('password', document.getElementById('password').value);
            formData.append('splitSize', document.getElementById('splitSize').value);
            formData.append('suffix', document.getElementById('suffix').value);
            formData.append('remoteDir', document.getElementById('remoteDir').value);
            formData.append('compress', document.getElementById('compress').checked);
            
            // 显示进度区域
            document.getElementById('progressSection').classList.add('active');
            document.getElementById('uploadBtn').disabled = true;
            document.getElementById('uploadBtn').textContent = '上传中...';
            clearLog();
            addLog('开始上传任务...', 'info');
            
            try {
                // 发送上传请求
                const response = await fetch('/upload', {
                    method: 'POST',
                    body: formData
                });
                
                const result = await response.json();
                
                if (result.success) {
                    uploadTaskId = result.task_id;
                    addLog(`任务ID: ${uploadTaskId}`, 'info');
                    // 开始轮询进度
                    pollProgress();
                } else {
                    addLog(`错误: ${result.error}`, 'error');
                    resetUploadButton();
                }
            } catch (error) {
                addLog(`网络错误: ${error.message}`, 'error');
                resetUploadButton();
            }
        }
        
        // 轮询上传进度
        async function pollProgress() {
            if (!uploadTaskId) return;
            
            try {
                const response = await fetch(`/progress/${uploadTaskId}`);
                const result = await response.json();
                
                updateProgress(result.progress, result.status);
                
                // 添加新日志
                if (result.logs && result.logs.length > 0) {
                    for (let log of result.logs) {
                        addLog(log.message, log.type);
                    }
                }
                
                if (result.status === 'completed') {
                    addLog('✓ 上传完成！', 'success');
                    resetUploadButton();
                } else if (result.status === 'error') {
                    addLog(`✗ 上传失败: ${result.error}`, 'error');
                    resetUploadButton();
                } else {
                    // 继续轮询
                    setTimeout(pollProgress, 1000);
                }
            } catch (error) {
                addLog(`获取进度失败: ${error.message}`, 'error');
                setTimeout(pollProgress, 2000);
            }
        }
        
        // 更新进度条
        function updateProgress(progress, status) {
            document.getElementById('progressFill').style.width = progress + '%';
            document.getElementById('progressPercent').textContent = progress + '%';
            document.getElementById('progressText').textContent = status;
        }
        
        // 添加日志
        function addLog(message, type = 'info') {
            const logContainer = document.getElementById('statusLog');
            const time = new Date().toLocaleTimeString();
            const logItem = document.createElement('div');
            logItem.className = 'log-item';
            logItem.innerHTML = `<span class="log-time">[${time}]</span><span class="log-${type}">${message}</span>`;
            logContainer.appendChild(logItem);
            logContainer.scrollTop = logContainer.scrollHeight;
        }
        
        // 清空日志
        function clearLog() {
            document.getElementById('statusLog').innerHTML = '';
        }
        
        // 重置上传按钮
        function resetUploadButton() {
            document.getElementById('uploadBtn').disabled = false;
            document.getElementById('uploadBtn').textContent = '开始上传';
            uploadTaskId = null;
        }
        
        // 检查授权状态
        async function checkAuth() {
            try {
                const response = await fetch('/check_auth');
                const result = await response.json();
                if (!result.authorized) {
                    document.getElementById('authSection').style.display = 'block';
                }
            } catch (error) {
                console.error('检查授权状态失败');
            }
        }
        
        // 页面加载时检查授权
        window.onload = checkAuth;
    </script>
</body>
</html>
'''


class UploadTask:
    """上传任务类"""
    
    def __init__(self, task_id, files, config):
        self.task_id = task_id
        self.files = files
        self.config = config
        self.progress = 0
        self.status = "初始化"
        self.logs = []
        self.error = None
        self.completed = False
        self.last_log_index = 0
    
    def add_log(self, message, log_type='info'):
        self.logs.append({
            'message': message,
            'type': log_type,
            'time': datetime.now().isoformat()
        })
    
    def get_new_logs(self):
        new_logs = self.logs[self.last_log_index:]
        self.last_log_index = len(self.logs)
        return new_logs


def generate_task_id():
    """生成任务ID"""
    return hashlib.md5(str(time.time()).encode()).hexdigest()[:12]


def compress_and_split(task, source_path, output_name, temp_dir):
    """压缩并分包文件"""
    if py7zr is None:
        raise RuntimeError("py7zr 未安装")
    
    temp_dir = Path(temp_dir)
    temp_dir.mkdir(parents=True, exist_ok=True)
    source_path = Path(source_path)
    
    archive_path = temp_dir / f"{output_name}.7z"
    
    task.add_log(f"正在压缩: {source_path.name}", 'info')
    task.status = "压缩中"
    
    filters = [{"id": py7zr.FILTER_LZMA2, "preset": 5}]
    
    password = task.config.get('password') or None
    
    with py7zr.SevenZipFile(
        archive_path,
        'w',
        password=password,
        filters=filters
    ) as archive:
        if source_path.is_file():
            archive.write(source_path, source_path.name)
        else:
            for file_path in source_path.rglob("*"):
                if file_path.is_file():
                    arcname = file_path.relative_to(source_path.parent)
                    archive.write(file_path, str(arcname))
    
    task.add_log("压缩完成", 'success')
    
    # 检查是否需要分包
    split_size = int(task.config.get('splitSize', 100)) * 1024 * 1024
    archive_size = archive_path.stat().st_size
    
    if archive_size > split_size:
        task.add_log(f"文件较大 ({archive_size/1024/1024:.1f}MB)，开始分包...", 'info')
        task.status = "分包中"
        
        split_files = []
        part_num = 1
        
        with open(archive_path, 'rb') as f:
            while True:
                chunk = f.read(split_size)
                if not chunk:
                    break
                
                part_name = f"{output_name}.7z.{part_num:03d}"
                part_path = temp_dir / part_name
                
                with open(part_path, 'wb') as part_file:
                    part_file.write(chunk)
                
                split_files.append(part_path)
                task.add_log(f"分卷 {part_num}: {len(chunk)/1024/1024:.1f}MB", 'info')
                part_num += 1
        
        archive_path.unlink()
        archive_files = split_files
    else:
        archive_files = [archive_path]
    
    # 改后缀
    suffix = task.config.get('suffix', '.dat')
    if suffix:
        renamed_files = []
        for f in archive_files:
            new_name = f.parent / (f.name + suffix)
            f.rename(new_name)
            renamed_files.append(new_name)
        archive_files = renamed_files
        task.add_log(f"后缀已修改为: {suffix}", 'info')
    
    task.add_log(f"共生成 {len(archive_files)} 个文件", 'success')
    return archive_files


def upload_to_baidu(task, files, remote_dir):
    """上传文件到百度网盘"""
    if ByPy is None:
        raise RuntimeError("bypy 未安装")
    
    task.status = "上传中"
    bp = ByPy()
    
    total = len(files)
    for i, local_file in enumerate(files, 1):
        file_name = Path(local_file).name
        remote_path = f"{remote_dir}/{file_name}"
        
        task.add_log(f"[{i}/{total}] 上传: {file_name}", 'info')
        task.progress = int((i - 1) / total * 100)
        
        result = bp.upload(str(local_file), remote_path)
        
        if result == 0:
            task.add_log(f"  ✓ {file_name} 上传成功", 'success')
        else:
            task.add_log(f"  ✗ {file_name} 上传失败 (错误码: {result})", 'error')
        
        task.progress = int(i / total * 100)


def process_upload(task):
    """处理上传任务"""
    temp_dir = Path(f"/tmp/upload_{task.task_id}")
    
    try:
        temp_dir.mkdir(parents=True, exist_ok=True)
        
        compress = task.config.get('compress', True)
        remote_dir = task.config.get('remoteDir', '/backup')
        
        all_upload_files = []
        
        for file_info in task.files:
            source_path = file_info['path']
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_name = f"{Path(source_path).stem}_{timestamp}"
            
            if compress:
                archive_files = compress_and_split(task, source_path, base_name, temp_dir)
                all_upload_files.extend(archive_files)
            else:
                all_upload_files.append(Path(source_path))
        
        # 上传所有文件
        upload_to_baidu(task, all_upload_files, remote_dir)
        
        task.status = "completed"
        task.progress = 100
        task.completed = True
        
    except Exception as e:
        task.status = "error"
        task.error = str(e)
        task.add_log(f"错误: {str(e)}", 'error')
    finally:
        # 清理临时文件
        if temp_dir.exists():
            shutil.rmtree(temp_dir)


@app.route('/')
def index():
    """主页"""
    return render_template_string(HTML_TEMPLATE)


@app.route('/upload', methods=['POST'])
def upload():
    """处理上传请求"""
    try:
        files = request.files.getlist('files')
        if not files:
            return jsonify({'success': False, 'error': '未选择文件'})
        
        # 保存上传的文件
        upload_dir = Path(app.config['UPLOAD_FOLDER'])
        upload_dir.mkdir(parents=True, exist_ok=True)
        
        saved_files = []
        for file in files:
            if file.filename:
                filename = secure_filename(file.filename)
                # 保留原始文件名（中文支持）
                if not filename or filename == '':
                    filename = file.filename
                filepath = upload_dir / filename
                file.save(str(filepath))
                saved_files.append({
                    'name': filename,
                    'path': str(filepath)
                })
        
        # 创建上传任务
        task_id = generate_task_id()
        config = {
            'password': request.form.get('password', ''),
            'splitSize': request.form.get('splitSize', '100'),
            'suffix': request.form.get('suffix', '.dat'),
            'remoteDir': request.form.get('remoteDir', '/backup'),
            'compress': request.form.get('compress', 'true').lower() == 'true'
        }
        
        task = UploadTask(task_id, saved_files, config)
        upload_tasks[task_id] = task
        
        # 启动后台处理线程
        thread = threading.Thread(target=process_upload, args=(task,))
        thread.daemon = True
        thread.start()
        
        return jsonify({
            'success': True,
            'task_id': task_id
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/progress/<task_id>')
def get_progress(task_id):
    """获取上传进度"""
    task = upload_tasks.get(task_id)
    if not task:
        return jsonify({
            'status': 'error',
            'error': '任务不存在',
            'progress': 0,
            'logs': []
        })
    
    return jsonify({
        'status': task.status,
        'progress': task.progress,
        'error': task.error,
        'logs': task.get_new_logs()
    })


@app.route('/check_auth')
def check_auth():
    """检查百度网盘授权状态"""
    try:
        if ByPy is None:
            return jsonify({'authorized': False, 'error': 'bypy 未安装'})
        
        # 检查配置文件是否存在
        config_dir = os.environ.get('BYPY_CONFIG_DIR', os.path.expanduser('~/.bypy'))
        token_file = Path(config_dir) / '.bypy.json'
        
        if token_file.exists():
            return jsonify({'authorized': True})
        else:
            return jsonify({'authorized': False})
    except Exception as e:
        return jsonify({'authorized': False, 'error': str(e)})


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='百度网盘上传工具 Web 界面')
    parser.add_argument('--host', default='0.0.0.0', help='监听地址')
    parser.add_argument('--port', type=int, default=5000, help='监听端口')
    parser.add_argument('--debug', action='store_true', help='调试模式')
    
    args = parser.parse_args()
    
    print(f"启动 Web 服务: http://{args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=args.debug)
