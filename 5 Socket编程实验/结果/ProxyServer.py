from socket import *
import sys
import os

# 读入要监听的端口号
if len(sys.argv) <= 1:
    print('Usage : "python ProxyServer.py server_ip"\n[server_ip : It is the IP Address Of Proxy Server')
    sys.exit(2)

# 为代理服务器 创建一个TCP套接字、绑定端口号、设置服务器最大连接客户机数量为100
tcpSerSock = socket(AF_INET, SOCK_STREAM)
tcpSerSock.bind(('', int(sys.argv[1])))
tcpSerSock.listen(100)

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
    webName = message.strip().split()[1].partition("/")[2]
    filename = webName + ".html"
    print('文件名：', filename)

    try:
        # 检查要访问的文件是否在此Web代理服务器中
        print('开始检查代理服务器中是否存在文件：', filename)
        f = open(filename, "r", encoding="utf-8")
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

    # 文件不在代理服务器当中，代理服务器就会向远端服务器请求消息，保存好了再返回给客户机
    except IOError:
        print('文件不存在在代理服务器中')
        try:
            new_socket = socket(AF_INET, SOCK_STREAM)
            HOST = webName
            PORT = 80
            new_socket.connect((HOST, PORT))
            # 向远程服务器发送请求
            request = f"GET / HTTP/1.1\r\nHost: {HOST}\r\n\r\n"
            new_socket.send(request.encode())
            # 设置超时时间
            new_socket.settimeout(0.5)
            # 接受远程服务器的回复数据
            response = b""
            while True:
                try:
                    data = new_socket.recv(4096)
                    if not data:
                        break
                # 超时结束读取，防止缓冲区不满被卡住
                except timeout:
                    break
                response += data
            # 解码数据，并从中找到返回的网页代码
            response_str = response.decode()
            begin = response_str.find("<!DOCTYPE html>")

            # 从远程服务器找到了网页，则保存并发送回客户端
            if begin != -1:
                html_code = response_str[begin:]
                if os.path.exists(filename):
                    continue
                else:
                    with open(filename, 'w', encoding="utf-8") as f:
                        f.write(html_code)
                        f.flush()

        # 当远程服务器也找不到请求的网页才返回404
        except gaierror as e:
            tcpCliSock.send(b"HTTP/1.0 404 sendErrorErrorError\r\n")
            tcpCliSock.send(b"Content-Type:text/html\r\n")
            tcpCliSock.send(b"\r\n")

        # 处理其他错误
        except Exception as e:
            print(e)
            print("Illegal request")

    print('关闭套接字：tcpCliSock')
    tcpCliSock.close()
print('关闭套接字：tcpSerSock')
tcpSerSock.close()
