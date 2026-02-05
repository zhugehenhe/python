"""
百度网盘自动上传工具（Docker 版）
功能：
1. 使用 bypy 库上传文件到百度网盘
2. 支持分包压缩（大文件分割）
3. 支持加密压缩（使用 py7zr 纯 Python 实现）
4. 支持修改后缀名（绕过文件类型限制）

依赖：
pip install bypy py7zr

首次使用需要授权：
运行 python baidu_uploader.py --auth
"""

import os
import sys
import shutil
import hashlib
import argparse
from pathlib import Path
from datetime import datetime

try:
    import py7zr
except ImportError:
    py7zr = None


class BaiduUploader:
    """百度网盘上传器"""
    
    def __init__(self, 
                 split_size_mb=100,      # 分包大小（MB）
                 password=None,           # 压缩密码
                 new_suffix=".dat",       # 新后缀名
                 remote_dir="/backup"):   # 百度网盘目标目录
        """
        初始化上传器
        
        Args:
            split_size_mb: 分包大小（MB），超过此大小会分包
            password: 压缩包密码，None 表示不加密
            new_suffix: 改后缀名，设为 None 保持原后缀
            remote_dir: 百度网盘上的目标目录
        """
        self.split_size_mb = split_size_mb
        self.split_size_bytes = split_size_mb * 1024 * 1024
        self.password = password
        self.new_suffix = new_suffix
        self.remote_dir = remote_dir
        self.temp_dir = Path("./temp_upload")
    
    def _ensure_temp_dir(self):
        """确保临时目录存在"""
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
    def _cleanup_temp_dir(self):
        """清理临时目录"""
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
            
    def _get_file_hash(self, file_path):
        """计算文件 MD5 哈希（用于生成唯一文件名）"""
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()[:8]
    
    def _compress_and_split(self, source_path, output_name):
        """
        使用 py7zr 压缩文件/文件夹，支持分包和加密
        
        Args:
            source_path: 源文件或文件夹路径
            output_name: 输出文件基础名（不含扩展名）
            
        Returns:
            list: 生成的压缩包文件路径列表
        """
        if py7zr is None:
            raise RuntimeError("请先安装 py7zr: pip install py7zr")
        
        self._ensure_temp_dir()
        source_path = Path(source_path)
        
        # 构建输出路径
        archive_path = self.temp_dir / f"{output_name}.7z"
        
        print(f"正在压缩: {source_path}")
        
        # 创建压缩包
        filters = [{"id": py7zr.FILTER_LZMA2, "preset": 5}]
        
        with py7zr.SevenZipFile(
            archive_path, 
            'w',
            password=self.password,
            filters=filters
        ) as archive:
            if source_path.is_file():
                archive.write(source_path, source_path.name)
            else:
                # 压缩文件夹
                for file_path in source_path.rglob("*"):
                    if file_path.is_file():
                        arcname = file_path.relative_to(source_path.parent)
                        archive.write(file_path, str(arcname))
        
        # 检查是否需要分包
        archive_size = archive_path.stat().st_size
        
        if archive_size > self.split_size_bytes:
            # 执行分包
            split_files = self._split_file(archive_path, output_name)
            archive_path.unlink()  # 删除原始大文件
            archive_files = split_files
        else:
            archive_files = [archive_path]
        
        # 改后缀
        if self.new_suffix:
            renamed_files = []
            for f in archive_files:
                new_name = f.parent / (f.name + self.new_suffix)
                f.rename(new_name)
                renamed_files.append(new_name)
            archive_files = renamed_files
            
        print(f"压缩完成，生成 {len(archive_files)} 个文件")
        return sorted(archive_files)
    
    def _split_file(self, file_path, base_name):
        """
        将大文件分割成多个小文件
        
        Args:
            file_path: 要分割的文件
            base_name: 基础文件名
            
        Returns:
            list: 分割后的文件路径列表
        """
        split_files = []
        part_num = 1
        
        with open(file_path, 'rb') as f:
            while True:
                chunk = f.read(self.split_size_bytes)
                if not chunk:
                    break
                    
                # 生成分卷文件名: xxx.7z.001, xxx.7z.002, ...
                part_name = f"{base_name}.7z.{part_num:03d}"
                part_path = self.temp_dir / part_name
                
                with open(part_path, 'wb') as part_file:
                    part_file.write(chunk)
                
                split_files.append(part_path)
                part_num += 1
                print(f"  分卷 {part_num - 1}: {len(chunk) / 1024 / 1024:.1f} MB")
        
        return split_files
    
    def _upload_with_bypy(self, local_files, remote_subdir=""):
        """
        使用 bypy 上传文件
        
        Args:
            local_files: 本地文件路径列表
            remote_subdir: 远程子目录名
        """
        try:
            from bypy import ByPy
        except ImportError:
            raise RuntimeError("请先安装 bypy: pip install bypy")
        
        bp = ByPy()
        
        # 构建远程目录
        full_remote_dir = f"{self.remote_dir}/{remote_subdir}".rstrip("/")
        
        print(f"上传目标: 百度网盘{full_remote_dir}")
        
        for i, local_file in enumerate(local_files, 1):
            file_name = Path(local_file).name
            remote_path = f"{full_remote_dir}/{file_name}"
            
            print(f"[{i}/{len(local_files)}] 上传: {file_name}")
            
            # 上传文件
            result = bp.upload(str(local_file), remote_path)
            
            if result == 0:
                print(f"  ✓ 上传成功")
            else:
                print(f"  ✗ 上传失败 (错误码: {result})")
                
    def upload_file(self, file_path, compress=True):
        """
        上传单个文件
        
        Args:
            file_path: 文件路径
            compress: 是否压缩
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = f"{file_path.stem}_{timestamp}"
        
        try:
            if compress:
                # 压缩并分包
                archive_files = self._compress_and_split(file_path, base_name)
                self._upload_with_bypy(archive_files, base_name)
            else:
                # 直接上传
                self._upload_with_bypy([file_path], base_name)
        finally:
            self._cleanup_temp_dir()
            
    def upload_folder(self, folder_path, compress=True):
        """
        上传文件夹
        
        Args:
            folder_path: 文件夹路径
            compress: 是否压缩
        """
        folder_path = Path(folder_path)
        if not folder_path.exists():
            raise FileNotFoundError(f"文件夹不存在: {folder_path}")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = f"{folder_path.name}_{timestamp}"
        
        try:
            if compress:
                # 压缩并分包
                archive_files = self._compress_and_split(folder_path, base_name)
                self._upload_with_bypy(archive_files, base_name)
            else:
                # 遍历上传文件夹中的文件
                all_files = list(folder_path.rglob("*"))
                files_only = [f for f in all_files if f.is_file()]
                self._upload_with_bypy(files_only, base_name)
        finally:
            self._cleanup_temp_dir()


def create_info_file():
    """创建恢复信息文件"""
    info = """
