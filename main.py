"""
应用入口文件

负责启动便签应用，处理命令行参数
"""
import argparse
import logging
import sys
import os

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.xmbqtime import StickyNotesApp


def main():
    """主入口函数"""
    # 解析命令行参数
    parser = argparse.ArgumentParser(description='灵猫便签 - 一款实用的桌面便签应用')
    parser.add_argument('--debug', action='store_true', help='启用调试日志')
    args = parser.parse_args()
    
    # 配置日志
    if args.debug:
        logging.basicConfig(
            level=logging.DEBUG,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    else:
        # 生产环境禁用日志
        logging.disable(logging.CRITICAL)
        logging.basicConfig(level=logging.CRITICAL)
        logger = logging.getLogger()
        logger.disabled = True
    
    # 创建并运行应用
    try:
        app = StickyNotesApp()
        app.run()
    except Exception as e:
        if args.debug:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()