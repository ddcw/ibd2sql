#!/usr/bin/env python3
# writen by ddcw
# 生成测试数据的.

from mmtable import *

class MMDATA(object):
	def __init__(self,conn,schema,log=None):
		self.conn = conn
		self.schema = schema
		self.log = log if log is not None else self.lognone
		self.pre = 'ddcw_' # 表名前缀
		self._clean_ddl = [] # clean的时候执行的
		self.tables = [] # 已经创建成功的表(清理的时候执行的)
		self.tables_parent = [] # 外键的父表(需要先创建,删除的时候需要后删除)
		self.set_env()

	def lognone(self,*args):
		pass

	# 日志
	#def log(self,*args):
	#	if self.logfd is not None:
	#		self.logfd.write(f"{' '.join([ str(x) for x in args ])}\n")

	# 判断当前版本是否满足(True:满足(大于等于), False:不满足)
	def _check_version(self,v):
		v1f = self.mysql_version.split('-')[0].split('.')[:3]
		v2f = v.split('-')[0].split('.')[:3]
		return int(''.join([ str(v).zfill(4) for v in v1f ])) >= int(''.join([ str(v).zfill(4) for v in v2f ])) 

	def _run_sql(self,sql):
		try:
			cursor = self.conn.cursor()
			cursor.execute(sql)
			data = cursor.fetchall()
			cursor.close()
			return data
		except Exception as e:
			#self.log.error("ERROR:",e,'\nSQL:',sql,';')
			print("ERROR:",e,'\nSQL:',sql,';')
			exit(1)
		return None

	def get_table_name(self,name):
		return self.pre+'base_'+str(name)

	def get_name(self,name):
		return self.pre+str(name)

	def commit(self):
		self._run_sql('COMMIT')

	# 环境检查 (建库,切库)
	def set_env(self):
		self.mysql_version = self._run_sql('select @@version')[0][0]
		if isinstance(self.mysql_version,bytes):
			self.mysql_version = self.mysql_version.decode()
		if self._check_version('5.6.4'):
			self.page_size = self._run_sql('select @@innodb_page_size')[0][0]
			if isinstance(self.page_size,bytes):
				self.page_size = self.page_size.decode()
		else: # 老版本没有参数,
			self.page_size = 16384
		self.page_size = int(self.page_size)
		self._run_sql(f'create database if not exists {self.schema}')
		self._run_sql(f'use {self.schema}')

	# 运行所有示例
	def run(self):
		self.rbase()
		self.rcharset()
		self.rcompression()
		self.rencryption()
		self.rrowformat()
		self.rpartition()
		self.rkey()
		self.rcheck()
		self.rforeign()
		self.rvisible()
		self.rgenerated()
		self.rinstant()
		self.roverflow()
		self.rsp()

	# 清除创建的库/表 (如果是这玩意建的库,就删库,否则只删表)
	def clean(self):
		for table in self.tables: # 我们这里没有考虑外键,那是外键那的事情
			self._run_sql(f'drop table if exists {table}')
		for sql in self._clean_ddl:
			self._run_sql(sql)

	def _run_ddl(self,tablelist,drop=True):
		for table in tablelist:
			self.tables.append(table.name)
			self.log.info('CREATE TABLE',table.name)
			if drop:
				self._run_sql(f'drop table if exists `{table.name}`')
			self._run_sql(table.get_ddl())

	def _run_dml(self,tablelist):
		for table in tablelist:
			for sql in [ table.get_dml_min(), table.get_dml_max(), *table.get_dml_special(), *table.get_dml_default(), *table.get_dml_null()]:
				self._run_sql(sql)

	def _run_dml2(self,tablelist):
		for table in tablelist:
			for sql in [table.get_dml_min(), table.get_dml_max()]:
				self._run_sql(sql)

	def _run_dml_random(self,tablelist,rows):
		for table in tablelist:
			for x in range(rows):
				self._run_sql(table.get_dml_random())
			self.commit()

	def _run(self,tablelist,random_rows=20):
		self._run_ddl(tablelist,True)
		self._run_dml(tablelist)
		self._run_dml_random(tablelist,random_rows)

	def _run2(self,tablelist): # 只有max,min 不含random
		self._run_ddl(tablelist,True)
		self._run_dml2(tablelist)

	# 基础 类型测试(nullable,signed,default)
	def rbase(self):
		self._run([*self.rbase_int(),*self.rbase_decimal(),*self.rbase_bit(),*self.rbase_enum_set(),*self.rbase_datetime(),*self.rbase_geometry(),*self.rbase_json(),*self.rbase_vector(),*self.rbase_string(),*self.rbase_default()])

	# int类型(返回TABLE list)
	def rbase_int(self):
		tt = {
			'tinyint':TINYINT,'smallint':SMALLINT,'mediumint':MEDIUMINT,'int':INT,'bigint':BIGINT,
			'float':FLOAT,'double':DOUBLE,
			}
		table = []
		for t in tt:
			c = tt[t](f"c_{t}")
			#c.comment = f'{t}'
			cd = tt[t](f"cd_{t}")
			cd.default = 1
			cu = tt[t](f"cu_{t}")
			cu.signed = False #无符号也来一个
			cu.comment = f'{t} unsigned'
			cn = tt[t](f"cn_{t}")
			cn.nullable = False
			cn.comment = f'{t} not null'
			cun = tt[t](f"cun_{t}")
			cun.signed = False #无符号也来一个
			cun.comment = f'{t} not null unsigned'
			cun.nullable = False
			tab = TABLE(self.get_table_name(t))
			tab.add_column(c,cd,cu,cn,cun)
			tab.comment = f'test {t}'
			table.append(tab)
		return table

	def rbase_decimal(self):
		table = TABLE(self.get_table_name('decimal'))
		for m in [ 
				 tuple(),
				 (0,0), 
				(1,0), (1,1), (65,0), (65,30),
				(2,1), (5,2), (10,0), (10,2), (18,9),
			]:
			c = DECIMAL(f"c_{'_'.join(str(x) for x in m)}",m if m != tuple() else None)
			cd = DECIMAL(f"cd_{'_'.join(str(x) for x in m)}",m if m != tuple() else None)
			cu = DECIMAL(f"cu_{'_'.join(str(x) for x in m)}",m if m != tuple() else None)
			cn = DECIMAL(f"cn_{'_'.join(str(x) for x in m)}",m if m != tuple() else None)
			cun = DECIMAL(f"cun_{'_'.join(str(x) for x in m)}",m if m != tuple() else None)
			cd.default = 0
			cu.signed = False
			cun.signed = False
			cn.nullable = False
			cun.nullable = False
			table.add_column(c,cd,cu,cn,cun)
		return [table]

	def rbase_bit(self):
		table = TABLE(self.get_table_name('bit'))
		for x in [1,7,8,9,20,15,23,24,31,32,63,64]:
			c = BIT(f"c_{x}",x)
			cd = BIT(f"cd_{x}",x)
			cn = BIT(f"cn_{x}",x)
			cd.default = 0
			cn.nullable = False
			table.add_column(c,cd,cn)
		return [table]

	# char/varchar/text
	def rbase_string(self):
		table = []
		# CHAR & VARCHAR
		tt = {
			'char':[CHAR,[0,1,127,128,255]], 'varchar':[VARCHAR,[0,1,127,128,255,256,257,1024]],
			'binary':[BINARY,[0,1,127,128,255]], 'varbinary':[VARBINARY,[0,1,127,128,255,256,257,1024]],
			}
		if not self._check_version('5.7.9'): # 老版本还是compact格式
			tt['varchar'] = [VARCHAR,[0,1,127,128,255,256]] # 256*3=768
		if self.page_size <= 8192:
			tt['binary'] = [BINARY,[0,1,127,128]]
			tt['char']   = [CHAR,[0,1,127,128]] 
			tt['varbinary'] = [VARBINARY,[0,1,127,128]]
		for t in tt:
			tab = TABLE(self.get_table_name(t))
			for m in tt[t][1]:
				c = tt[t][0](f'c{m}',m)
				cn = tt[t][0](f'cn{m}',m)
				cd0 = tt[t][0](f'cd0{m}',m)
				cd0.default = "''"
				cd1 = tt[t][0](f'cd1{m}',m)
				cd1.default = repr('A'*m)
				cn.nullable = False
				tab.add_column(c,cn,cd0,cd1)
			table.append(tab)
		# VARCHAR 65532 # 65535 - 2(varsize) - 1(nullbitmask)
		tab = TABLE(self.get_table_name('varchar_65532'))
		tab.charset = 'ascii'
		c = VARCHAR('c',65532)
		c.charset = 'ascii'
		tab.add_column(c)
		table.append(tab)
		# VARBINARY
		tab = TABLE(self.get_table_name('varbinary_65532'))
		c = VARBINARY('c',65532)
		tab.add_column(c)
		table.append(tab)

		# text,blob
		tt = {
			'tinytext':TINYTEXT,'mediumtext':MEDIUMTEXT,'text':TEXT,'longtext':LONGTEXT,
			'tinyblob':TINYBLOB,'mediumblob':MEDIUMBLOB,'blob':BLOB,'longblob':LONGBLOB,
		}
		for t in tt:
			tab = TABLE(self.get_table_name(t))
			c = tt[t]('c')
			cn = tt[t]('cn')
			cn.nullable = False
			tab.add_column(c,cn)
			table.append(tab)

		return table

	def rbase_enum_set(self):
		table = TABLE(self.get_table_name('enum_set'))
		c1 = INT('c1')
		table.add_column(c1)
		table.add_column(
			ENUM('e1', ('a',)), 
			ENUM('e3', ('a', 'b', 'c')), 
			ENUM('e300', tuple(f'e{i}' for i in range(300))),
			SET('s1', ('x',)),
			SET('s3', ('x', 'y', 'z')),
			SET('s9', tuple(chr(65 + i) for i in range(9))),
			SET('s64', tuple(f'v{i}' for i in range(64))),
		)
		table.comment = 'enum and set'
		return [table]

	def rbase_datetime(self):
		# explicit_defaults_for_timestamp = off (5.7)
		edft = not self._check_version('8.0.0')
		table = []
		fsp = 6 if self._check_version('5.6.6') else -1 # 精度
		tt = {
				'year':[YEAR,-1],
				'date':[DATE,-1],
				'time':[TIME,max(-1,fsp)],
				'datetime':[DATETIME,max(-1,fsp)],
				'timestamp':[TIMESTAMP,max(-1,fsp)],
			}
		for t in tt:
			tab = TABLE(self.get_table_name(f'{t}'))
			c = tt[t][0](f'c')
			cn = tt[t][0](f'cn')
			cn.nullable = False
			if edft and t == 'timestamp':
				cn.default = 'CURRENT_TIMESTAMP'
			tab.add_column(c,cn)
			if tt[t][1] >= 0: # 如果支持精度的话,都来一遍
				for f in range(tt[t][1]+1):
					a = tt[t][0](f'c{f}',f)
					an = tt[t][0](f'cn{f}',f)
					an.nullable = False
					if edft and t == 'timestamp':
						an.default = f'CURRENT_TIMESTAMP({f})'
					tab.add_column(a,an)
			table.append(tab)
		return table

	# 空间坐标(srid在special里面的)
	def rbase_geometry(self):
		table = TABLE(self.get_table_name(f'geometry'))
		if not self._check_version('5.7.5'):
			return []
		tt = {
			'geometry':GEOMETRY,'point':POINT,'linestring':LINESTRING,'polygon':POLYGON,
			'geometrycollection':GEOMETRYCOLLECTION,'multipoint':MULTIPOINT,
			'multilinestring':MULTILINESTRING,
			'multipolygon':MULTIPOLYGON,
			}
		for t in tt:
			c = tt[t](f'c_{t}')
			cn = tt[t](f'cn_{t}')
			cn.nullable = False
			table.add_column(c,cn)
		return [table]

	# json
	def rbase_json(self):
		table = TABLE(self.get_table_name(f'json'))
		if not self._check_version('5.7.8'):
			return []
		c = JSON('c')
		cn = JSON('cn')
		cn.nullable = False
		if not self._check_version('8.0.0'):
			c.maxdepth = 99
			cn.maxdepth = 99
		table.add_column(c,cn)
		return [table]

	# vector
	def rbase_vector(self):
		table = TABLE(self.get_table_name(f'vector'))
		if not self._check_version('9.0.0'):
			return []
		c = VECTOR(f'c')
		cn = VECTOR(f'cn')
		cn.nullable = False
		table.add_column(c,cn)
		for m in [7,31,1023,1024,2000,2048,16382,16383]:
			c = VECTOR(f'c{m}',m)
			cn = VECTOR(f'cn{m}',m)
			cn.nullable = False
			table.add_column(c,cn)
		return [table]

	# 非数值类型的默认值(含表达式)
	def rbase_default(self):
		table = []
		# DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
		tt = {'timestamp':TIMESTAMP}
		if self._check_version('5.6.5'):
			tt['datetime'] = DATETIME
		for t in tt:
			tab = TABLE(self.get_table_name(f'default_{t}'))
			cd = tt[t]('cd')
			cd.default = 'CURRENT_TIMESTAMP'
			cdo = tt[t]('cdo')
			cdo.default = 'CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP'
			if self._check_version('5.6.5'):
				tab.add_column(cd,cdo)
			else: # 5.6.5之前一张表就一个time default
				tab2 = TABLE(self.get_table_name(f'default_t_{t}'))
				tab.add_column(cd)
				tab2.add_column(cdo)
				table.append(tab2)
			table.append(tab)

		# 表达式
		if self._check_version('8.0.13'):
			tab = TABLE(self.get_table_name(f'default_exp'))
			cf = FLOAT('cf')
			cf.default = '(RAND() * RAND())'
			cb = BINARY('cb',16)
			cb.default = '(UUID_TO_BIN(UUID()))'
			cd = DATE('cd')
			cd.default = '(CURRENT_DATE + INTERVAL 1 YEAR)'
			cp = POINT('cp')
			cp.default = '(Point(0,0))'
			cj = JSON('cj')
			cj.default = '(JSON_ARRAY())'
			tab.add_column(cf,cb,cd,cp,cj)
			table.append(tab)

		return table

	# 字符集 测试(先查询数据库支持的字符集)
	def rcharset(self):
		table = []
		for (charset,) in self._run_sql('select CHARACTER_SET_NAME from information_schema.character_sets'):
			tab = TABLE(self.get_name(f'charset_{charset}'))
			tab.charset = charset
			c = VARCHAR('c',20)
			c.charset = charset
			cn = VARCHAR('cn',20)
			cn.charset = charset
			cn.nullable = False
			tab.add_column(c,cn)
			table.append(tab)
		return self._run(table)

	# 压缩表测试(zlib,lz4)
	def rcompression(self):
		# 版本检查
		if not self._check_version('5.7.8'):
			return None
		# 文件系统检查(要求支持打孔): 略
		# os PAGE_SIZE检查(要求 PAGE_SIZE * 2 <= innodb_page_size  不然打不了孔,压了个寂寞...)
		# 我们都不检查了, 直接当作xfs+4k来
		if self.page_size < 8192: # 
			self.log.info(f'{self.page_size} is not support compression(Punch hole)')
			return None
		table = []
		for compression in ['zlib','lz4','none']:
			tab = TABLE(self.get_name(f"compress_{compression}"))
			tab.attr.append(f"compression='{compression}'")
			c1 = INT('c1')
			c2 = VARCHAR('c2',20)
			tab.add_column(c1,c2)
			table.append(tab)
		return self._run(table)

	# 加密表测试(先检查是否有加密功能)
	def rencryption(self):
		if not self._check_version('5.7.11'): # 版本检查
			return None
		if len(self._run_sql("show variables like 'keyring_file_data'")) != 1: # 参数检查
			return None
		tab = TABLE(self.get_name(f"encryption_keyring"))
		tab.attr.append(f"encryption='Y'")
		c1 = INT('c1')
		c2 = VARCHAR('c2',20)
		tab.add_column(c1,c2)
		return self._run([tab])

	def rrowformat(self):
		table = []
		if not self._check_version('5.0.3'):
			return None
		cid = INT('id')
		c1 = CHAR('c1',255)
		c2 = VARCHAR('c2',255)
		tab = TABLE(self.get_name(f"redundant"))
		tab.row_format='redundant'
		tab.add_column(cid,c1,c2)
		table.append(tab)

		if self._check_version('8.0.0'):
			innodb_file_format = 'Barracuda'
		elif self._check_version('5.5.0'):
			innodb_file_format = self._run_sql('select @@innodb_file_format')[0][0]
		else:
			innodb_file_format = 'Antelope'
		
		tab = TABLE(self.get_name(f"compact_{innodb_file_format.lower()}"))
		tab.row_format='compact'
		tab.add_column(cid,c1,c2)
		table.append(tab)

		if self._check_version('5.5.0'):
			tab = TABLE(self.get_name(f"dynamic"))
			tab.row_format='dynamic'
			tab.add_column(cid,c1,c2)
			table.append(tab)

			# compressed (如果参数不满足要求,frm里面记录的就会欺骗我们的ibd2sql)
			if str(self._run_sql('select @@innodb_file_per_table')[0][0]) == '1' and innodb_file_format == 'Barracuda' and self.page_size in [8192,16384]:
				tab = TABLE(self.get_name(f"compressed"))
				tab.row_format='compressed'
				tab.add_column(cid,c1,c2)
				table.append(tab)
				page_size_compressed_dict = {4096:[],8192:[2,4,8],16384:[2,4,8,16],32768:[],65536:[]}
				# 测试key_block_size(与innodb_page_size无关)
				if self._check_version('5.6.3'):
					for k in page_size_compressed_dict[self.page_size]:
						tab = TABLE(self.get_name(f"compressed_{k}k"))
						tab.row_format='compressed'
						tab.add_column(cid,c1,c2)
						tab.attr = [f'KEY_BLOCK_SIZE={k}']
						table.append(tab)

		return self._run(table)
				
		

	# 分区表通用表
	def _getpartitiontable(self,name):
		tab = TABLE(self.get_name(f"partition_{name}"))
		cid = INT('id')
		cid.signed = False
		cid.nullable = False
		#cid.get_random = cid.get_seq
		#cid.minvalue = 1
		cc = VARCHAR('c',10)
		cc.nullable = False
		tab.add_column(cid,cc)
		tab.keys.append("PRIMARY KEY(id)")
		return tab

	# 分区表测试(分区与子分区,需要判断版本)
	def rpartition(self):
		if not self._check_version('5.1.6'):
			return None
		table = []
		sql = []

		# range
		tab = self._getpartitiontable('range')
		tab.partition += 'PARTITION BY RANGE (id) ('
		tab.partition += 'PARTITION p0 VALUES LESS THAN (10),'
		tab.partition += 'PARTITION p1 VALUES LESS THAN (20),'
		tab.partition += 'PARTITION p2 VALUES LESS THAN MAXVALUE)'
		table.append(tab)
		sql.append(f"insert into {tab.name} values(1, 'a'), (15, 'b'), (25, 'c')")

		# list
		tab = self._getpartitiontable('list')
		tab.partition += 'PARTITION BY LIST (id) ('
		tab.partition += 'PARTITION p0 VALUES IN (0,1,2,3),'
		tab.partition += 'PARTITION p1 VALUES IN (4,5,6,7))'
		table.append(tab)
		sql.append(f"insert into {tab.name} values(1, 'a'), (5, 'b')")

		# hash
		tab = self._getpartitiontable('hash')
		tab.partition += 'PARTITION BY HASH (id) PARTITIONS 4'
		table.append(tab)
		sql.append(f"insert into {tab.name} values(1, 'a'), (2, 'b'), (3, 'c'), (4, 'd')")

		# linear hash
		tab = self._getpartitiontable('linear_hash')
		tab.partition += 'PARTITION BY LINEAR HASH (id) PARTITIONS 4'
		table.append(tab)
		sql.append(f"insert into {tab.name} values(1, 'a'), (2, 'b'), (3, 'c'), (4, 'd')")

		# key
		tab = self._getpartitiontable('key')
		tab.partition += 'PARTITION BY KEY (id) PARTITIONS 4'
		table.append(tab)
		sql.append(f"insert into {tab.name} values(1, 'a'), (2, 'b'), (3, 'c'), (4, 'd')")

		# linear key
		tab = self._getpartitiontable('linear_key')
		tab.partition += 'PARTITION BY LINEAR KEY (id) PARTITIONS 4'
		table.append(tab)
		sql.append(f"insert into {tab.name} values(1, 'a'), (2, 'b'), (3, 'c'), (4, 'd')")

		# sp (range+hash) (8.0.19(不含)之前sdi无子分区信息)
		if self._check_version('8.0.19') or (not self._check_version('8.0.0')):
			tab = self._getpartitiontable('sp_rh')
			tab.partition += 'PARTITION BY RANGE (id) SUBPARTITION BY HASH (id) SUBPARTITIONS 2 ('
			tab.partition += 'PARTITION p0 VALUES LESS THAN (10), '
			tab.partition += 'PARTITION p1 VALUES LESS THAN (20), '
			tab.partition += 'PARTITION p2 VALUES LESS THAN MAXVALUE)'
			table.append(tab)
			sql.append(f"insert into {tab.name} values(1, 'a'), (15, 'b'), (25, 'c')")

		# 5.5 range/list columns
		if self._check_version('5.5.0'):
			# range cloumns
			tab = self._getpartitiontable('range_columns')
			tab.keys = ['PRIMARY KEY(c)']
			tab.partition += "PARTITION BY RANGE COLUMNS (`c`) ("
			tab.partition += "PARTITION p0 VALUES LESS THAN ('m'), "
			tab.partition += "PARTITION p1 VALUES LESS THAN ('z'), "
			tab.partition += "PARTITION p2 VALUES LESS THAN (MAXVALUE))"
			table.append(tab)
			sql.append(f"insert into {tab.name} values(1, 'a'), (2, 'n'), (3, 'zz')")

			# list columns
			tab = self._getpartitiontable('list_columns')
			tab.keys = ['PRIMARY KEY(c)']
			tab.partition += "PARTITION BY LIST COLUMNS (`c`) ("
			tab.partition += "PARTITION p0 VALUES IN ('a','b'), "
			tab.partition += "PARTITION p1 VALUES IN ('c','d'))"
			table.append(tab)
			sql.append(f"insert into {tab.name} values(1, 'a'), (2, 'c')")

			# 日期表达式
			tab = TABLE(self.get_name(f"partition_exp_year"))
			cid = INT('id')
			cdt = DATE('dt')
			ctail = VARCHAR('tail',20)
			cid.nullable = False
			cdt.nullable = False
			tab.add_column(cid,cdt,ctail)
			tab.keys.append('PRIMARY KEY(id,dt)')
			tab.partition += "PARTITION BY RANGE (YEAR(`dt`)) ("
			tab.partition += "PARTITION p2020 VALUES LESS THAN (2021), "
			tab.partition += "PARTITION p2021 VALUES LESS THAN (2022), "
			tab.partition += "PARTITION pmax VALUES LESS THAN MAXVALUE)"
			table.append(tab)
			sql.append(f"insert into {tab.name} values(1,'2020-06-01','tail01'),(2,'2021-06-01','tail02'),(3,'2022-06-01','tail03')")

		# DDL
		self._run_ddl(table)
		# DML
		for x in sql:
			self._run_sql(x)
		self.commit()

	# 约束 (check)
	def rcheck(self):
		if not self._check_version('8.0.16'):
			return None
		table = TABLE(self.get_name(f"check"))
		c1 = INT('c1')
		c2 = INT('c2')
		c3 = INT('c3')
		table.add_column(c1,c2,c3)
		# 借用写keys
		table.keys.append('CHECK (c1 <> c2)')
		table.keys.append('CHECK (c1 > 10)')
		table.keys.append(f'CONSTRAINT testcheck_{table.name}_c2_positive CHECK (c2 > 0)') # 名字要求schema级别唯一
		table.keys.append('CHECK (c3 < 100)')
		table.keys.append(f'CONSTRAINT testcheck_{table.name}_c1_nonzero CHECK (c1 <> 0)')
		table.keys.append('CHECK (c1 > c3)')
		table.keys.append(f'CONSTRAINT testcheck_{table.name}_ck_soft CHECK (c3 > 0) NOT ENFORCED')
		self._run_ddl([table])
		self._run_sql(f'INSERT INTO {table.name} VALUES (20, 5, 3);')
		self.commit()


	# 外键 on update cascade
	def rforeign(self):
		if not self._check_version('5.1.0'):
			return None

		# 父表
		parent = TABLE(self.get_name('fk_parent'))
		self.tables_parent.append(parent.name)
		pid = INT('id')
		pid.nullable = False
		puk = INT('uk')
		pc1 = INT('c1')
		pc2 = INT('c2')
		parent.add_column(pid, puk, pc1, pc2)
		parent.keys.append('PRIMARY KEY (id)')
		parent.keys.append('UNIQUE KEY uk_uk (uk)')
		parent.keys.append('UNIQUE KEY uk_c1c2 (c1, c2)')
		self._run_ddl([parent]) # 父表需要先建
		for v in ((1, 10, 100, 1000), (2, 20, 200, 2000), (3, 30, 300, 3000)):
			self._run_sql(f'INSERT INTO {parent.name} VALUES {v}')
		self.commit()

		table = []
		for name, rule in ( # 不支持SET DEFAULT
			('cascade',  'ON DELETE CASCADE  ON UPDATE CASCADE'),
			('setnull',  'ON DELETE SET NULL ON UPDATE SET NULL'),
			('restrict', 'ON DELETE RESTRICT ON UPDATE RESTRICT'),
			('noaction', 'ON DELETE NO ACTION ON UPDATE NO ACTION'),
		):
			tab = TABLE(self.get_name(f'fk_{name}'))
			cid = INT('id'); cid.nullable = False
			cp  = INT('parent_id')
			tab.add_column(cid, cp)
			tab.keys.append('PRIMARY KEY (id)')
			tab.keys.append(f'CONSTRAINT fk_{name} FOREIGN KEY (parent_id) REFERENCES {parent.name} (id) {rule}')
			table.append(tab)

		# 多列外键
		tab = TABLE(self.get_name('fk_multi'))
		cid = INT('id')
		cid.nullable = False
		mc1 = INT('c1')
		mc2 = INT('c2')
		tab.add_column(cid, mc1, mc2)
		tab.keys.append('PRIMARY KEY (id)')
		tab.keys.append(f'CONSTRAINT fk_multi FOREIGN KEY (c1, c2) REFERENCES {parent.name} (c1, c2) ON DELETE CASCADE ON UPDATE CASCADE')
		table.append(tab)

		# 自引用外键
		tab = TABLE(self.get_name('fk_self'))
		sid = INT('id')
		sid.nullable = False
		sp  = INT('parent_id')
		tab.add_column(sid, sp)
		tab.keys.append('PRIMARY KEY (id)')
		tab.keys.append(f'CONSTRAINT fk_self FOREIGN KEY (parent_id) REFERENCES {self.get_name("fk_self")} (id) ON DELETE CASCADE')
		table.append(tab)
		
		self._run_ddl(table)
		for name in ('fk_cascade', 'fk_setnull', 'fk_restrict', 'fk_noaction'):
			for i in (1, 2, 3):
				self._run_sql(f'INSERT INTO {self.get_name(name)} VALUES ({i}, {i})')
		for i in (1, 2, 3):
			self._run_sql(f'INSERT INTO {self.get_name("fk_multi")} VALUES ({i}, {i*100}, {i*1000})')
		self._run_sql(f'INSERT INTO {self.get_name("fk_self")} VALUES (1, NULL), (2, 1), (3, 1)')
		self.commit()

		# 外键删除是有顺序的, 所以我们需要重新理一下
		self.tables = self.tables[:-7]
		for name in ('fk_cascade', 'fk_setnull', 'fk_restrict', 'fk_noaction','fk_multi','fk_self','fk_parent'):
			self.tables.append(self.get_name(name))

	# visible(column+index)
	def rvisible(self):
		table = []
		# 不可见列
		if self._check_version('8.0.23'):
			tab = TABLE(self.get_name('invisible'))
			cid = INT('id')
			cv1 = INT('c_vis')
			ci1 = INT('c_inv')
			ci1.visible = False
			cv2 = VARCHAR('c_vis2', 20)
			ci2 = VARCHAR('c_inv2', 20)
			ci2.visible = False
			tab.add_column(cid, cv1, ci1, cv2, ci2)
			table.append(tab)

		# 不可见索引
		if self._check_version('8.0.0'):
			tab = TABLE(self.get_name('invisible_idx'))
			c1 = INT('c1')
			c2 = INT('c2')
			tab.add_column(c1, c2)
			tab.keys.append('KEY (c1)')
			tab.keys.append('KEY (c2) INVISIBLE')
			table.append(tab)

		self._run(table)

	# 索引(PK,UK,KEY,前缀,复合,空间坐标,)
	def rkey(self):
		table = TABLE(self.get_name(f"key"))
		cid = INT('id')
		cid.nullable = False
		c1 = INT('c1')
		c2 = VARCHAR('c2',20)
		c3 = VARCHAR('c3',20)
		c4 = VARCHAR('c4',20)
		table.keys.append('PRIMARY KEY(id)')
		table.keys.append('UNIQUE KEY(c1)')
		table.keys.append('KEY(c2)')
		if self._check_version('5.5.3'):
			table.keys.append("KEY(c2) comment 'test index comment'")
		table.keys.append('KEY(c3(10))')
		table.keys.append('KEY(c2,c3)')
		table.keys.append('KEY(c2,c3(10))')
		table.keys.append('KEY(c2(10),c3)')
		table.keys.append('KEY(c2(10),c3(10))')
		table.add_column(cid,c1,c2,c3,c4)
		if self._check_version('5.7.5'):
			c5 = POINT('c5')
			c5.nullable = False
			table.keys.append('SPATIAL KEY(c5)')
			table.add_column(c5)
		if self._check_version('5.6.4'):
			c6 = TEXT('c6')
			table.keys.append('FULLTEXT KEY(c6)')
			table.add_column(c6)
		return self._run2([table])

	# 生成列(virtual/stored)
	def rgenerated(self):
		if not self._check_version('5.7.6'):
			return None
		table = TABLE(self.get_name(f"generated"))
		c1 = TINYINT('c1')
		c2 = INT('c2')
		c3 = INT('c3')
		c4 = INT('c4')
		c2.generated = f"GENERATED ALWAYS AS ((c1 + 1)) STORED"
		c3.generated = f"GENERATED ALWAYS AS ((c1 + 2)) VIRTUAL"
		c4.generated = f"GENERATED ALWAYS AS ((c1 + c2)) VIRTUAL"
		table.add_column(c1,c2,c3,c4)
		return self._run([table])

	# instant(8.0.12,8.0.29,9.x)
	def rinstant(self):
		if not self._check_version('8.0.12'):
			return None
		table = TABLE(self.get_name(f"instant"))
		cid = INT('id')
		table.add_column(cid)
		self._run([table])
		self._run_sql(f'alter table {table.name} add column c1 varchar(20),ALGORITHM=INSTANT')
		self._run_sql(f"insert into {table.name}(c1) values('c1')")
		if self._check_version('8.0.29'):
			self._run_sql(f'alter table {table.name} add column c2 int,ALGORITHM=INSTANT')
			self._run_sql(f'insert into {table.name}(c2) values(2)')
			self._run_sql(f"alter table {table.name} add column c3 varchar(20) default 'abc',ALGORITHM=INSTANT")
			self._run_sql(f"insert into {table.name}(c3) values('c3')")
			self._run_sql(f'alter table {table.name} add column c4 int after c1,ALGORITHM=INSTANT')
			self._run_sql(f'insert into {table.name}(c4) values(4)')
			self._run_sql(f'alter table {table.name} drop column c2 ')
		if self._check_version('9.1.0'): # 超过64的instant
			for x in range(10,100):
				self._run_sql(f'alter table {table.name} add column c{x} int,ALGORITHM=INSTANT')
				self._run_sql(f'insert into {table.name}(c{x}) values({x})')
		self.commit()

	# 溢出页(其实前面已经包含了的)
	def roverflow(self):
		table = TABLE(self.get_name(f"overflow"))
		c1 = INT('c1')
		c2 = TEXT('c2')
		table.add_column(c1,c2)
		self._run_ddl([table])
		for size in (100, 8000, 8192, 8193, 20000, 60000):
			self._run_sql(f"insert into {table.name} values({size},repeat('x',{size}))")
		self.commit()

	# 特例:(调用具体实现)
	def rsp(self):
		self.rsp_lz4200()
		self.rsp_c100()
		self.rsp_50comment()
		self.rsp_srid()
		self.rsp_char1()
		self.rsp_year0()
		self.rsp_date0()
		self.rsp_timeneg()
		self.rsp_autoinc()
		self.rsp_full()
		self.rsp_key64()
		self.rsp_key_c16()
		self.rsp_column_1017()
		self.rsp_decimal_0s()
		self.rsp_mix()
		self.rsp_latin1_comment()

	# lz4对于repeat('x',200)这种重复的
	def rsp_lz4200(self):
		if not self._check_version('5.7.8'):
			return None
		if self.page_size < 8192:
			return None
		table = TABLE(self.get_name(f"lz4200"))
		c1 = INT('c1')
		c2 = VARCHAR('c2',300)
		table.add_column(c1,c2)
		table.attr.append(f"compression='lz4'")
		self._run_ddl([table])
		for x in (1,100,200):
			self._run_sql(f"insert into {table.name} values({x},repeat('x',{x}))")
		self.commit()

	# 列很多的表
	def rsp_c100(self):
		table = []
		for cols in (10,19,20,38,39,57,58,100):
			tab = TABLE(self.get_name(f"c100_{cols}"))
			for x in range(cols):
				nlen = (1, 2, 10, 20)[x % 4] # 字段名字来个随机吧
				c = INT(f'c{x}_{"x"*nlen}') if x%2 else VARCHAR(f'c{x}_{"x"*nlen}',2)
				c.comment = 'test comment'
				tab.add_column(c)
			table.append(tab)
		return self._run(table)

	# 5.0的comment多了信息,但我们所有版本都要测试comment
	def rsp_50comment(self):
		if self._check_version('5.1.0'):
			return None

		table = TABLE(self.get_name(f"rsp_50comment"))
		c1 = INT('c1')
		c1.comment = 'test comment c1 int'
		c2 = VARCHAR('c2',20)
		c2.comment = 'test comment c1 varchar(20)'
		table.add_column(c1,c2)
		table.comment = 'table comment'
		return self._run([table])

	# 多种srid
	def rsp_srid(self):
		if not self._check_version('8.0.3'):
			return None

		table = []
		for srid in (0, 4326, 3857): # 我们就测这几个就够了
			tab = TABLE(self.get_name(f'srid_{srid}'))
			p = POINT('p')
			p.srid = srid
			g = GEOMETRY('g')
			g.srid = srid
			tab.add_column(p, g)
			table.append(tab)

		return self._run(table)

	# char不记录长度的场景(就是单字节字符集和ucs2,utf32)
	def rsp_char1(self): # 我们主要测试latin1和ucs2,utf32
		table = TABLE(self.get_name(f'char1'))
		cid = INT('id')
		c1 = VARCHAR('c1',20)
		c2 = CHAR('c2_latin1',20)
		c2.charset = 'latin1'
		c3 = CHAR('c3_ucs2',20)
		c3.charset = 'ucs2'
		c5 = VARCHAR('c5',20)
		table.add_column(cid,c1,c2,c3,c5)
		if self._check_version('5.5.3'): # 引入utf16 utf16le utf32 utf8mb4
			c4 = CHAR('c4_utf32',20)
			c4.charset = 'utf32'
			table.add_column(c4)
		return self._run([table])

	# year 0
	def rsp_year0(self):
		table = TABLE(self.get_name(f'year0'))
		c1 = INT('c1')
		c2 = YEAR('c2')
		table.add_column(c1,c2)
		self._run([table])
		self._run_sql(f'insert into {table.name} values(1,0)')
		self.commit()

	# date 0
	def rsp_date0(self):
		table = TABLE(self.get_name(f'date0'))
		c1 = INT('c1')
		c2 = DATE('c2')
		table.add_column(c1,c2)
		self._run([table])
		self._run_sql('set @old_sql_mode=@@sql_mode')
		self._run_sql("set @@sql_mode=''")
		self._run_sql(f"insert into {table.name} values(1,'0000-00-00')")
		self._run_sql('set @@sql_mode=@old_sql_mode')
		#print(self._run_sql('select @@sql_mode'))
		self.commit()

	# 负数的time
	def rsp_timeneg(self):
		table = TABLE(self.get_name(f'timeneg'))
		c1 = INT('c1')
		c2 = TIME('c2')
		table.add_column(c1,c2)
		self._run([table])
		self._run_sql(f"insert into {table.name} values(1,'-01:01:01')")
		self.commit()

	# 自增
	def rsp_autoinc(self):
		table = []

		tab = TABLE(self.get_name('autoinc_pk'))
		cid = INT('id'); cid.nullable = False; cid.auto_increment = True
		cname = VARCHAR('name',20)
		tab.add_column(cid,cname)
		tab.keys.append('PRIMARY KEY(id)')
		table.append(tab)

		tab = TABLE(self.get_name('autoinc_uk'))
		tab.add_column(cid,cname)
		tab.keys.append('UNIQUE KEY(id)')
		table.append(tab)

		tab = TABLE(self.get_name('autoinc_k'))
		tab.add_column(cid,cname)
		tab.keys.append('KEY(id)')
		table.append(tab)

		tab = TABLE(self.get_name('autoinc_mk'))
		tab.add_column(cid,cname)
		tab.keys.append('KEY(id,name)')
		table.append(tab)

		self._run(table)

	# 全类型一块测试
	def rsp_full(self):
		tab = TABLE(self.get_name('full'))
		cols = [ # 都有的类型
			TINYINT('c_tiny'), TINYINT('c_tiny_u'),
			SMALLINT('c_small'), SMALLINT('c_small_u'),
			MEDIUMINT('c_medium'), MEDIUMINT('c_medium_u'),
			INT('c_int'), INT('c_int_u'),
			BIGINT('c_big'), BIGINT('c_big_u'),
			FLOAT('c_float'), DOUBLE('c_double'),
			DECIMAL('c_dec_1_0', (1, 0)),
			DECIMAL('c_dec_10_2', (10, 2)),
			DECIMAL('c_dec_65_30', (65, 30)),
			CHAR('c_char', 5), VARCHAR('c_vchar', 50),
			BINARY('c_bin', 4), VARBINARY('c_vbin', 20),
			TINYTEXT('c_tinytext'), TEXT('c_text'),
			MEDIUMTEXT('c_mediumtext'), LONGTEXT('c_longtext'),
			TINYBLOB('c_tinyblob'), BLOB('c_blob'),
			MEDIUMBLOB('c_mediumblob'), LONGBLOB('c_longblob'),
			ENUM('c_enum', ('a', 'b', 'c')),
			SET('c_set', ('x', 'y', 'z')),
			BIT('c_bit1', 1),
			BIT('c_bit8', 8),
			BIT('c_bit24', 24),
			BIT('c_bit64', 64),
			DATE('c_date'), TIME('c_time'), DATETIME('c_dt'),
			TIMESTAMP('c_ts'), YEAR('c_year'),
		]

		# usigned的设置下符号
		for name in ('c_tiny_u', 'c_small_u', 'c_medium_u', 'c_int_u', 'c_big_u'):
			next(c for c in cols if c.name == name).signed = False

		if self._check_version('5.6.4'):
			cols += [
				TIME('c_time6', 6),
				DATETIME('c_dt6', 6),
				TIMESTAMP('c_ts6', 6),
			]

		if self._check_version('5.6.6'):
			cols.append(TIMESTAMP('c_ts_null'))

		if self._check_version('5.7.5'):
			cols += [
				GEOMETRY('c_geom'),
				POINT('c_point'),
				LINESTRING('c_linestring'),
				POLYGON('c_polygon'),
				MULTIPOINT('c_multipoint'),
				MULTILINESTRING('c_multilinestring'),
				MULTIPOLYGON('c_multipolygon'),
				GEOMETRYCOLLECTION('c_geomcollection'),
			]

		if self._check_version('5.7.8'):
			if self._check_version('8.0.0'):
				cols.append(JSON('c_json'))
			else:
				cj = JSON('c_json')
				cj.maxdepth = 99
				cols.append(cj)

		if self._check_version('9.1.0'):
			cols.append(VECTOR('c_vector', 8))

		tab.add_column(*cols)
		tab.comment = 'all types'
		return self._run2([tab])

	# 测试一个表64个索引
	def rsp_key64(self):
		tab = TABLE(self.get_name('key64'))
		c1 = INT('c1')
		c2 = VARCHAR('c2',10)
		c3 = CHAR('c3',10)
		c4 = VARCHAR('c4',20)
		tab.add_column(c1,c2,c3,c4)
		for i in range(64):
			tab.keys.append(f'KEY(c2,c3,c4)')
		tab.comment = 'key 64'
		return self._run([tab])

	# 测试索引16个字段
	def rsp_key_c16(self):
		tab = TABLE(self.get_name('key_c16'))
		for i in range(18):
			c = INT(f'c{i}')
			tab.add_column(c)
		tab.keys.append(f"KEY({','.join([ 'c'+str(i) for i in range(16) ])})")
		tab.comment = 'key column 16'
		return self._run([tab])

	# 测试字段数量1017
	def rsp_column_1017(self):
		if not self._check_version('8.0.0'): # frm有大小限制
			return None
		tab = TABLE(self.get_name('column_1017'))
		for i in range(1017):
			c = TINYINT(f'c{i}')
			c.nullable = False
			c.comment = f'col {i} {pow(i,100)}'
			tab.add_column(c)
		for i in range(63):
			tab.keys.append(f'KEY(c2,c3,c4)')
		tab.keys.append(f"KEY({','.join([ 'c'+str(i) for i in range(16) ])})")
		tab.comment = 'column 1017'
		return self._run2([tab])

	# 5.7升到8.x (sdi起始位置不固定), 不好模拟, 跳过
	

	# decimal中存在 1.02 能否正常解析
	def rsp_decimal_0s(self):
		tab = TABLE(self.get_name('decimal_0s'))
		c1 = INT('c1')
		c2 = DECIMAL('c2',(20,10))
		tab.add_column(c1,c2)
		self._run([tab])
		self._run_sql(f"insert into {tab.name} values(1,0.01)")
		self._run_sql(f"insert into {tab.name} values(2,1230.0456)")
		self._run_sql(f"insert into {tab.name} values(3,120.0261450)")
		self._run_sql(f"insert into {tab.name} values(4,120.2614500)")
		self.commit()

	# 一些特例混合一下(懒得单独写了)
	def rsp_mix(self):
		if not self._check_version('5.7.8'):
			return None

		tab = TABLE(self.get_name('mix'))
		cid = INT('id'); cid.signed = False; cid.nullable = False
		cuk = VARCHAR('uk', 64); cuk.nullable = False
		cpad = VARCHAR('pad', 180)
		ce  = ENUM('e', ('a', 'b', 'c'))
		ct  = TIME('t')
		cj  = JSON('j')
		cg  = POINT('g')
		cg.srid = None # 不显示指定srid
		tab.add_column(cid, cuk, cpad, ce, ct, cj, cg)
		tab.keys.append('PRIMARY KEY(id,uk)')
		self._run_ddl([tab])

		for base in range(0, 1000, 100):
			rows = [f"({i},'u{i:06d}',repeat(char({97 + i % 26}),180),'a','{i % 24:02d}:00:00',null,null)" for i in range(base, base + 100)]
			self._run_sql(f"insert into {tab.name} values {','.join(rows)}")

		self._run_sql(f"""insert into {tab.name} values(2001,'u002001',null,'c','-838:59:59',json_object('k',repeat('A',70000),'n',-1,'u',cast(65535 as unsigned)),ST_GeomFromText('POINT(39.9 116.4)',4326)), (2003,'u002003',null,'a','100:00:00','{{"k":"v"}}',ST_GeomFromText('POINT(1 2)')), (2004,'u002004',null,null,null,null,ST_GeomFromText('POINT(0 0)',3857))""")

		self._run_sql('set @old_sql_mode=@@sql_mode')
		self._run_sql("set @@sql_mode=''")
		self._run_sql(f"""insert into {tab.name} values(2002,'u002002',null,'','-100:00:00',json_array(1.5,true,null),ST_GeomFromText('POINT(40.7 -73.9)',4326))""")
		self._run_sql('set @@sql_mode=@old_sql_mode')
		self.commit()
		
	# 当character_set_client为latin1,但comment,enum/set,default为中文
	def rsp_latin1_comment(self):
		tab = TABLE(self.get_name('latin1_comment'))
		c1 = INT('c1')
		c2 = VARCHAR('c2',20)
		c2.comment = '测试字段'
		c3 = ENUM('c3', ('测试字段', '测试', '字段'))
		c4 = SET('c4', ('测试字段', '测试', '字段'))
		c5 = VARCHAR('c5',20)
		c5.default = repr('测试字段')
		tab.comment = '测试字段'
		tab.charset = 'utf8'
		tab.add_column(c1,c2,c3,c4,c5)
		if self._check_version('5.5.3'):
			tab.keys = ["KEY(c2) comment '测试字段' "]
		self._run_sql('set @old_character_set_client=@@character_set_client')
		self._run_sql("set @@character_set_client='latin1'")
		self._run([tab])
		self._run_sql('set @@character_set_client=@old_character_set_client')


# 自检
if __name__ == '__main__':
	import minipymysql2 as minipymysql 
	import sys
	conn = minipymysql.connect(
		host='192.168.101.21',
		port=8037,
		user='root',
		password='123456',
	)
	m = MMDATA(conn,'db20261127',sys.stdout)
	m.run()
	#m.clean()
