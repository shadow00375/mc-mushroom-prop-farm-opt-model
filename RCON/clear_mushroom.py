from mcrcon import MCRcon

RCON_HOST = 'localhost'
RCON_PORT = 25575
RCON_PASSWORD = '2310'

# 要清除的区域（方块坐标）
X_MIN, X_MAX = -500, 500
Z_MIN, Z_MAX = -500, 500
Y = -60

# 每批的边长（128 安全，181 是理论上限）
STEP = 128

def main():
    try:
        with MCRcon(RCON_HOST, RCON_PASSWORD, port=RCON_PORT) as mcr:
            print(f"开始清除 y={Y} 的方块...")
            for x1 in range(X_MIN, X_MAX + 1, STEP):
                for z1 in range(Z_MIN, Z_MAX + 1, STEP):
                    x2 = min(x1 + STEP - 1, X_MAX)
                    z2 = min(z1 + STEP - 1, Z_MAX)

                    command = f"fill {x1} {Y} {z1} {x2} {Y} {z2} minecraft:air"
                    response = mcr.command(command)
                    print(f"({x1},{z1}) -> ({x2},{z2}): {response}")
            print("清除完成！")
    except Exception as e:
        print(f"错误: {e}")

if __name__ == "__main__":
    main()