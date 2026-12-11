"""测试环境：强制种子数据模式 + 临时缓存库，绝不依赖真实网络。"""
import os
import tempfile

os.environ.setdefault("DATA_MODE", "seed")
os.environ.setdefault(
    "DATA_CACHE_PATH",
    os.path.join(tempfile.mkdtemp(prefix="gba-test-cache-"), "cache.sqlite3"))
