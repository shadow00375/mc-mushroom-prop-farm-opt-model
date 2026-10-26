from mcrcon import MCRcon
import time

# --- 实验参数配置 ---
RCON_HOST = 'localhost'
RCON_PORT = 25575
RCON_PASSWORD = '2310'

# 阵列的起始坐标（第一个蘑菇的位置）
START_X, START_Y, START_Z = 0, -60, 0
# 蘑菇之间的间隔
SPACING = 50
# 在 X 和 Z 方向上分别生成多少个蘑菇
COUNT_X = 10
COUNT_Z = 10
MUSHROOM_TYPE = 'minecraft:red_mushroom'  # 可以改为 'minecraft:brown_mushroom' 或其他方块类型

def main():
    try:
        with MCRcon(RCON_HOST, RCON_PASSWORD, port=RCON_PORT) as mcr:
            print("RCON 连接成功，开始放置蘑菇...")
            
            # 遍历坐标网格
            for i in range(COUNT_X):
                for j in range(COUNT_Z):
                    x = START_X + i * SPACING
                    z = START_Z + j * SPACING
                    
                    # 使用 setblock 命令放置方块，'replace' 模式是默认的，能安全地替换空气
                    command = f"setblock {x} {START_Y} {z} {MUSHROOM_TYPE}"
                    response = mcr.command(command)
                    print(f"({x}, {START_Y}, {z}) -> {response}")
                    
                    # 短暂延迟，避免在极短时间内发送过多命令
                    time.sleep(0.05)
            
            print("所有蘑菇放置完毕！")
    except Exception as e:
        print(f"发生错误: {e}")

if __name__ == "__main__":
    main()