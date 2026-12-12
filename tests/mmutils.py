# 基础功能:
# md/html功能 (默认md,指定html时,自动转md为html,  可以同时--md name --html name 不指定名字则自动生成名字)
# 本地shell功能(运行本地命令的)

import subprocess

def _decode(v, enc=None):
	if v is None:
		return ''
	if isinstance(v, bytes):
		return v.decode(enc or 'utf-8', errors='replace')
	return v

# return: status,errorcode,stdout,stderr
def LOCALCMD(cmd, workdir=None, timeout=None, env=None, encoding=None):
	if isinstance(cmd, str):
		shell = True
		if not cmd.strip(): # 你TM传个空过来干甚???
			return False, 127, '', 'empty cmd'
	else:
		shell = False
		cmd = list(cmd)
		if not cmd:
			return False, 127, '', 'empty cmd'
		if not all(isinstance(a, str) for a in cmd):
			return False, 127, '', 'cmd list must be all str'

	try:
		r = subprocess.run(
			cmd,
			shell=shell,
			cwd=workdir,
			env=env,
			input=None,
			#capture_output=True, # 3.7才加的
			stdout=subprocess.PIPE,
			stderr=subprocess.PIPE,
			timeout=timeout,
			encoding=encoding or 'utf-8',
			errors='replace',
		)
	except subprocess.TimeoutExpired as e:
		out = _decode(e.stdout, encoding)
		err = _decode(e.stderr, encoding)
		if not err:
			err = f'timeout after {timeout}s'
		return False, None, out, err
	except FileNotFoundError as e:
		return False, 127, '', str(e)
	except PermissionError as e:
		return False, 126, '', str(e)
	except OSError as e:
		return False, None, '', str(e)

	return (r.returncode == 0), r.returncode, r.stdout or '', r.stderr or ''

def mdheader(data,h=1):
	return f"{'#'*h} {data}\n\n"

def mdtableheader(data):
	r1 = mdtablecolun(data)
	r2 = "|" + "|".join([ '-'*len(str(x)) for x in data ]) + "|\n"
	return r1 + r2

def mdtablecolun(data):
	return "|" + "|".join([ str(x) for x in data ]) + "|\n"

