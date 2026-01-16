"""允许通过 python -m src 运行CLI"""

from src.cli import main
import sys

if __name__ == '__main__':
    sys.exit(main())
