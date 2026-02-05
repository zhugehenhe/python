# -*- coding: utf-8 -*-
"""
百度网盘文件自动上传脚本
支持单文件上传、批量上传、文件夹上传
"""

import os
import sys
import hashlib
import json
import requests
from pathlib import Path
from typing import Optional, List
import time
import logging

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ================= 配置区域 =================
# 请在 config.json 中配置以下参数，或直接在这里修改

# 百度网盘API配置
# 获取方式：https://pan.baidu.com/union/doc/
APP_KEY = ""  # 应用的API Key
SECRET_KEY = ""  # 应用的Secret Key
ACCESS_TOKEN = ""  # 授权后获取的Access Token

# 上传配置
DEFAULT_REMOTE_PATH = "/我的资源/上传文件"  # 默认上传到网盘的路径
CHUNK_SIZE = 4 * 1024 * 1024  # 分片大小，4MB（百度网盘要求）

# ================= API地址 =================
BAIDU_OAUTH_URL = "https://openapi.baidu.com/oauth/2.0"
BAIDU_PCS_URL = "https://pan.baidu.com/rest/2.0/xpan"
BAIDU_UPLOAD_URL = "https://d.pcs.baidu.com/rest/2.0/pcs"


class BaiduNetdiskUploader:
    """百度网盘上传器"""
    
    def __init__(self, app_key: str = None, secret_key: str = None, access_token: str = None):
        """
        初始化上传器
        
        Args:
            app_key: 应用API Key
            secret_key: 应用Secret Key  
            access_token: 授权Access Token
        """
        self.app_key = app_key or APP_KEY
        self.secret_key = secret_key or SECRET_KEY
        self.access_token = access_token or ACCESS_TOKEN
        
        # 尝试从配置文件加载
        self._load_config()
        
        if not self.access_token:
            logger.warning("未配置Access Token，请先进行授权")
    
    def _load_config(self):
        """从配置文件加载配置"""
        config_path = Path(__file__).parent / "config.json"
        if config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.app_key = config.get('app_key') or self.app_key
                    self.secret_key = config.get('secret_key') or self.secret_key
                    self.access_token = config.get('access_token') or self.access_token
                    logger.info("已从config.json加载配置")
            except Exception as e:
                logger.error(f"加载配置文件失败: {e}")
    
    def _save_config(self):
        """保存配置到文件"""
        config_path = Path(__file__).parent / "config.json"
        config = {
            'app_key': self.app_key,
            'secret_key': self.secret_key,
            'access_token': self.access_token
        }
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        logger.info("配置已保存到config.json")
    
    def get_auth_url(self) -> str:
        """
        获取授权URL，用户需要访问此URL进行授权
        
        Returns:
            授权URL
        """
        if not self.app_key:
            raise ValueError("请先配置APP_KEY")
        
        auth_url = (
            f"{BAIDU_OAUTH_URL}/authorize?"
            f"response_type=code&"
            f"client_id={self.app_key}&"
            f"redirect_uri=oob&"
            f"scope=basic,netdisk"
        )
        return auth_url
    
    def get_access_token(self, auth_code: str) -> str:
        """
        通过授权码获取Access Token
        
        Args:
            auth_code: 用户授权后获得的授权码
            
        Returns:
            Access Token
        """
        if not self.app_key or not self.secret_key:
            raise ValueError("请先配置APP_KEY和SECRET_KEY")
        
        url = f"{BAIDU_OAUTH_URL}/token"
        params = {
            'grant_type': 'authorization_code',
            'code': auth_code,
            'client_id': self.app_key,
            'client_secret': self.secret_key,
            'redirect_uri': 'oob'
        }
        
        response = requests.get(url, params=params)
        result = response.json()
        
        if 'access_token' in result:
            self.access_token = result['access_token']
            self._save_config()
            logger.info("Access Token获取成功并已保存")
            return self.access_token
        else:
            raise Exception(f"获取Access Token失败: {result}")
    
    def refresh_token(self, refresh_token: str) -> str:
        """
        刷新Access Token
        
        Args:
            refresh_token: 刷新令牌
            
        Returns:
            新的Access Token
        """
        url = f"{BAIDU_OAUTH_URL}/token"
        params = {
            'grant_type': 'refresh_token',
            'refresh_token': refresh_token,
            'client_id': self.app_key,
            'client_secret': self.secret_key
        }
        
        response = requests.get(url, params=params)
        result = response.json()
        
        if 'access_token' in result:
            self.access_token = result['access_token']
            self._save_config()
            return self.access_token
        else:
            raise Exception(f"刷新Token失败: {result}")
    
    def _calculate_md5(self, file_path: str) -> str:
        """计算文件MD5"""
        md5_hash = hashlib.md5()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(CHUNK_SIZE), b''):
                md5_hash.update(chunk)
        return md5_hash.hexdigest()
    
    def _calculate_slice_md5(self, file_path: str) -> List[str]:
        """计算文件分片MD5列表"""
        slice_md5_list = []
        with open(file_path, 'rb') as f:
            while True:
                chunk = f.read(CHUNK_SIZE)
                if not chunk:
                    break
                slice_md5_list.append(hashlib.md5(chunk).hexdigest())
        return slice_md5_list
    
    def precreate(self, remote_path: str, file_size: int, block_list: List[str], 
                  is_dir: int = 0, rtype: int = 3) -> dict:
        """
        预上传（创建上传任务）
        
        Args:
            remote_path: 网盘中的目标路径
            file_size: 文件大小
            block_list: 分片MD5列表
            is_dir: 是否目录，0=文件，1=目录
            rtype: 文件命名策略，0=不重命名冲突，1=重命名冲突文件，3=覆盖冲突文件
            
        Returns:
            预上传响应
        """
        url = f"{BAIDU_PCS_URL}/file"
        params = {
            'method': 'precreate',
            'access_token': self.access_token
        }
        data = {
            'path': remote_path,
            'size': file_size,
            'isdir': is_dir,
            'block_list': json.dumps(block_list),
            'autoinit': 1,
            'rtype': rtype
        }
        
        response = requests.post(url, params=params, data=data)
        return response.json()
    
    def upload_slice(self, upload_id: str, remote_path: str, file_path: str, 
                     part_seq: int, start_pos: int) -> dict:
        """
        上传分片
        
        Args:
            upload_id: 上传ID（从precreate获取）
            remote_path: 网盘目标路径
            file_path: 本地文件路径
            part_seq: 分片序号（从0开始）
            start_pos: 分片在文件中的起始位置
            
        Returns:
            上传响应
        """
        url = f"https://d.pcs.baidu.com/rest/2.0/pcs/superfile2"
        params = {
            'method': 'upload',
            'access_token': self.access_token,
            'type': 'tmpfile',
            'path': remote_path,
            'uploadid': upload_id,
            'partseq': part_seq
        }
        
        with open(file_path, 'rb') as f:
            f.seek(start_pos)
            chunk = f.read(CHUNK_SIZE)
        
        files = {'file': ('blob', chunk, 'application/octet-stream')}
        response = requests.post(url, params=params, files=files)
        return response.json()
    
    def create_file(self, remote_path: str, file_size: int, upload_id: str,
                    block_list: List[str], rtype: int = 3) -> dict:
        """
        合并文件（完成上传）
        
        Args:
            remote_path: 网盘目标路径
            file_size: 文件大小
            upload_id: 上传ID
            block_list: 分片MD5列表
            rtype: 文件命名策略
            
        Returns:
            创建文件响应
        """
        url = f"{BAIDU_PCS_URL}/file"
        params = {
            'method': 'create',
            'access_token': self.access_token
        }
        data = {
            'path': remote_path,
            'size': file_size,
            'isdir': 0,
            'uploadid': upload_id,
            'block_list': json.dumps(block_list),
            'rtype': rtype
        }
        
        response = requests.post(url, params=params, data=data)
        return response.json()
    
    def upload_file(self, local_path: str, remote_path: str = None, 
                    callback=None) -> dict:
        """
        上传单个文件（完整流程）
        
        Args:
            local_path: 本地文件路径
            remote_path: 网盘目标路径，默认使用配置的默认路径
            callback: 进度回调函数，参数为(已上传大小, 总大小, 百分比)
            
        Returns:
            上传结果
        """
        if not self.access_token:
            raise ValueError("请先配置Access Token或完成授权")
        
        local_path = Path(local_path)
        if not local_path.exists():
            raise FileNotFoundError(f"文件不存在: {local_path}")
        
        file_name = local_path.name
        file_size = local_path.stat().st_size
        
        # 构建远程路径
        if remote_path is None:
            remote_path = f"{DEFAULT_REMOTE_PATH}/{file_name}"
        elif not remote_path.endswith(file_name):
            remote_path = f"{remote_path}/{file_name}"
        
        logger.info(f"开始上传: {local_path} -> {remote_path}")
        logger.info(f"文件大小: {file_size / 1024 / 1024:.2f} MB")
        
        # 计算分片MD5
        logger.info("计算文件MD5...")
        slice_md5_list = self._calculate_slice_md5(str(local_path))
        
        # 预上传
        logger.info("创建上传任务...")
        precreate_result = self.precreate(remote_path, file_size, slice_md5_list)
        
        if precreate_result.get('errno') != 0:
            raise Exception(f"预上传失败: {precreate_result}")
        
        upload_id = precreate_result.get('uploadid')
        block_list = precreate_result.get('block_list', [])
        
        # 如果block_list为空，说明秒传成功
        if not block_list:
            logger.info("秒传成功！")
            return self.create_file(remote_path, file_size, upload_id, slice_md5_list)
        
        # 上传分片
        uploaded_size = 0
        total_slices = len(block_list)
        
        for i, seq in enumerate(block_list):
            start_pos = seq * CHUNK_SIZE
            logger.info(f"上传分片 {i+1}/{total_slices}...")
            
            result = self.upload_slice(upload_id, remote_path, str(local_path), 
                                       seq, start_pos)
            
            if 'md5' not in result:
                raise Exception(f"分片上传失败: {result}")
            
            uploaded_size += min(CHUNK_SIZE, file_size - start_pos)
            progress = uploaded_size / file_size * 100
            
            if callback:
                callback(uploaded_size, file_size, progress)
            
            logger.info(f"进度: {progress:.1f}%")
        
        # 合并文件
        logger.info("合并文件...")
        create_result = self.create_file(remote_path, file_size, upload_id, slice_md5_list)
        
        if create_result.get('errno') == 0:
            logger.info(f"上传成功: {remote_path}")
        else:
            logger.error(f"上传失败: {create_result}")
        
        return create_result
    
    def upload_folder(self, local_folder: str, remote_folder: str = None,
                      recursive: bool = True) -> List[dict]:
        """
        上传整个文件夹
        
        Args:
            local_folder: 本地文件夹路径
            remote_folder: 网盘目标文件夹路径
            recursive: 是否递归上传子文件夹
            
        Returns:
            所有文件的上传结果列表
        """
        local_folder = Path(local_folder)
        if not local_folder.is_dir():
            raise NotADirectoryError(f"不是有效的文件夹: {local_folder}")
        
        if remote_folder is None:
            remote_folder = f"{DEFAULT_REMOTE_PATH}/{local_folder.name}"
        
        results = []
        pattern = '**/*' if recursive else '*'
        
        for file_path in local_folder.glob(pattern):
            if file_path.is_file():
                # 计算相对路径
                relative_path = file_path.relative_to(local_folder)
                remote_path = f"{remote_folder}/{relative_path}".replace('\\', '/')
                
                try:
                    result = self.upload_file(str(file_path), 
                                            str(Path(remote_path).parent))
                    results.append({
                        'local': str(file_path),
                        'remote': remote_path,
                        'result': result
                    })
                except Exception as e:
                    logger.error(f"上传失败 {file_path}: {e}")
                    results.append({
                        'local': str(file_path),
                        'remote': remote_path,
                        'error': str(e)
                    })
        
        return results
    
    def get_quota(self) -> dict:
        """获取网盘空间信息"""
        url = f"{BAIDU_PCS_URL}/nas"
        params = {
            'method': 'uinfo',
            'access_token': self.access_token
        }
        response = requests.get(url, params=params)
        return response.json()
    
    def list_files(self, remote_path: str = "/", start: int = 0, 
                   limit: int = 100) -> dict:
        """
        列出网盘中的文件
        
        Args:
            remote_path: 目录路径
            start: 起始位置
            limit: 返回数量
            
        Returns:
            文件列表
        """
        url = f"{BAIDU_PCS_URL}/file"
        params = {
            'method': 'list',
            'access_token': self.access_token,
            'dir': remote_path,
            'start': start,
            'limit': limit,
            'order': 'name'
        }
        response = requests.get(url, params=params)
        return response.json()