=====================================
百度网盘备份恢复说明
=====================================

1. 下载所有分卷文件（.7z.001.dat, .7z.002.dat 等）

2. 去掉 .dat 后缀：
   - Windows: 批量重命名去掉 .dat
   - 或使用命令: ren *.dat *.

3. 使用 7-Zip 解压第一个分卷：
   - 右键 .7z.001 文件 -> 7-Zip -> 解压
   - 如有密码，输入设置的密码

4. 完成恢复！
=====================================
"""
    return info


def main():
    parser = argparse.ArgumentParser(
        description="百度网盘自动上传工具（支持分包、加密、改后缀）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 上传单个文件，使用密码 123456，分包 100MB
  python baidu_uploader.py -f myfile.zip -p 123456 -s 100
  
  # 上传文件夹，使用默认设置
  python baidu_uploader.py -d ./my_folder
  
  # 不压缩直接上传
  python baidu_uploader.py -f myfile.txt --no-compress
  
  # 首次使用前，请先运行授权
  python baidu_uploader.py --auth
        """
    )
    
    parser.add_argument("-f", "--file", help="要上传的文件路径")
    parser.add_argument("-d", "--dir", help="要上传的文件夹路径")
    parser.add_argument("-p", "--password", default=None, help="压缩包密码（可选）")
    parser.add_argument("-s", "--split-size", type=int, default=100, 
                        help="分包大小（MB），默认 100MB")
    parser.add_argument("--suffix", default=".dat", 
                        help="新后缀名，默认 .dat，设为 none 不改后缀")
    parser.add_argument("--remote", default="/backup", 
                        help="百度网盘目标目录，默认 /backup")
    parser.add_argument("--no-compress", action="store_true", 
                        help="不压缩直接上传")
    parser.add_argument("--auth", action="store_true", 
                        help="进行百度网盘授权")
    
    args = parser.parse_args()
    
    # 授权模式
    if args.auth:
        print("正在进行百度网盘授权...")
        print("请按照提示完成授权操作")
        try:
            from bypy import ByPy
            bp = ByPy()
            bp.info()
            print("\n授权成功！")
        except Exception as e:
            print(f"授权失败: {e}")
        return
    
    # 检查参数
    if not args.file and not args.dir:
        parser.print_help()
        print("\n错误: 请指定要上传的文件 (-f) 或文件夹 (-d)")
        return
    
    # 处理后缀参数
    new_suffix = None if args.suffix.lower() == "none" else args.suffix
    
    # 创建上传器
    uploader = BaiduUploader(
        split_size_mb=args.split_size,
        password=args.password,
        new_suffix=new_suffix,
        remote_dir=args.remote
    )
    
    compress = not args.no_compress
    
    try:
        if args.file:
            uploader.upload_file(args.file, compress=compress)
        else:
            uploader.upload_folder(args.dir, compress=compress)
            
        print("\n" + "="*50)
        print("上传完成！")
        if compress and args.password:
            print(f"压缩密码: {args.password}")
        if new_suffix:
            print(f"文件后缀已改为: {new_suffix}")
            print("恢复时请先去掉该后缀")
        print("="*50)
        
    except Exception as e:
        print(f"\n上传失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