# 分析compare的结果
def analyzecompare(dd,detail_dml=False,detail_ddl=False):
	table_count = 0 # 总的表数量(其实没必要计数的..)
	table_faild = 0 # ddl/dml失败就+1
	table_ddl_fail = 0
	table_dml_fail = 0
	ddl = []
	dml = [] # dml成功的不需要记录
	ddl_fail = []
	dml_fail = []
	dml_fail_count = 0 # 总数据不一致的条数
	skip_table = [] # 不存在的表
	tables = [] # 记录表的
	have_detail = detail_dml or detail_ddl
	if isinstance(dd,dict): # 单表
		dd = [dd] # 换个统一的格式

	for table in dd:
		table_count += 1
		ddl_status = table['ddl_status']
		dml_status = table['dml_status']
		table_ddl_fail += 0 if ddl_status else 1
		table_dml_fail += 0 if dml_status else 1
		table_faild += 0 if ddl_status and dml_status else 1
		if (not ddl_status) and (not dml_status) and (table['ddl'] == table['dml'] == {}): # 表不存在
			skip_table.append(table['name'])
			continue


		src_name,dst_name,name_status = table['ddl']['table']['TABLE_NAME']
		tablename = src_name if src_name == dst_name else f"{src_name}:{dst_name}"
		if not (ddl_status and dml_status) or have_detail:
			tables.append([tablename,ddl_status,dml_status,ddl_status and dml_status])
		for k1,v1 in table['ddl'].items():
			if k1 == 'table':
				for k2,v2 in v1.items():
					ddl.append([f"{tablename}:{k1}:{k2}",*v2])
					if not v2[-1]:
						ddl_fail.append([f"{tablename}:{k1}:{k2}",*v2])
			elif k1 == 'column':
				for k2,v2 in v1.items(): # k2:字段名
					for k3,v3 in v2.items():  # k3:字段的属性
						ddl.append([f"{tablename}:{k1}:{k2}:{k3}",*v3])
						if not v3[-1]:  
							ddl_fail.append([f"{tablename}:{k1}:{k2}:{k3}",*v3])
			elif k1 == 'index':
				for k2,v2 in v1.items(): # k2索引名字
					if isinstance(v2,str): # 索引不存在或者字段不匹配
						ddl.append([f"{tablename}:{k1}:{k2}",[k2,v2,False]])
						continue
					for k3,v3 in v2.items(): # k3:索引中字段编号(1,2,3)
						for k4,v4 in v3.items(): #索引的字段属性,比如前缀索引的SUB_PART
							ddl.append([f"{tablename}:{k1}:{k2}:{k3}:{k4}",*v4])
							if not v4[-1]:
								ddl_fail.append([f"{tablename}:{k1}:{k2}:{k3}:{k4}",*v4])
			elif k1 == 'constraints':
				for k2,v2 in v1.items(): # k2约束类型,我们只看汇总的TABLE_CONSTRAINTS
					if k2 == 'TABLE_CONSTRAINTS':
						ddl.append([f"{tablename}:{k1}:{k2}",v2['src'],v2['dst'],v2['status']])
						if not v2['status']:
							ddl_fail.append([f"{tablename}:{k1}:{k2}",v2['src'],v2['dst'],v2['status']])
			elif k1 == 'partition':
				for k2,v2 in v1.items(): # k2:分区名
					if len(v2['rst']) == 0: # dst不存在分区
						ddl.append([f"{tablename}:{k1}:{k2}",'','',False])
						ddl_fail.append([f"{tablename}:{k1}:{k2}",'','',False])
					for k3,v3 in v2['rst'].items(): #分区的属性
						ddl.append([f"{tablename}:{k1}:{k2}:{k3}",*v3])
						if not v3[-1]:
							ddl_fail.append([f"{tablename}:{k1}:{k2}:{k3}",*v3])
			else:
				continue
		# table['dml']['status'] 是否一致
		# table['dml']['src'] # 源端多的数据(以源端为基准,不一样的数据)
		# table['dml']['dst'] # 源端少的数据
		dml_rows_src = sum([ x[0] for x in table['dml']['src'] ])
		dml_rows_dst = sum([ x[0] for x in table['dml']['dst'] ])
		if detail_dml:
			#dml_fail.append([f'{tablename}',table['dml']['src'],table['dml']['dst']])
			for k in table['dml']['src']:
				if k[0]>0:
					dml_fail.append([f"{tablename}:src",k[0],k[1]])
			for k in table['dml']['dst']:
				if k[0]>0:
					dml_fail.append([f"{tablename}:dst",k[0],k[1]])
		else:
			if dml_rows_src>0 or dml_rows_dst>0:
				dml_fail.append([f'{tablename}',dml_rows_src,dml_rows_dst])
		dml_fail_count += dml_rows_src + dml_rows_dst
	rdata = [
		[
			'SUMMARY', # 标题
			'p',[ # 类型:p
				f"consistency rate : {100 - round(table_faild*100/table_count,2)}%",
				f"table count      : {table_count}",
				f"table fail       : {table_faild}",
				f"ddl count        : {len(ddl)}",
				f"ddl fail         : {len(ddl_fail)}",
				f"data fail        : {dml_fail_count}"
			],
		],
	]

	if len(skip_table) > 0:
		rdata.append([
			'SKIP TABLE',
			't',
			['表名'],
			skip_table
		])

	rdata.append([
		'TABLES',
		't',
		['表名','DDL一致性','DML一致性','最终一致性'],
		tables,
	])
	rdata.append([
			'DDL FAIL',
			't',
			['表属性','源端值','目标端值','是否一致'],
			ddl_fail,
	])

	if detail_dml:
		rdata.append([
			'DML FAIL',
			't',
			['表名','count','数据'],
			dml_fail
		])
	else:
		rdata.append([
			'DML FAIL',
			't',
			['表名','不一致数量(src)','不一致数量(dst)'],
			dml_fail
		])
	if detail_ddl:
		rdata.append([
			'DDL DETAIL',
			't',
			['表属性','源端值','目标端值','是否一致'],
			ddl,
		])
		
	return rdata

def dict2md(dd,):
	rdata = ""
	for data in dd:
		rdata += mdheader(data[0],1)
		if data[1] == 'p': # 段落
			rdata += "\n\n".join([ x for x in data[2] ])
		elif data[1] == 't': # 表
			rdata += mdtableheader(data[2])
			for x in data[3]:
				rdata += mdtablecolun(x) if len(data[2])>1 else mdtablecolun([x])
		else:
			continue
		rdata += "\n\n"
	return rdata
		

# 转义一下,稳一手.
def _e(s):
	return str(s).replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')

def htmlheader(data,h=1):
	return f"<h{h}>{_e(data)}</h{h}>\n"

def htmltableheader(data):
	return "<tr>" + "".join([ f"<th>{_e(x)}</th>" for x in data ]) + "</tr>\n"

def htmltablecolun(data):
	return "<tr>" + "".join([ f"<td>{_e(x)}</td>" for x in data ]) + "</tr>\n"

def dict2html(dd):
	rdata = "<html><head><meta charset='utf-8'></head><body>\n"
	for data in dd:
		rdata += htmlheader(data[0],1)
		if data[1] == 'p': # 段落
			rdata += "<p>" + "</p>\n<p>".join([ _e(x) for x in data[2] ]) + "</p>\n"
		elif data[1] == 't': # 表
			rdata += "<table border='1' cellspacing='0' cellpadding='3'>\n"
			rdata += htmltableheader(data[2])
			for x in data[3]:
				rdata += htmltablecolun(x) if len(data[2])>1 else htmltablecolun([x])
			rdata += "</table>\n"
		else:
			continue
		rdata += "\n"
	rdata += "</body></html>\n"
	return rdata

# txt(markdown也能直接读 -_-)
def dict2txt(dd):
	return dict2md(dd)

# 一个测试需要web? 
class mmweb(object):
	pass