def interactive_auth(uploader: BaiduNetdiskUploader):
    """交互式授权流程"""
    print("\n" + "="*50)
    print("百度网盘授权流程")
    print("="*50)
    
    # 检查是否已有APP_KEY
    if not uploader.app_key:
        print("\n请先到百度网盘开放平台申请应用：")
        print("https://pan.baidu.com/union/doc/")
        print()
        uploader.app_key = input("请输入APP_KEY: ").strip()
        uploader.secret_key = input("请输入SECRET_KEY: ").strip()
    
    # 获取授权URL
    auth_url = uploader.get_auth_url()
    print(f"\n请访问以下链接进行授权：")
    print(auth_url)
    print("\n授权后会显示一个授权码，请复制")
    
    auth_code = input("请输入授权码: ").strip()
    
    # 获取Access Token
    try:
        token = uploader.get_access_token(auth_code)
        print(f"\n授权成功！Access Token已保存到config.json")
        return True
    except Exception as e:
        print(f"\n授权失败: {e}")
        return False


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='百度网盘文件上传工具')
    parser.add_argument('action', nargs='?', default='help',
                        choices=['upload', 'auth', 'quota', 'list', 'help'],
                        help='执行的操作')
    parser.add_argument('-f', '--file', help='要上传的文件或文件夹路径')
    parser.add_argument('-r', '--remote', help='网盘目标路径',
                        default=DEFAULT_REMOTE_PATH)
    parser.add_argument('-d', '--dir', help='列出指定目录的文件', default='/')
    
    args = parser.parse_args()
    
    uploader = BaiduNetdiskUploader()
    
    if args.action == 'auth':
        # 授权流程
        interactive_auth(uploader)
    
    elif args.action == 'upload':
        # 上传文件
        if not args.file:
            print("请使用 -f 参数指定要上传的文件或文件夹")
            return
        
        path = Path(args.file)
        if path.is_file():
            result = uploader.upload_file(str(path), args.remote)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif path.is_dir():
            results = uploader.upload_folder(str(path), args.remote)
            for r in results:
                status = "成功" if 'result' in r else "失败"
                print(f"{status}: {r['local']} -> {r['remote']}")
        else:
            print(f"路径不存在: {args.file}")
    
    elif args.action == 'quota':
        # 查看空间
        result = uploader.get_quota()
        if result.get('errno') == 0:
            total = result.get('total', 0) / 1024 / 1024 / 1024
            used = result.get('used', 0) / 1024 / 1024 / 1024
            print(f"总空间: {total:.2f} GB")
            print(f"已使用: {used:.2f} GB")
            print(f"剩余: {total - used:.2f} GB")
        else:
            print(f"获取失败: {result}")
    
    elif args.action == 'list':
        # 列出文件
        result = uploader.list_files(args.dir)
        if result.get('errno') == 0:
            files = result.get('list', [])
            for f in files:
                type_str = "[目录]" if f.get('isdir') == 1 else "[文件]"
                size = f.get('size', 0) / 1024 / 1024
                print(f"{type_str} {f.get('server_filename')} ({size:.2f} MB)")
        else:
            print(f"获取失败: {result}")
    
    else:
        # 帮助信息
        print("""
百度网盘文件上传工具
====================

使用方法:
  python baidu_netdisk_uploader.py [命令] [选项]

命令:
  auth      - 进行授权（首次使用需要执行）
  upload    - 上传文件或文件夹
  quota     - 查看网盘空间
  list      - 列出网盘文件
  help      - 显示帮助信息

选项:
  -f, --file    要上传的文件或文件夹路径
  -r, --remote  网盘目标路径（默认: /我的资源/上传文件）
  -d, --dir     列出指定目录（默认: /）

示例:
  # 首次授权
  python baidu_netdisk_uploader.py auth

  # 上传单个文件
  python baidu_netdisk_uploader.py upload -f "C:\\Documents\\test.txt"

  # 上传文件夹
  python baidu_netdisk_uploader.py upload -f "C:\\Documents\\MyFolder" -r "/备份"

  # 查看空间
  python baidu_netdisk_uploader.py quota

  # 列出文件
  python baidu_netdisk_uploader.py list -d "/我的资源"
        """)


if __name__ == '__main__':
    main()
