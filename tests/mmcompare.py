#!/usr/bin/env python
# writen by ddcw
# mini mysql data and type compare
# 比较表结构和数据是否一致. 以src为主, 若dst不存在则返回不存在,若dst不一致
# 结构: 比较各表/字段属性 {'ddl':True,'percent':100,'result':{'name_src':xx,name_dst,engine:xx,...},columns:['name':,]} # 一致与不一致的均显示 (一致与不一致均显示,)
# 数据: 拉取所有行数据到客户端,进行md5计算整行数据(不考虑索引)与nullmask 进行比较(仅返回不一致的行,若有pk,uk,则只显示pk/uk)
# 不检查conn的连接性, 相信使用者  {'dml':True,'percent':100,'result':[]}

import hashlib
import struct

class COMPARE(object):
	def __init__(self,conn_src,conn_dst,schema_src,schema_dst):
		self.keeprow = True # 是否显示不一致的数据
		self.conn_src = conn_src
		self.conn_dst = conn_dst
		self.schema_src = schema_src
		self.schema_dst = schema_dst
		self.version_src = self._run_sql(conn_src,"select @@version")[0][0]
		self.version_dst = self._run_sql(conn_dst,"select @@version")[0][0]

	@staticmethod
	def _compare_mysql_version(v1,v2): # 比较mysql的版本 0:一样大, 1:第一个大 2:第二个大 3:无法比较(可能不合法)
		v1f = v1.split('-')[0].split('.')[:3]
		v2f = v2.split('-')[0].split('.')[:3]
		if v1f == v2f:
			return 0
		elif len(v1f) != len(v2f):
			return 3
		elif int(''.join([ str(v).zfill(4) for v in v1f ])) > int(''.join([ str(v).zfill(4) for v in v2f ])):
			return 1
		else:
			return 2

	# 比较两个库下面的表是否一致(调用compare_table)
	def compare_db(self)->list:
		tables = self._run_sql(self.conn_src,f"SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA='{self.schema_src}' ORDER BY TABLE_NAME")
		tables = [ x[0] for x in tables ]
		return [ self.compare_table(table) for table in tables ]
		

	# 比较两个表是否一致(调用_compare_table_ddl和_compare_table_dml)
	def compare_table(self,tablename)->dict:
		"""
		比较表的结构和数据是否一致, 返回完整的ddl属性和不一致的表的数据行
		{ddl_status:True, dml_status:False, ddl:{}, dml:{}}
		"""
		if not self._check_table(tablename):
			#print(f'TABLE:',tablename,'不存在或者字段不一致')
			return {'ddl_status':False,'dml_status':False,'ddl':{},'dml':{},'name':tablename} # 没有详情,且不一致就说明不存在
		ddl = self._compare_table_ddl(tablename)
		dml = self._compare_table_dml(tablename=tablename,keeprow=self.keeprow)
	#	if not ddl['status']:
	#		#print('DDL:',tablename)
	#		for k in ('table','column','index','constraints','partition'):
	#			if not ddl.get(k+'_status', True):
	#				print('\t', k)
	#	if not dml['status']:
	#		print('DML:',tablename)
		return {'ddl_status':ddl['status'],'ddl':ddl,'dml_status':dml['status'],'dml':dml,'name':tablename}

	def _compare_table_dml(self,tablename,keeprow=False): 
		"""
		虽然名字是叫:比较两个表的数据是否一致, 
		但实际上是看src存在的数据,dst是否存在; dst存在的数据,src是否存在
		所以返回结构就是: {'status':True,'src':[],'dst':[]}
		"""
		table_src = tablename
		table_dst = tablename # 表名要求一样
		src_row = self._run_sql_with_hash(self.conn_src,f"select * from {self.schema_src}.{table_src}",keeprow)
		dst_row = self._run_sql_with_hash(self.conn_dst,f"select * from {self.schema_dst}.{table_dst}",keeprow)
		src,dst = [],[]
		for k in set(src_row)|set(dst_row):
			nsrc = src_row[k][0] if k in src_row else 0 
			ndst = dst_row[k][0] if k in dst_row else 0
			if nsrc > ndst:
				src.append([nsrc - ndst, src_row[k][1]])
			elif ndst > nsrc:
				dst.append([ndst - nsrc, dst_row[k][1]])
		status = False if (len(src)+len(dst)) != 0 else True
		return {'status':status,'src':src,'dst':dst}

	def _check_table(self,tablename): # 检查表是否存在,字段是否一样
		c1 = self._run_sql(self.conn_src,f"SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='{self.schema_src}' AND TABLE_NAME='{tablename}' ORDER BY ORDINAL_POSITION")
		c2 = self._run_sql(self.conn_dst,f"SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='{self.schema_dst}' AND TABLE_NAME='{tablename}' ORDER BY ORDINAL_POSITION")
		return True if c1 == c2 and len(c1)>0 else False

	def _compare_table_ddl(self,tablename):
		"""
		表属性: information_schema.tables (comment属性需要去掉 InnoDB free: %lu kB)
		字段属性:information_schema.columns(按照COLUMN_NAME来), 5.0的该表无DATETIME_PRECISION,GENERATION_EXPRESSION,SRS_ID
		注意: 某些显示设置的默认属性是会记录的, 但不显示设置,则不会记录. 
			也就出现了实际上相同,但系统表记录有差异的情况. 
			比如: 
				create table db1.t20261126_01(id int)ROW_FORMAT=DYNAMIC;
				create table db2.t20261126_01 select * from t20261126_01;
				这两个表校验出来是不一致的!!! (所以本次比较还是比较严格的)
		"""
		table_src = tablename
		table_dst = tablename # 不支持异构表的比较,表名都不一样,还比个啥...
		status = True # 表是否一致(有一个不满足,就不一致)
		#if not self._check_table(table_src): # 表不存在就没必要比较了 (现在不需要了,外层已经跑过了)
		#	return {'status':False}
		table_status,table_attr = self._compare_table_ddl_table(table_src,table_dst)
		column_status,column_attr = self._compare_table_ddl_column(table_src,table_dst)
		index_status,index_attr = self._compare_table_ddl_index(table_src,table_dst)
		constraints_status,constraints_attr = self._compare_table_ddl_constraints(table_src,table_dst)
		partition_status,partition_attr = self._compare_table_ddl_partition(table_src,table_dst)
		status = True if table_status and column_status and index_status and constraints_status and partition_status else False
		rst = {'status':status,
			'table':table_attr,'table_status':table_status,
			'column':column_attr,'column_status':column_status,
			'index':index_attr,'index_status':index_status,
			'constraints':constraints_attr,'constraints_status':constraints_status,
			'partition':partition_attr,'partition_status':partition_status,
		}
		return rst

	def _compare_table_ddl_table(self,table_src,table_dst):
		# 表属性
		tbl_attr = {}
		table_status = True
		#colname = ['TABLE_NAME','TABLE_TYPE','ENGINE','VERSION','ROW_FORMAT','TABLE_COLLATION','CREATE_OPTIONS','TABLE_COMMENT']
		colname = ['TABLE_NAME','TABLE_TYPE','ENGINE','VERSION','ROW_FORMAT','TABLE_COLLATION','TABLE_COMMENT'] # 我们不考虑CREATE_OPTIONS,因为它不影响表结构和数据(影响的是存储层)
		tbl_src_attr = dict(zip(colname,self._run_sql(self.conn_src,f"SELECT  {','.join([ cname for cname in colname ])} FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA='{self.schema_src}' AND TABLE_NAME='{table_src}'")[0]))
		tbl_dst_attr = dict(zip(colname,self._run_sql(self.conn_dst,f"SELECT  {','.join([ cname for cname in colname ])} FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA='{self.schema_dst}' AND TABLE_NAME='{table_dst}'")[0]))
		for cname in colname:
			c1 = tbl_src_attr[cname]
			c2 = tbl_dst_attr[cname]
			if cname == "TABLE_COMMENT": # 兼容5.0
				c3 = True if c1 == c2 or c1.split('; InnoDB free:')[0] == c2.split('; InnoDB free:')[0] else False
			else:
				c3 = True if c1 == c2 else False
			if not c3:
				table_status = False
			tbl_attr[cname] = [c1,c2,c3]
		return table_status,tbl_attr

	def _compare_table_ddl_column(self,table_src,table_dst):
		# 字段及其属性
		col_attr = {} 
		column_status = True
		colname = ['TABLE_NAME','COLUMN_NAME','ORDINAL_POSITION','COLUMN_DEFAULT','IS_NULLABLE','DATA_TYPE','CHARACTER_MAXIMUM_LENGTH','CHARACTER_OCTET_LENGTH','NUMERIC_PRECISION','NUMERIC_SCALE','CHARACTER_SET_NAME','COLLATION_NAME','COLUMN_TYPE','COLUMN_KEY','EXTRA','COLUMN_COMMENT']
		if self._compare_mysql_version(self.version_src,'5.6.4') <= 1:
			colname.append('DATETIME_PRECISION')
		if self._compare_mysql_version(self.version_src,'5.7.6') <= 1:
			colname.append('GENERATION_EXPRESSION')
		if self._compare_mysql_version(self.version_src,'8.0.3') <= 1:
			colname.append('SRS_ID')
		col_src = self._run_sql(self.conn_src,f"SELECT  {','.join([ cname for cname in colname ])} FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='{self.schema_src}' AND TABLE_NAME='{table_src}'")
		col_dst = self._run_sql(self.conn_dst,f"SELECT  {','.join([ cname for cname in colname ])} FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='{self.schema_dst}' AND TABLE_NAME='{table_dst}'")
		col_src_attr,col_dst_attr = {},{}
		for c in col_src:
			rowdict = dict(zip(colname,c))
			col_src_attr[rowdict['COLUMN_NAME']] = rowdict
		for c in col_dst:
			rowdict = dict(zip(colname,c))
			col_dst_attr[rowdict['COLUMN_NAME']] = rowdict
		for cname in col_src_attr:
			if cname not in col_dst_attr: # 如果字段名字都不同的话, 就不用比较了
				column_status = False
				continue
			col_attr[cname] = {c:[col_src_attr[cname][c],col_dst_attr[cname][c],col_src_attr[cname][c]==col_dst_attr[cname][c]] for c in col_src_attr[cname]}
			for k,v in col_attr[cname].items():
				if not v[2]:
					column_status = False
		return column_status,col_attr

	def _compare_table_ddl_index(self,table_src,table_dst):
		# 索引 (目标端多余的部分我们不管)
		index_attr = {}
		index_status = True
		colname = ['TABLE_NAME','NON_UNIQUE','INDEX_NAME','SEQ_IN_INDEX','COLUMN_NAME','COLLATION','SUB_PART','PACKED','NULLABLE','INDEX_TYPE','COMMENT']
		if self._compare_mysql_version(self.version_src,'5.5.3') <= 1:
			colname.append('INDEX_COMMENT')
		if self._compare_mysql_version(self.version_src,'8.0.0') <= 1:
			colname.append('IS_VISIBLE')
		if self._compare_mysql_version(self.version_src,'8.0.13') <= 1:
			colname.append('EXPRESSION')
		idx_src = self._run_sql(self.conn_src,f"SELECT  {','.join([ cname for cname in colname ])} FROM INFORMATION_SCHEMA.STATISTICS WHERE TABLE_SCHEMA='{self.schema_src}' AND TABLE_NAME='{table_src}'")
		idx_dst = self._run_sql(self.conn_dst,f"SELECT  {','.join([ cname for cname in colname ])} FROM INFORMATION_SCHEMA.STATISTICS WHERE TABLE_SCHEMA='{self.schema_dst}' AND TABLE_NAME='{table_dst}'")
		idx_src_attr,idx_dst_attr = {},{}
		for c in idx_src:
			rowdict = dict(zip(colname,c))
			if rowdict['INDEX_NAME'] not in idx_src_attr:
				idx_src_attr[rowdict['INDEX_NAME']] = {}
			idx_src_attr[rowdict['INDEX_NAME']][rowdict['SEQ_IN_INDEX']] = rowdict
		for c in idx_dst:
			rowdict = dict(zip(colname,c))
			if rowdict['INDEX_NAME'] not in idx_dst_attr:
				idx_dst_attr[rowdict['INDEX_NAME']] = {}
			idx_dst_attr[rowdict['INDEX_NAME']][rowdict['SEQ_IN_INDEX']] = rowdict
		for idxname in idx_src_attr:
			if idxname not in idx_dst_attr: # 目标不存在同名索引
				index_status = False
				index_attr[idxname] = "DST NOT EXISTS"
				continue
			if len(idx_src_attr[idxname]) != len(idx_dst_attr[idxname]): # 索引包含的字段数量不一致
				index_status = False
				index_attr[idxname] = "DST COLUMS NOT EQ"
				continue
			index_attr[idxname] = {}
			# 比较索引各个属性
			for idxid in idx_src_attr[idxname]:
				if idxid not in idx_dst_attr[idxname]:
					index_status = False
					continue
				index_attr[idxname][idxid] = {}
				for cname in idx_src_attr[idxname][idxid]:
					c1 = idx_src_attr[idxname][idxid][cname]
					c2 = idx_dst_attr[idxname][idxid][cname]
					c3 = c1 == c2
					if not c3:
						index_status = False
					index_attr[idxname][idxid][cname] = [c1,c2,c3]
		return index_status,index_attr

	def _compare_table_ddl_constraints(self,table_src,table_dst):
		# 约束
		# KEY_COLUMN_USAGE: pk, uk, fk
		# CHECK_CONSTRAINTS: check # 8.0.16
		# REFERENTIAL_CONSTRAINTS: fk的级联规则,就是cascade那玩意(5.1.0)
		# TABLE_CONSTRAINTS = KEY_COLUMN_USAGE + CHECK_CONSTRAINTS + REFERENTIAL_CONSTRAINTS
		# 实际上我们之需要按照 key和check来分就行
		chk_attr = {}
		#chk_status = True
		constraints_status = True
		index_status = True
		check_status = True
		rfc_status = True
		check_name = []
		fgk_name = []
		# 先比较整体
		colname = ['CONSTRAINT_NAME','CONSTRAINT_TYPE']
		if self._compare_mysql_version(self.version_src,'8.0.16') <= 1:
			colname.append('ENFORCED')
		constraints_src = self._run_sql(self.conn_src,f"SELECT  {','.join([ cname for cname in colname ])} FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS WHERE TABLE_SCHEMA='{self.schema_src}' AND TABLE_NAME='{table_src}'")
		constraints_dst = self._run_sql(self.conn_dst,f"SELECT  {','.join([ cname for cname in colname ])} FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS WHERE TABLE_SCHEMA='{self.schema_dst}' AND TABLE_NAME='{table_dst}'")
		constraints_src_attr = self._tuple2dict(constraints_src,colname,['CONSTRAINT_NAME','CONSTRAINT_TYPE'])
		constraints_dst_attr = self._tuple2dict(constraints_dst,colname,['CONSTRAINT_NAME','CONSTRAINT_TYPE'])
		if constraints_src_attr != constraints_dst_attr:
			constraints_status = False
		for c in constraints_src_attr:
			if constraints_src_attr[c]['CONSTRAINT_TYPE'] == 'CHECK':
				check_name.append(constraints_src_attr[c]['CONSTRAINT_NAME'])
			elif constraints_src_attr[c]['CONSTRAINT_TYPE'] == 'FOREIGN KEY':
				fgk_name.append(constraints_src_attr[c]['CONSTRAINT_NAME'])
		chk_attr['TABLE_CONSTRAINTS'] = {'src':constraints_src_attr,'dst':constraints_dst_attr,'status':constraints_status}
		#chk_attr['TABLE_CONSTRAINTS'] = {'status':constraints_status,'rst':{'src':constraints_src_attr,'dst':constraints_dst_attr}}

		# 再比较具体的索引
		index_attr = {}
		colname = ['CONSTRAINT_NAME','COLUMN_NAME','ORDINAL_POSITION','POSITION_IN_UNIQUE_CONSTRAINT','REFERENCED_TABLE_NAME','REFERENCED_COLUMN_NAME'] # 不需要REFERENCED_TABLE_SCHEMA
		index_src_attr,index_dst_attr = self._run_sql_attr(table_src,table_dst,colname,"INFORMATION_SCHEMA.KEY_COLUMN_USAGE",['CONSTRAINT_NAME','ORDINAL_POSITION'])
		index_status,index_attr = self._compare_d2d2(index_src_attr,index_dst_attr)
		chk_attr['KEY_COLUMN_USAGE'] = {'status':index_status,'rst':index_attr}

		# 如果有check的话,也比较下check
		check_attr = {}
		#if self._compare_mysql_version(self.version_src,'8.0.16') <= 1:
		if len(check_name) > 0:
			check_src = self._run_sql(self.conn_src,f"SELECT CONCAT(CONSTRAINT_NAME,':',CHECK_CLAUSE) FROM INFORMATION_SCHEMA.CHECK_CONSTRAINTS WHERE CONSTRAINT_SCHEMA='{self.schema_src}' AND CONSTRAINT_NAME in ({','.join([ repr(c) for c in check_name ])})")
			check_dst = self._run_sql(self.conn_dst,f"SELECT CONCAT(CONSTRAINT_NAME,':',CHECK_CLAUSE) FROM INFORMATION_SCHEMA.CHECK_CONSTRAINTS WHERE CONSTRAINT_SCHEMA='{self.schema_dst}' AND CONSTRAINT_NAME in ({','.join([ repr(c) for c in check_name ])})")
			if sorted(check_src) != sorted(check_dst):
				check_status = False
			check_attr = {'src':check_src,'dst':check_dst}
		chk_attr['CHECK_CONSTRAINTS'] = {'status':check_status,'rst':check_attr}

		# REFERENTIAL_CONSTRAINTS也瞅瞅吧(5.1.0)
		rfc_attr = {}
		colname = ['CONSTRAINT_NAME','UNIQUE_CONSTRAINT_NAME','MATCH_OPTION','UPDATE_RULE','DELETE_RULE','TABLE_NAME','REFERENCED_TABLE_NAME']
		if self._compare_mysql_version(self.version_src,'5.1.0') <= 1 and len(fgk_name) > 0:
			fgk_src = self._run_sql(self.conn_src,f"SELECT {','.join([ c for c in colname ])} FROM INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS WHERE CONSTRAINT_SCHEMA='{self.schema_src}' AND CONSTRAINT_NAME in ({','.join([ repr(c) for c in fgk_name ])})")
			fgk_dst = self._run_sql(self.conn_dst,f"SELECT CONSTRAINT_NAME,UNIQUE_CONSTRAINT_NAME,MATCH_OPTION,UPDATE_RULE,DELETE_RULE,TABLE_NAME,REFERENCED_TABLE_NAME FROM INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS WHERE CONSTRAINT_SCHEMA='{self.schema_dst}' AND CONSTRAINT_NAME in ({','.join([ repr(c) for c in fgk_name ])})")
			fgk_src_attr = self._tuple2dict(fgk_src,colname,['TABLE_NAME','CONSTRAINT_NAME'])
			fgk_dst_attr = self._tuple2dict(fgk_dst,colname,['TABLE_NAME','CONSTRAINT_NAME'])
			rfc_status,rfc_attr = self._compare_d2d2(fgk_src_attr,fgk_dst_attr)
		chk_attr['REFERENTIAL_CONSTRAINTS'] = {'status':rfc_status,'rst':rfc_attr}

		chk_status = True if constraints_status and index_status and check_status and rfc_status else False
		return chk_status,chk_attr

	@staticmethod
	def _compare_d2d2(d1,d2):
		status = True
		rdata = {}
		for k1 in d1:
			if k1 not in d2:
				rdata[k1] = {'status':False,'rst':{}}
				status = False
				continue
			rdata[k1] = {'status':True,'rst':{}}
			for k2 in d1[k1]:
				c1 = d1[k1][k2]
				c2 = d2[k1].get(k2)
				c3 = c1 == c2
				if not c3:
					status = False
					rdata[k1]['status'] = False
				rdata[k1]['rst'][k2] = [c1,c2,c3]
		return status,rdata

	def _run_sql_attr(self,table_src,table_dst,colname,systable,pk):
		return self._run_sql_attr_src(table_src,colname,systable,pk),self._run_sql_attr_dst(table_dst,colname,systable,pk)

	def _run_sql_attr_src(self,table,colname,systable,pk):
		return self._tuple2dict(
			self._run_sql(
				self.conn_src,
				self._get_sql_stct(self.schema_src,table,colname,systable)
			),
			colname,
			pk,
		)

	def _run_sql_attr_dst(self,table,colname,systable,pk):
		return self._tuple2dict(
			self._run_sql(
				self.conn_dst,
				self._get_sql_stct(self.schema_dst,table,colname,systable)
			),
			colname,
			pk,
		)
	def _get_sql_stct(self,schema,table,colname,systables):
		return f"SELECT  {','.join([ cname for cname in colname ])} FROM {systables} WHERE TABLE_SCHEMA='{schema}' AND TABLE_NAME='{table}'"

	# 将cursor返回的tuple根据colname转成以pk为key的dict
	def _tuple2dict(self,data,colname,pk): # {'pk':row}
		pk = [pk] if isinstance(pk,str) else pk
		rdata = {}
		for c in data:
			rowdict = dict(zip(colname,c))
			rdata['.'.join([ f"{rowdict[k]}" for k in pk ])] = rowdict
		return rdata

	def _tuple2dict2(self,data,colname,pk): # {'pk':[row0,row1]}
		pk = [pk] if isinstance(pk,str) else pk
		rdata = {}
		for c in data:
			rowdict = dict(zip(colname,c))
			kname = '.'.join([ f"{rowdict[k]}" for k in pk ])
			if kname not in rdata:
				rdata[kname] = rowdict
			else:
				rdata[kname].append(rowdict)
		return rdata
		
	def _compare_table_ddl_partition(self,table_src,table_dst):
		# 分区信息(5.1.0 5.1.6 5.1.30)
		partition_status = True
		partition_attr = {}
		if self._compare_mysql_version(self.version_src,'5.1.0') > 1:
			return True,{}
		colname = ['PARTITION_NAME','PARTITION_ORDINAL_POSITION','PARTITION_METHOD','PARTITION_EXPRESSION','SUBPARTITION_NAME','SUBPARTITION_ORDINAL_POSITION','SUBPARTITION_METHOD','SUBPARTITION_EXPRESSION','PARTITION_DESCRIPTION','PARTITION_COMMENT']
		p_src_attr,p_dst_attr = self._run_sql_attr(table_src,table_dst,colname,"INFORMATION_SCHEMA.PARTITIONS",['PARTITION_NAME','PARTITION_METHOD','PARTITION_ORDINAL_POSITION','SUBPARTITION_NAME','SUBPARTITION_METHOD','SUBPARTITION_ORDINAL_POSITION'])
		partition_status,partition_attr = self._compare_d2d2(p_src_attr,p_dst_attr)
		return partition_status,partition_attr

	def _run_sql(self,conn,sql,binary=False):
		#print(sql)
		cursor = conn.cursor(binary)
		cursor.execute(sql)
		data = cursor.fetchall()
		cursor.close()
		return data

	def _run_sql_with_hash(self,conn,sql,keeprow=True)->dict: #{'hash':[count, row if keeprow else None], } 
		"""
		计算数据行的hash值,需要考虑:
		1. 粘包   b'\x01'+b'\x02' 与 b'\x01\x02'+b''
		2. 重复数据:  row0: a,a  row1: a,a
		3. null: null与b''与b'\x00'与b' '与b'null'与'null'
		4. 数据编码: (由minipymysql2提供的binary格式实现)
		"""
		rdata = {}
		data = self._run_sql(conn,sql,True)
		if len(data) == 0:
			return rdata
		for row in data: # 需要考虑"粘包", 所以要计算长度
			h = hashlib.blake2b(digest_size=16) # 16字节完全够防止hash碰撞了,但我们还记录了行数,所以碰了也没事
			for v in row:
				if v is None: # 处理null的情况
					h.update(b'\x00')
				else:
					h.update(b'\x01'+len(v).to_bytes(4, 'little') + v)
			key = h.digest()
			slot = rdata.get(key)
			if slot is None:
				rdata[key] = [1, row if keeprow else None]
			else:
				slot[0] += 1 # 我们记录相同行的数量 (数据冲突/hash冲突(极低概率))
		return rdata

# 自检
if __name__ == '__main__':
	import pymysql
	import json
	import minipymysql2 as mysql
	conn = mysql.connect(
		host='192.168.101.21',
		port=8037,
		user='root',
		password='123456',
	)
	c = COMPARE(conn,conn,'ddcw_test','ddcw_test2')
	#print(COMPARE._compare_mysql_version('26.7.0-er','26.7.0-'))
	#print(json.dumps(c._compare_table_ddl('t_all_types')))
	#print(c._compare_table_ddl('test_ibd2sql_ddl_01'))
	#print(c._run_sql_with_hash(conn,"select * from db1.t_all_types ",False))
	#print(c._compare_table_dml('t_all_types',False))
	#print(json.dumps(c.compare_table('t_char_char_utf8')))
	#print(c.compare_db())
	#c.compare_db()
	from mmutils import analyzecompare,dict2md,dict2txt,dict2html
	#print(dict2md(analyzecompare(c.compare_table('t20261129'),False)))
	print(dict2md(analyzecompare(c.compare_db(),detail_dml=False)))
	#print(dict2txt(analyzecompare(c.compare_db(),detail_dml=True)))
	#print(dict2html(analyzecompare(c.compare_db(),detail_dml=True)))
