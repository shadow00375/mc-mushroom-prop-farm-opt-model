from mcrcon import MCRcon

# 请替换成你自己的服务器信息
HOST = 'localhost'  # 如果服务器在本机
PORT = 25575
PASSWORD = '2310'

try:
    # 推荐使用 with 语句，它会自动处理连接和断开[reference:2]
    with MCRcon(HOST, PASSWORD, port=PORT) as mcr:
        # 发送一个简单的命令来测试
        response = mcr.command("list")
        print(f"连接成功！服务器返回：{response}")
except Exception as e:
    print(f"连接失败，请检查：{e}")