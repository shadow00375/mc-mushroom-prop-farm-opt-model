import csv
import os
import glob
import re
import sys
from datetime import datetime

from mcrcon import MCRcon

# ===== 配置 =====
# CSV_DIR = r"D:\Mushroom\Server\plugins\MushroomLogger" 
# above CSV_DIR is for Edward's PC, below is for Chloe's PC, un-comment one and comment one depending on user
CSV_DIR = r"C:\VS Code\Minecraft_Mushroom_Propagation_Modelling\Server\plugins\MushroomLogger"
RCON_HOST = "localhost"
RCON_PORT = 25575
RCON_PASSWORD = "2310"   # 改成你的密码
# ================


def strip_mc_colors(s: str) -> str:
    """去掉 Minecraft 颜色代码（§a、§6 等）。"""
    return re.sub(r"§.", "", s)


def get_server_tps(mcr) -> tuple[float, str]:
    """
    通过 RCON 执行 /tps，返回 (tps, 来源说明)。
    失败时回退到 20.0。
    """
    try:
        raw = mcr.command("tps")
    except Exception as e:
        print(f"[警告] /tps 命令执行失败: {e}")
        return 20.0, "default (RCON error)"

    clean = strip_mc_colors(raw).strip()
    print(f"[/tps 原始输出] {clean}")

    # 不同 Paper 版本输出格式略有差异，依次尝试
    patterns = [
        r"TPS from last.*?:\s*([\d.]+)",   # 常见格式
        r"Current TPS:\s*([\d.]+)",
        r"TPS:\s*([\d.]+)",
    ]
    for p in patterns:
        m = re.search(p, clean, re.IGNORECASE)
        if m:
            return float(m.group(1)), "RCON /tps"

    # 回退：取第一个 0~20 之间的数字
    for token in re.findall(r"\d+\.\d+", clean):
        v = float(token)
        if 0.0 < v <= 20.01:
            return v, "RCON /tps (fallback parse)"

    print("[警告] 无法解析 /tps 输出，使用默认 20.0")
    return 20.0, "default (parse failed)"


def find_latest_csv(directory: str) -> str | None:
    """找目录下最新的原始 CSV，排除 *_with_tick.csv。"""
    files = [
        f for f in glob.glob(os.path.join(directory, "*.csv"))
        if not f.endswith("_with_tick.csv")
    ]
    return max(files, key=os.path.getmtime) if files else None


def main():
    # 可选参数：实验开始时 /time query gametime 的值，默认 0
    base_gametime = int(sys.argv[1]) if len(sys.argv) > 1 else 0

    latest = find_latest_csv(CSV_DIR)
    if latest is None:
        print(f"在 {CSV_DIR} 找不到任何 CSV 文件")
        return
    print(f"最新 CSV: {latest}")

    # --- 通过 RCON 获取实际 TPS ---
    tps = 20.0
    tps_source = "default"
    try:
        with MCRcon(RCON_HOST, RCON_PASSWORD, port=RCON_PORT) as mcr:
            tps, tps_source = get_server_tps(mcr)
    except Exception as e:
        print(f"[警告] RCON 连接失败: {e}")
    print(f"使用 TPS: {tps}  (来源: {tps_source})")

    # --- 读取 CSV ---
    with open(latest, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        print("CSV 为空，跳过")
        return

    base_time = datetime.fromisoformat(
        rows[0]["timestamp"].replace("Z", "+00:00")
    )
    print(f"基准时间 (UTC): {base_time.isoformat()}")
    print(f"基准游戏刻: {base_gametime}")

    # --- 写入新 CSV ---
    fieldnames = list(rows[0].keys())
    for col in ("est_tick", "tps_used"):
        if col not in fieldnames:
            fieldnames.append(col)

    output = latest.replace(".csv", "_with_tick.csv")

    with open(output, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for row in rows:
            ts = datetime.fromisoformat(
                row["timestamp"].replace("Z", "+00:00")
            )
            delta_seconds = (ts - base_time).total_seconds()
            est_tick = base_gametime + int(round(delta_seconds * tps))
            row["est_tick"] = est_tick
            row["tps_used"] = tps
            writer.writerow(row)

    print(f"已写入 {output}，共 {len(rows)} 行")


if __name__ == "__main__":
    main()