#!/usr/bin/env python
# writen by ddcw
# 测试模块的入口, 如果未提供连接方式,则先安装mysql. 如果提供了环境,则直接校验权限

import os
import sys
import argparse
import datetime
import time
import ssl
import urllib.request
from urllib.parse import urlparse

# 啊,有牛!
import minipymysql2 as pymysql
from mmutils import LOCALCMD
from mmdata import MMDATA
from mmcompare import COMPARE
from mmutils import analyzecompare,dict2md,dict2txt,dict2html
from mminstall import MMINSTALL

def _argparse():
	parser = argparse.ArgumentParser(add_help=False,description="test ibd2sql. https://github.com/ddcw/ibd2sql")
	parser.add_argument("--help",action="store_true",dest="HELP",default=False,help="show help")
	parser.add_argument("--version","-v",action="store_true",dest="VERSION",default=False,help="show version")
	parser.add_argument("--host","-h",dest="HOST",default='127.0.0.1',help="mysql server host")
	parser.add_argument("--port","-P",dest="PORT",type=int,default=3306,help="mysql server port")
	parser.add_argument("--user","-u",dest="USER",default='root',help="mysql user")
	parser.add_argument("--password","-p",dest="PASSWORD",help="mysql user's password")
	parser.add_argument("--databases","-D",dest="DATABASE",default="ddcw_test01",help="src database(auto create)")
	parser.add_argument("--detail-ddl",action="store_true",dest="DETAIL_DDL",default=False,help="show complete ddl attr")
	parser.add_argument("--detail-dml",action="store_true",dest="DETAIL_DML",default=False,help="show inconsistend data with row detail")
	parser.add_argument("--clean",action="store_true",dest="CLEAN",default=False,help="clean env after test")
	parser.add_argument("--html",nargs='?',const=True,dest="HTML",help="result of html")
	parser.add_argument("--md","--markdown",nargs='?',const=True,dest="MARKDOWN",help="result of html")
	parser.add_argument("--log",nargs='?',const=True,dest="LOG_FILE",help="log file")
	parser.add_argument("--keyring-file",action="store",dest="KEYRING_FILE",help="keyring filename")
	# innodb_page_size require version >= 5.6.3 ?
	parser.add_argument("--page-size",action="store",dest="INNODB_PAGE_SIZE",help="innodb_page_size")
	parser.add_argument("--work-dir",action="store",dest="WORKDIR",default="/tmp/mysql_install",help="work dir, default /tmp/mysql_install (install dir if with pack)")

	# 支持指定软件包(url)
	parser.add_argument(dest='FILENAME', help='mysql pack or url of download', nargs='?')

	if parser.parse_args().VERSION:
		print('ibd2sql-2.x-test v0.1')
		sys.exit(1)

	if parser.parse_args().HELP:
		parser.print_help()
		sys.exit(1)

	parser = parser.parse_args()
	return parser

class LOG(object):
	def __init__(self,filename=None):
		self.filename = filename
		if self.filename is not None:
			if self.filename is True:
				#self.f = sys.stderr
				self.f = sys.stdout
			else:
				self.f = open(self.filename,'a')
		else:
			self._write = self._write_nothing

	def _write_nothing(self,msg):
		pass

	def _write(self,msg):
		self.f.write(msg)
		self.f.flush()

	def info(self,*args):
		msg = f"[{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] [INFO] {' '.join([ str(x) for x in args ])}\n"
		return self._write(msg)

	def error(self,*args):
		msg = f"[{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] [ERROR] {' '.join([ str(x) for x in args ])}\n"
		return self._write(msg)

	def warning(self,*args):
		msg = f"[{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] [WARNING] {' '.join([ str(x) for x in args ])}\n"
		return self._write(msg)

	def __close__(self):
		if self.filename is not None:
			self.f.close()

def run_sql(conn,sql):
	cursor = conn.cursor()
	cursor.execute(sql)
	data = cursor.fetchall()
	cursor.close()
	return data

