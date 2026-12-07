from socket import *
import sys
import os

# 读入要监听的端口号
if len(sys.argv) <= 1:
	print('Usage : "python ProxyServer.py server_ip"\n[server_ip : It is the IP Address Of Proxy Server')
	sys.exit(2)

# 为代理服务器 创建一个TCP套接字、绑定端口号、设置服务器最大连接客户机数量为100
tcpSerSock = #Fill in start
...
#Fill in end

while 1:
	# 准备从客户机接收响应消息
	print('准备从客户机接收响应消息...')
	tcpCliSock, addr =  # Fill in start #Fill in end
	print('接收到一个连接，来自：', addr)

	# 获取客户机发送过来的消息
	message =  # Fill in start #Fill in end
	print('客户机发送过来的消息：', message)

	# 从消息从提取出文件名
	if message.find("HTTP") == -1:
		continue
	filename =  # Fill in start #Fill in end
	print('文件名：', filename)

	try:
		# 检查要访问的文件是否在此Web代理服务器中
		print('开始检查代理服务器中是否存在文件：', filename)
		f = open(filename, "r", encoding="utf-8")
		outputdata = f.readlines()
		print('文件存在在代理服务器中')
		# 文件存在在代理服务器中，返回响应消息(请求的web网页)给客户机
		# Fill in start
		# Fill in end
		print('Read from cache')

	# 文件不在代理服务器当中，代理服务器就会向远端服务器请求消息，保存好了再返回给客户机
	except IOError:
		print('文件不存在在代理服务器中')
		try:
			new_socket = #Fill in start
			...
			#Fill in end

		# 当远程服务器也找不到请求的网页才返回404
		except gaierror as e:
		# Fill in start
		# Fill in end

		# 处理其他错误
		except Exception as e:
			print(e)
			print("Illegal request")

	print('关闭套接字：tcpCliSock')
	tcpCliSock.close()
print('关闭套接字：tcpSerSock')
tcpSerSock.close()
