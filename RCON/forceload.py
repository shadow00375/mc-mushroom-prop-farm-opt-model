from mcrcon import MCRcon

RCON_HOST = 'localhost'
RCON_PORT = 25575
RCON_PASSWORD = '2310'

# 区块坐标范围
start_chunk_x, start_chunk_z = 0, 0
end_chunk_x, end_chunk_z = 31, 31

# 每次加载 16x16 个区块
step = 16

try:
    with MCRcon(RCON_HOST, RCON_PASSWORD, port=RCON_PORT) as mcr:
        for x in range(start_chunk_x, end_chunk_x + 1, step):
            for z in range(start_chunk_z, end_chunk_z + 1, step):
                # 将区块坐标转换为方块坐标
                block_x1 = x * 16
                block_z1 = z * 16
                block_x2 = (x + step - 1) * 16 + 15
                block_z2 = (z + step - 1) * 16 + 15
                
                command = f"forceload add {block_x1} {block_z1} {block_x2} {block_z2}"
                response = mcr.command(command)
                print(f"加载区块区域 ({x},{z}) -> ({x+step-1},{z+step-1}): {response}")
except Exception as e:
    print(f"错误: {e}")