def check_version(v1,v2):
	v1f = v1.split('-')[0].split('.')[:3]
	v2f = v2.split('-')[0].split('.')[:3]
	return int(''.join([ str(v).zfill(4) for v in v1f ])) >= int(''.join([ str(v).zfill(4) for v in v2f ]))

def replaceutf8mb3(sql):
	return sql.replace('CHARACTER SET utf8mb3','CHARACTER SET utf8').replace(' COLLATE utf8mb3_',' COLLATE utf8_').replace('DEFAULT CHARSET=utf8mb3','DEFAULT CHARSET=utf8')

def parseibdandrunsql(conn,cmd,log,needreplaceddl,dml=False):
	# 先跑DDL
	status,errorcode,rst,err = LOCALCMD([*cmd,'--ddl'],'../')
	if not status:
		return {f"DDL: status:{status},errorcode:{errorcode},rst:{rst},err:{err}\ncmd:{cmd}"}
	ddl = replaceutf8mb3(rst) if needreplaceddl else rst
	run_sql(conn,ddl)

	# 再看是否需要解析数据
	if dml:
		status,errorcode,rst,err = LOCALCMD([*cmd,'--sql'],'../')
		if not status:
			return {f"DML: status:{status},errorcode:{errorcode},rst:{rst},err:{err}\ncmd:{cmd}"}
		for sql in rst.split(';\n'):
			if sql.rstrip() == '':
				continue
			run_sql(conn,sql)
		run_sql(conn,'COMMIT')

