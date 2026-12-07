from socket import *
import sys

# 读入要监听的端口号
if len(sys.argv) <= 1:
    print('Usage : "python ProxyServer.py server_ip"\n[server_ip : It is the IP Address Of Proxy Server')
    sys.exit(2)

# 为代理服务器 创建一个TCP套接字、绑定端口号、设置服务器最大连接客户机数量为3
tcpSerSock = socket(AF_INET, SOCK_STREAM)
tcpSerSock.bind(('', int(sys.argv[1])))
tcpSerSock.listen(3)

while 1:
    # 准备从客户机接收响应消息
    print('准备从客户机接收响应消息...')
    tcpCliSock, addr = tcpSerSock.accept()
    print('接收到一个连接，来自：', addr)

    # 获取客户机发送过来的消息
    message = tcpCliSock.recv(4096).decode()
    print('客户机发送过来的消息：', message)

    # 从消息从提取出文件名
    if message.find("HTTP") == -1:
        continue
    filename = message.strip().split()[1].partition("/")[2]+".html"
    print('文件名：', filename)

    try:
        # 检查要访问的文件是否在此Web代理服务器中
        print('开始检查代理服务器中是否存在文件：', filename)
        f = open(filename, "r")
        outputdata = f.readlines()
        print('文件存在在代理服务器中')
        # 文件存在在代理服务器中，返回响应消息(请求的web网页)给客户机
        tcpCliSock.send(b"HTTP/1.0 200 OK\r\n")
        tcpCliSock.send(b"Content-Type:text/html\r\n")
        tcpCliSock.send(b"\r\n")
        for i in range(0, len(outputdata)):
            tcpCliSock.send(outputdata[i].encode())
        tcpCliSock.send(b"\r\n")
        print('Read from cache')

    # 文件不在代理服务器当中，返回404
    except IOError:
        tcpCliSock.send(b"HTTP/1.0 404 sendErrorErrorError\r\n")
        tcpCliSock.send(b"Content-Type:text/html\r\n")
        tcpCliSock.send(b"\r\n")

    print('关闭套接字：tcpCliSock')
    tcpCliSock.close()
print('关闭套接字：tcpSerSock')
tcpSerSock.close()
