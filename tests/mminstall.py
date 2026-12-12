#!/usr/bin/env
# writen by ddcw
# mini mysql install

import os
import re
import time
import socket
import tarfile
from mmutils import LOCALCMD


def CHECK_TCP_PORT(host,port):  
	family = socket.AF_INET
	try:
		_tmp = socket.inet_aton(host)
	except:
		family = socket.AF_INET6
	try:
		conn = socket.socket(family, socket.SOCK_STREAM)
		conn.connect((host,port))
		conn.close()
		return True # 端口通
	except:
		return False

class MMINSTALL(object):
	def __init__(self,mysqlpack,workdir,log):
		self.mysqlpack = mysqlpack
		self.workdir = workdir
		self.log = log if log is not None else self.lognone
		self.status = None # 安装是否成功
		self.msg = '' 
		self.host = '127.0.0.1' # 监听端口
		self.port = None # 如果设置了端口,则直接使用,否则使用版本来作为端口
		self.user = 'root' # 默认创建的用户(user@'%')
		self.password = '123456'
		self.osuser = 'mysql'
		self.cnf = ['innodb_file_per_table=1','skip_name_resolve'] # 默认参数(如果要设置innodb_page_size可在这)

		# 解压之后确认的信息
		self.mysql_version = None # 解压之后,查看的版本(使用mysql --version)
		self.datadir = None
		self.basedir = None
		self.cnfname = None
		self.log_error = None
		self.socket = None
		self.pidfile = None
		self.keyring_file = None # 如果支持加密的话,就整个keyring-file
		self.start_script = None # 启动脚本 (startmysql_port.sh)
		self.stop_script = None
		self.connect_script = None
		self.connect_cmd = None # 连库命令
		self.mysqldir = None

	def get_conn(self):
		return {'host':self.host,'port':self.port,'user':self.user,'password':self.password}

	def lognone(self,*args):
		pass

	def check_version(self,v2):
		v1 = self.mysql_version
		v1f = v1.split('-')[0].split('.')[:3]
		v2f = v2.split('-')[0].split('.')[:3]
		return int(''.join([ str(v).zfill(4) for v in v1f ])) >= int(''.join([ str(v).zfill(4) for v in v2f ]))

	# 执行SQL
	def run_sql(self,sql):
		pass

	# 设置环境(准备目录,配置文件)
	def set_env(self):
		self.log.info('set env')
		os.makedirs(self.datadir)
		cnf = f"[mysqld]\n"
		cnf += f"user={self.osuser}\n"
		cnf += f"basedir={self.basedir}\n"
		cnf += f"datadir={self.datadir}\n"
		cnf += f"log_error={self.log_error}\n"
		cnf += f"socket={self.socket}\n"
		cnf += f"bind_address={self.host}\n"
		cnf += f"port={self.port}\n"
		cnf += f"server_id={self.port}\n"
		cnf += f"pid_file={self.pidfile}\n"
		cnf += "\n".join([ x for x in self.cnf ]) + "\n"
		if self.keyring_file is not None:
			cnf += f"early_plugin_load=keyring_file.so\n"
			cnf += f"keyring_file_data={self.keyring_file}\n"
		# 配置文件
		with open(self.cnfname,'w', encoding='utf-8') as f:
			f.write(cnf)

		# 启动脚本
		with open(self.start_script,'w', encoding='utf-8') as f:
			f.write(f'cd {self.basedir};nohup ./bin/mysqld_safe --defaults-file={self.cnfname} >/dev/null 2>&1 </dev/null &')

		# 停库脚本
		with open(self.stop_script,'w', encoding='utf-8') as f:
			#f.write(f'kill `cat {self.pidfile}`')
			f.write(f'{self.basedir}/bin/mysqladmin --no-defaults -S{self.socket} -uroot  shutdown')
			

		# 连库脚本
		with open(self.connect_script,'w', encoding='utf-8') as f:
			f.write(f'{self.basedir}/bin/mysql --no-defaults -S{self.socket} -uroot')
			#f.write(f'{self.basedir}/bin/mysql -h127.0.0.1 -uroot -p{self.password}')
		self.connect_cmd = [f'{self.basedir}/bin/mysql','--no-defaults',f'-S{self.socket}','-uroot']

		# 创建用户
		self.log.info('create user',self.osuser)
		status,errorcode,rst,err = LOCALCMD(['useradd','-r',self.osuser],)

		# 修改权限
		self.log.info('set permission')
		status,errorcode,rst,err = LOCALCMD(['chown',f'{self.osuser}:{self.osuser}',self.mysqldir,'-R'])

	# 解压
	def decompress(self):
		# 看是否已经解压(一个个文件校验, 如果解压过,但不完整,就退出)
		self.log.info('check',self.mysqlpack)
		tf = tarfile.open(self.mysqlpack,'r')
		#firstname = tf.getnames()[0].split('/')[0] # 这玩意居然先全部解压...
		firstname = tf.next().name.split('/')[0]
		tf.close()
		tf = tarfile.open(self.mysqlpack,'r')
		self.basedir = os.path.abspath(os.path.join(self.workdir,firstname))
		self.log.info('basedir',self.basedir)
		if os.path.exists(self.basedir): # 可能解压过了
			for fname in tf.getnames():
				filename = os.path.join(self.workdir,fname)
				if not os.path.exists(filename):
					self.status = False
					self.msg = f"{filename} not exists, it's recommended to clear it"
					return None
		else: # 解压
			self.log.info('uncompress',self.mysqlpack)
			tf.extractall(self.workdir)
			self.log.info('uncompress finish',self.mysqlpack)

		# 执行--version获取版本,顺便还能看看能不能跑mysqld
		mysqld = os.path.join(self.basedir,'bin/mysqld')
		self.log.info('check mysqld version',mysqld)
		status,errorcode,stdout,stderr = LOCALCMD([mysqld,'--version'])
		if status:
			m = re.search(r'Ver\s+(\d+)\.(\d+)\.(\d+)',stdout)
			if m:
				self.mysql_version = '.'.join(m.groups())
			else:
				self.status = False
				self.msg = f"unknown mysql version"
		else:
			self.status = False
			self.msg = f"can not run mysqld --version errorcode:{errorcode} {stdout} {stderr}"
			return None

		# 端口设置(如果没有给的话)
		#self.port = int(''.join([ x for x in self.mysql_version.split('.') ])) if self.port is None else int(self.port)
		# 端口设置
		if self.port is None:
			m = self.mysql_version.split('-')[0].split('.')
			self.port = int(m[0] + m[1] + m[2].zfill(2))
		else:
			self.port = int(self.port)
		# 数据目录
		datadir = os.path.abspath(os.path.join(self.workdir,f"mysql_{self.port}"))
		self.mysqldir = datadir
		self.datadir = os.path.join(datadir,'data')
		self.log_error = os.path.join(datadir,'mysql.error')
		self.socket = os.path.join(datadir,'mysql.sock')
		self.pidfile = os.path.join(datadir,'mysql.pid')
		self.cnfname = os.path.join(datadir,'my.cnf')
		if os.path.exists(datadir):
			self.status = False
			self.msg = f"dir {datadir} exists"
			return None
		self.log.info(f"datadir={self.datadir}")
		self.log.info(f"log_error={self.log_error}")
		self.log.info(f"socket={self.socket}")
		if self.check_version('5.7.13') and not self.check_version('8.1.0'):
			self.keyring_file = os.path.join(datadir,'keyringfile')

		# 检查端口
		if CHECK_TCP_PORT(self.host,self.port):
			self.status = False
			self.msg = f"{self.host}:{self.port} in use"
			return None
		self.status = True

		# 设置常用脚本名字
		self.start_script = os.path.join(self.workdir,'startmysql_') + str(self.port) + '.sh'
		self.stop_script = os.path.join(self.workdir,'stopmysql_') + str(self.port) + '.sh'
		self.connect_script = os.path.join(self.workdir,'connectmysql_') + str(self.port) + '.sh'

	# 初始化,设置root@localhost密码为self.password
	def initdb(self):
		# 初始化数据库命令
		dfoptions = [f'--datadir={self.datadir}',f'--basedir={self.basedir}']
		if self.check_version('5.7.6'): # bin/mysqld
			initdbcmd = [ os.path.join(self.basedir,'bin/mysqld'), f'--defaults-file={self.cnfname}','--initialize-insecure',*dfoptions]
		elif self.check_version('5.7.0'): # bin/mysql_install_db
			initdbcmd = [ os.path.join(self.basedir,'bin/mysql_install_db'), f'--defaults-file={self.cnfname}','--insecure',*dfoptions]
		elif self.check_version('5.0.0'): # scripts/mysql_install_db
			initdbcmd = [ os.path.join(self.basedir,'scripts/mysql_install_db'), f'--defaults-file={self.cnfname}',*dfoptions]
		else:
			self.status = False
			self.msg = 'can not initdb'
			return None

		# 授权命令
		setdfuserpwd = f"SET PASSWORD FOR 'root'@'127.0.0.1' = PASSWORD('{self.password}');"
		if self.check_version('5.6.6'):
			usercmd = [ *self.connect_cmd,'-e',f"CREATE USER root@'%' IDENTIFIED BY '{self.password}';GRANT ALL PRIVILEGES ON *.* TO 'root'@'%';FLUSH PRIVILEGES;{'' if self.check_version('5.7.0') else setdfuserpwd}"]
		else:
			usercmd = [ *self.connect_cmd,'-e',f"GRANT ALL PRIVILEGES ON *.* TO 'root'@'%' IDENTIFIED BY '{self.password}';FLUSH PRIVILEGES;{setdfuserpwd}"]

		self.log.info('initdb:'," ".join(initdbcmd))
		status,errorcode,rst,err = LOCALCMD(initdbcmd,)
		if not status:
			self.status = False
			self.msg = f"initdb faild {err} error log:{self.log_error}"
			return None
		self.log.info("start db")
		if not self.startdb():
			self.log.error('start db faild')
			self.status = False
			return None
		self.log.info("create user root@'%'")
		status,errorcode,rst,err = LOCALCMD(usercmd,)
		if not status:
			self.log.error('create user faild')
			self.status = False

	# 安装,调度的
	def install(self):
		self.decompress()
		if not self.status:
			return None
		self.set_env()
		self.initdb()
		if not self.status:
			return None
		#self.start()
		return self.get_conn()

	# 检查端口连接
	def _checkconn(self,timeout=60):
		for i in range(timeout):
			print('.',end='',flush=True)
			if CHECK_TCP_PORT(self.host,self.port):
				print()
				return True
			time.sleep(1)
		print()
		return False

	# 启动数据库(等待启动完成),如果启动了就直接跳过
	def startdb(self,timeout=60):
		#if self._checkconn(timeout):
		#	return True
		status,errorcode,stdout,stderr = LOCALCMD(['sh',f'{self.start_script}'])
		if status:
			if self._checkconn(timeout):
				return True
			else:
				return False
		else:
			self.msg = f"{stderr}"
			return False
		return True

	# 停止数据库(不用管是否停完了)
	def stopdb(self):
		status,errorcode,stdout,stderr = LOCALCMD(['sh',f'{self.stop_script}'])