if __name__ == '__main__':
	parser = _argparse()
	workdir = parser.WORKDIR
	log = LOG(parser.LOG_FILE)
	log.info('begin test ibd2sql-v2.x:')
	conninfo = {'host':parser.HOST,'port':parser.PORT,'user':parser.USER,'password':parser.PASSWORD}
	schema_src = parser.DATABASE
	schema_dst = parser.DATABASE + "_dst"
	if parser.FILENAME is not None: # install mysql
		tfname = parser.FILENAME
		if os.path.exists(tfname):# 本地文件
			log.info('it is localfile:',tfname)
		#elif tfname.startswith('http'): # url
		else: # http/https/ftp/file 都可以, 其它的就直接报错吧
			url = tfname
			name = os.path.basename(urlparse(url).path)
			fn = os.path.join(workdir, name)
			os.makedirs(workdir, exist_ok=True)
			if os.path.exists(fn) and os.path.getsize(fn) > 0: # 已存在,就跳过
				log.info(f'{fn} exists, skip download')
			else:
				log.info(f'start download {url} to {fn}')
				ctx = ssl.create_default_context() # 需要证书
				ctx.check_hostname = False
				ctx.verify_mode = ssl.CERT_NONE
				with urllib.request.urlopen(url, timeout=30, context=ctx) as r, open(fn, 'wb') as f:
					while True:
						buf = r.read(1024 * 1024)
						if not buf:
							break
						f.write(buf)
			tfname = fn
		#else:
		#	print(f'unknown {tfname}')
		#	sys.exit(3)
		# 安装mysql
		mminstall = MMINSTALL(tfname,workdir,log)
		if parser.INNODB_PAGE_SIZE is not None:
			mminstall.cnf.append(f'innodb_page_size={parser.INNODB_PAGE_SIZE}')
		mminstall.install()
		if mminstall.status:
			log.info('mysql install finish')
			conninfo = mminstall.get_conn()
			log.info(conninfo)
		else:
			print('mysql install faild',mminstall.msg)
			sys.exit(4)
		# kering_file
		#parser.KEYRING_FILE = mminstall.keyring_file
		#exit(1)

	log.info(f"src db:{schema_src}\tdst db:{schema_dst}")
	# 检查环境(连接)
	conn = pymysql.connect(**conninfo)
	mysql_version = run_sql(conn,'select @@version')[0][0]
	if isinstance(mysql_version,bytes): # 老版本可能返回的是binary...
		mysql_version = mysql_version.decode()
	mysql_datadir = run_sql(conn,'select @@datadir')[0][0]
	if isinstance(mysql_datadir,bytes):
		mysql_datadir = mysql_datadir.decode()
	needreplaceddl = check_version('5.5.3',mysql_version)

	# 设置环境(删库+建库)
	for sql in [
		f'drop database if exists {schema_src}',
		f'drop database if exists {schema_dst}',
		f'create database {schema_src}',
		f'create database {schema_dst}',
	]:
		log.info('RUN SQL:',sql)
		run_sql(conn,sql)

	# 生成数据
	mdata = MMDATA(conn,schema_src,log)
	log.info('start generating data')
	mdata.run()
	run_sql(conn,'flush tables;')
	log.info('waiting table flush.')
	for i in range(10):
		print('.',end='',flush=True)
		time.sleep(1)
	print()

	run_sql(conn,"set sql_mode=''") # 测试案例里有date:0000-00-00
	# 记录分区表:
	partition_tables = {}
	for tname in os.listdir(f'{mysql_datadir}{schema_src}'):
		t = tname.find('#')
		if t>0:
			name = tname[:t]
			if name not in partition_tables:
				partition_tables[name] = [tname]
			else:
				partition_tables[name].append(tname)

	# 基础选项
	cmd = ['python3','main.py','--set','hex-string','--schema',schema_dst,'--complete',]
	if parser.KEYRING_FILE is not None:
		cmd.append('--keyring-file')
		cmd.append(parser.KEYRING_FILE)
	else: # 如果未指定keyring-file的话,自动识别
		kf = run_sql(conn,"show variables like 'keyring_file_data'")
		if check_version(mysql_version,'5.7.11') and len(kf) == 1:
			cmd.append('--keyring-file')
			cmd.append(kf[0][1])

	# 解析数据并导入数据库 (先建表(注意字符集),然后导入数据(注意schema))
	# 先导入有外键的父表
	for table in mdata.tables_parent:
		log.info('CREATE PARENT TABLE:',table)
		ibdfilename = f'{mysql_datadir}{schema_src}/{table}.ibd'
		tcmd = [*cmd,ibdfilename]
		rst = parseibdandrunsql(conn,tcmd,log,needreplaceddl,True)
		if rst is not None:
			print(rst)
			sys.exit(1)

	for table in mdata.tables:
		if table in mdata.tables_parent:
			continue # 跳过父表
		log.info("parse table:",table)
		if table in partition_tables:
			for tname in partition_tables[table]:
				log.info("parse table:",table,'partition table:',tname)
				ibdfilename = f'{mysql_datadir}{schema_src}/{tname}'
				tcmd = [*cmd,ibdfilename,]
				rst = parseibdandrunsql(conn,tcmd,log,needreplaceddl,True)
				if rst is not None:
					print(rst)
					sys.exit(1)
		else:
			ibdfilename = f'{mysql_datadir}{schema_src}/{table}.ibd'
			tcmd = [*cmd,ibdfilename]
			rst = parseibdandrunsql(conn,tcmd,log,needreplaceddl,True)
			if rst is not None:
				print(rst)
				sys.exit(1)

	# 校验数据一致性
	c = COMPARE(conn,conn,schema_src,schema_dst)
	rst = analyzecompare(c.compare_db(),detail_dml=parser.DETAIL_DML,detail_ddl=parser.DETAIL_DDL)
	html = parser.HTML
	md = parser.MARKDOWN
	if html is not None: # 需要输出html
		if isinstance(html,bool): # 没有指定文件
			print(dict2html(rst))
		else:
			with open(html,'w', encoding='utf-8') as f:
				f.write(dict2html(rst))
			print('output finish:',html)
	if md is not None: # 需要输出html
		if isinstance(md,bool): # 没有指定文件
			print(dict2md(rst))
		else:
			with open(md,'w', encoding='utf-8') as f:
				f.write(dict2md(rst))
			print('output finish:',md)
	if html is None and md is None:
		print(dict2txt(rst))

