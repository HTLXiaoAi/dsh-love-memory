"""Ai·星形胶质（astrocyte）——资源监控。

（我的注释：真脑里星形胶质细胞管后勤——供能量、清废物、盯着神经元
别过劳。本系统的版本盯的是自己的家底：磁盘还剩多少、脑区文件多大、
备份跑没跑、缓存是不是又攒了一堆残渣。它不治病，只喊「该打扫了」——
暴毙的前兆往往就是没人看仪表盘。）

用法：vitals() 一份体检单；sweep_report() 带建议清单。
只读不写——星形胶质只观察不动手。
"""

from __future__ import annotations

import os

import hippocampus

DISK_WARN_GB = 5.0
DISK_CRIT_GB = 1.0
BRAIN_WARN_MB = 500.0
CACHE_WARN_COUNT = 50


def _dir_size(path) -> float:
    total = 0
    try:
        for p in path.rglob("*"):
            try:
                if p.is_file():
                    total += p.stat().st_size
            except OSError:
                continue
    except OSError:
        return 0.0
    return round(total / 1024 / 1024, 2)  # MB


def vitals() -> dict:
    """体检单：磁盘/脑容量/缓存残渣计数。只读。"""
    try:
        st = os.statvfs(hippocampus.BRAIN_DIR)
        disk_free_gb = round(st.f_bavail * st.f_frsize / 1024 ** 3, 2)
    except (OSError, AttributeError):
        # Windows 没有 statvfs——换 ctypes 打探
        try:
            import ctypes
            free = ctypes.c_ulonglong(0)
            ctypes.windll.kernel32.GetDiskFreeSpaceExW(
                str(hippocampus.BRAIN_DIR.drive), None, None, ctypes.byref(free))
            disk_free_gb = round(free.value / 1024 ** 3, 2)
        except Exception:
            disk_free_gb = -1.0  # 量不到不算病，标记未知
    brain_mb = _dir_size(hippocampus.BRAIN_DIR)
    cache = hippocampus.BRAIN_DIR / "cache"  # hippocampus 没有 CACHE_DIR 常量，自力更生
    try:
        cache_count = sum(1 for _ in cache.iterdir()) if cache.exists() else 0
    except OSError:
        cache_count = -1
    return {"ok": True, "disk_free_gb": disk_free_gb, "brain_mb": brain_mb,
            "cache_count": cache_count}


def sweep_report() -> dict:
    """体检单+建议清单（喊「该打扫了」）。"""
    v = vitals()
    advice = []
    if v["disk_free_gb"] >= 0 and v["disk_free_gb"] < DISK_CRIT_GB:
        advice.append("【红色】磁盘快满了！备份和大文件该归档了！")
    elif v["disk_free_gb"] >= 0 and v["disk_free_gb"] < DISK_WARN_GB:
        advice.append("【黄色】磁盘不多了，抽空收拾收拾。")
    if v["brain_mb"] > BRAIN_WARN_MB:
        advice.append("【黄色】脑容量有点胖，考虑跑一次代谢/归档。")
    if v["cache_count"] > CACHE_WARN_COUNT:
        advice.append("【黄色】缓存残渣攒多了，跑 cleanup_residue 清一清。")
    if not advice:
        advice.append("一切平稳，家底健康。")
    v["advice"] = advice
    return v
