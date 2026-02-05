"""
百度网盘上传工具 - 统一入口
支持命令行模式和 Web 界面模式
"""
import sys
import argparse
import webbrowser
import threading
import time


def main():
    parser = argparse.ArgumentParser(
        description="百度网盘上传工具（支持分包、加密、改后缀）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
运行模式:
  --web            启动可视化 Web 界面（默认）
  --cli            使用命令行模式

Web 模式示例:
  baidu_upload.exe --web
  baidu_upload.exe --web --port 8080

命令行模式示例:
  baidu_upload.exe --cli -f myfile.zip -p 123456 -s 100
  baidu_upload.exe --cli -d ./my_folder -p password
  baidu_upload.exe --cli --auth
        """
    )
    
    # 模式选择
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--web", action="store_true", default=True,
                           help="启动 Web 界面模式（默认）")
    mode_group.add_argument("--cli", action="store_true",
                           help="使用命令行模式")
    
    # Web 模式参数
    parser.add_argument("--host", default="127.0.0.1",
                       help="Web 服务监听地址（默认 127.0.0.1）")
    parser.add_argument("--port", type=int, default=5000,
                       help="Web 服务端口（默认 5000）")
    parser.add_argument("--no-browser", action="store_true",
                       help="不自动打开浏览器")
    
    # 命令行模式参数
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
    
    # 如果指定了 --cli 或者有文件/文件夹/auth 参数，使用命令行模式
    if args.cli or args.file or args.dir or args.auth:
        run_cli_mode(args)
    else:
        run_web_mode(args)


def run_web_mode(args):
    """运行 Web 界面模式"""
    print("=" * 50)
    print("百度网盘上传工具 - Web 界面模式")
    print("=" * 50)
    
    # 延迟导入，避免 CLI 模式时加载 Flask
    from web_app import app
    
    url = f"http://{args.host}:{args.port}"
    print(f"\n启动 Web 服务: {url}")
    print("按 Ctrl+C 停止服务\n")
    
    # 自动打开浏览器
    if not args.no_browser:
        def open_browser():
            time.sleep(1.5)  # 等待服务启动
            webbrowser.open(url)
        
        browser_thread = threading.Thread(target=open_browser)
        browser_thread.daemon = True
        browser_thread.start()
    
    # 启动 Flask 服务
    try:
        app.run(host=args.host, port=args.port, debug=False, use_reloader=False)
    except KeyboardInterrupt:
        print("\n服务已停止")


def run_cli_mode(args):
    """运行命令行模式"""
    # 延迟导入
    from baidu_uploader import BaiduUploader
    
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
        print("错误: 请指定要上传的文件 (-f) 或文件夹 (-d)")
        print("使用 --help 查看帮助")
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
        
        print("\n" + "=" * 50)
        print("上传完成！")
        if compress and args.password:
            print(f"压缩密码: {args.password}")
        if new_suffix:
            print(f"文件后缀已改为: {new_suffix}")
            print("恢复时请先去掉该后缀")
        print("=" * 50)
        
    except Exception as e:
        print(f"\n上传失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
