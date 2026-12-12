#!/usr/bin/env python
# writen by ddcw
# mini mysql table obj
# 生成mysql表的. table = TABLE('t1'); c1 = INT('c1'); c2 = VARCHAR('c2',20); table.add_column(c1,c2);table.get_ddl;

import struct
import random
import json
from datetime import datetime, timedelta


# 字符集相关定义
_1_CHAR_1_BYTE = (1, [((0x00, 0xFF),)])
CHARSET_BYTES = {
	'binary':_1_CHAR_1_BYTE,
	'ascii':(1, [((0x00, 0x7F),)]),
	'latin1':_1_CHAR_1_BYTE,
	'latin2':_1_CHAR_1_BYTE,
	'latin5':_1_CHAR_1_BYTE,
	'latin7':_1_CHAR_1_BYTE,
	'cp1250':_1_CHAR_1_BYTE,
	'cp1251':_1_CHAR_1_BYTE,
	'cp1256':_1_CHAR_1_BYTE,
	'cp1257':_1_CHAR_1_BYTE,
	'cp850':_1_CHAR_1_BYTE,
	'cp852':_1_CHAR_1_BYTE,
	'cp866':_1_CHAR_1_BYTE,
	'greek':_1_CHAR_1_BYTE,
	'hebrew':_1_CHAR_1_BYTE,
	'koi8r':_1_CHAR_1_BYTE,
	'koi8u':_1_CHAR_1_BYTE,
	'macce':_1_CHAR_1_BYTE,
	'macroman':_1_CHAR_1_BYTE,
	'armscii8':_1_CHAR_1_BYTE,
	'dec8':_1_CHAR_1_BYTE,
	'hp8':_1_CHAR_1_BYTE,
	'swe7':_1_CHAR_1_BYTE,
	'keybcs2':_1_CHAR_1_BYTE,
	'geostd8':_1_CHAR_1_BYTE,
	'tis620':_1_CHAR_1_BYTE,
	'big5':(2, [ # most 2 bytes
		((0x00, 0x7F),), # 单字节的时候,范围是0x00-0x7f
		((0xA1, 0xF9), (0x40, 0x7E)), # 2字节的时候,第1字节是0xA1-0xF9  第2字节是0x40-0x7E
		((0xA1, 0xF9), (0xA1, 0xFE))  # 2字节的时候,第1字节是0xA1-0xF9  第2字节是0xA1-0xFE
		]), # 1:my_mb_wc_big5  multi:isbig5head & isbig5tail
	'gbk':(2, [
		((0x00, 0x7F),),
		((0x81, 0xFE), (0x40, 0x7E)),
		((0x81, 0xFE), (0x80, 0xFE))
		]),
	'gb2312':(2, [
		((0x00, 0x7F),),
		((0xA1, 0xF7), (0xA1, 0xFE))
		]),
	'euckr':(2, [
		((0x00, 0x7F),),
		((0x81, 0xFE), (0x41, 0x5A)),
		((0x81, 0xFE), (0x61, 0x7A)),
		((0x81, 0xFE), (0x81, 0xFE)),
		]), # iseuc_kr_head & iseuc_kr_tail1|iseuc_kr_tail2|iseuc_kr_tail3
	'sjis':(2, [
		((0x00, 0x7F),), # ASCII: [00..7F]
		((0xA1, 0xDF),), # 单字节
		((0x81, 0x9F), (0x40, 0x7E)),
		((0x81, 0x9F), (0x80, 0xFC)),
		((0xE0, 0xEF), (0x40, 0x7E)),
		((0xE0, 0xEF), (0x80, 0xFC))
		]),
	'cp932':(2, [
		((0x00, 0x7F),), # ASCII: [00..7F]
		((0xA1, 0xDF),),
		((0x81, 0x9F), (0x40, 0x7E)),
		((0x81, 0x9F), (0x80, 0xFC)),
		((0xE0, 0xFC), (0x40, 0x7E)), # 比sjis的head部分多了e0-fc
		((0xE0, 0xFC), (0x80, 0xFC))
		]),
	'ujis':(3, [
		((0x00, 0x7F),), # ASCII: [00..7F]
		((0x8E, 0x8E), (0xA1, 0xDF)), # JIS-X-0201 : [8E][A1..DF]
		((0xA1, 0xFE), (0xA1, 0xFE)), # JIS-X-0208 : [A1..FE][A1..FE]
		((0x8F, 0x8F), (0xA1, 0xFE), (0xA1, 0xFE)) # JIS X 0212 [8F][A1..FE][A1..FE]
		]),
	'eucjpms':(3, [
		((0x00, 0x7F),),
		((0x8E, 0x8E), (0xA1, 0xDF)), # JIS-X-0201 [8E][A1..DF]
		((0xA1, 0xFE), (0xA1, 0xFE)), # JIS X 0208 [A1..FE][A1..FE]
		((0x8F, 0x8F), (0xA1, 0xFE), (0xA1, 0xFE))
		]), # 和ujis有啥区别吗??
	'gb18030':(4, [ # 这玩意只有1,2,4字节的形式,看到代码里面那一堆elif,眼都快瞎了..
		((0x00, 0x7F),), # is_mb_1
		((0x81, 0xFE), (0x40, 0x7E)), # is_mb_even_2
		((0x81, 0xFE), (0x80, 0xFE)), # is_mb_even_2
		((0x81, 0xFE), (0x30, 0x39), (0x81, 0xFE), (0x30, 0x39)) # 超过2字节就直接使用4字节了
		]),
	'utf8':(3, [ # my_mb_wc_utf8_prototype
		((0x00, 0x7F),),
		((0xC2, 0xDF), (0x80, 0xBF)),
		((0xE0, 0xE0), (0xA0, 0xBF), (0x80, 0xBF)),
		((0xE1, 0xEC), (0x80, 0xBF), (0x80, 0xBF)),
		((0xED, 0xED), (0x80, 0x9F), (0x80, 0xBF)),
		((0xEE, 0xEF), (0x80, 0xBF), (0x80, 0xBF))
		]),
	'utf8mb4':(4, [((0x00, 0x7F),),
		((0xC2, 0xDF), (0x80, 0xBF)),
		((0xE0, 0xE0), (0xA0, 0xBF), (0x80, 0xBF)),
		((0xE1, 0xEC), (0x80, 0xBF), (0x80, 0xBF)),
		((0xED, 0xED), (0x80, 0x9F), (0x80, 0xBF)),
		((0xEE, 0xEF), (0x80, 0xBF), (0x80, 0xBF)),
		((0xF0, 0xF0), (0x90, 0xBF), (0x80, 0xBF), (0x80, 0xBF)), # mb4多的部分编码
		((0xF1, 0xF3), (0x80, 0xBF), (0x80, 0xBF), (0x80, 0xBF)),
		((0xF4, 0xF4), (0x80, 0x8F), (0x80, 0xBF), (0x80, 0xBF))
		]),
	'ucs2':(2, [ # 代码里啥都没管... 那我们就限制下能解码就行(虽然--set hex也可以...)
		((0x00, 0xD7), (0x00, 0xFF)),
		((0xE0, 0xFF), (0x00, 0xFF))
		]),
	'utf16':(4, [
		((0x00, 0xD7), (0x00, 0xFF)),
		((0xE0, 0xFF), (0x00, 0xFF)),
		((0xD8, 0xDB), (0x00, 0xFF), (0xDC, 0xDF), (0x00, 0xFF))
		]),
	'utf16le':(4, [ # 和utf16相反
		((0x00, 0xFF), (0x00, 0xD7)),
		((0x00, 0xFF), (0xE0, 0xFF)),
		((0x00, 0xFF), (0xD8, 0xDB), (0x00, 0xFF), (0xDC, 0xDF))
		]),
	'utf32':(4, [
		((0x00, 0x00), (0x00, 0x00), (0x00, 0xD7), (0x00, 0xFF)),
		((0x00, 0x00), (0x00, 0x00), (0xE0, 0xFF), (0x00, 0xFF)),
		((0x00, 0x00), (0x01, 0x0F), (0x00, 0xFF), (0x00, 0xFF)),
		((0x00, 0x00), (0x10, 0x10), (0x00, 0xFF), (0x00, 0xFF))
		]),
}
CHARSET_BYTES['utf8mb3'] = CHARSET_BYTES['utf8'] # 兼容

def READ_RANDOM_CHAR(cs,n=1):
	return b''.join(bytes(random.randint(lo, hi) for lo, hi in random.choice(CHARSET_BYTES[cs][1])) for _ in range(n))
	

class TABLE(object):
	def __init__(self,name):
		self.columns = {}
		self.keys = []
		self.check = {}
		self.name = name
		# options
		self.row_format = 'DYNAMIC'
		self.engine = 'InnoDB'
		self.comment = None
		self.charset = None # 生成column的时候要记得把charset传过去,不然ddl里面是继承表,实际是默认
		self.collate = None # 实际上我们并不去实现collate相关的,字段的collate也是这个待遇
		self.attr = [] # 其它'自定义'属性
		self.partition = "" # 分区

	def _get_column(self):
		columns = []
		for colname in self.columns:
			if self.columns[colname].generated is None and not self.columns[colname].auto_increment: # 生成列不包含, 隐藏列不排除, 自增也不管
				columns.append(colname)
		return columns

	# 处理引号问题的
	def _get_col_random(self,col):
		return repr(col.get_random()) if col.ischar else col.get_random()

	def _get_col_min(self,col):
		return repr(col.get_min()) if col.ischar else col.get_min()

	def _get_col_max(self,col):
		return repr(col.get_max()) if col.ischar else col.get_max()

	def _get_col_special(self,col):
		if col.special is None or col.special == [] or col.special == ():
			return []
		elif col.ischar:
			return [ f"{repr(v)}" for v in col.special ]
		else:
			return col.special

	def _get_dml_pre(self):
		return f"INSERT INTO `{self.name}`(" + ",".join([ f'`{colname}`' for colname in self._get_column() ]) + ") VALUES("

	def add_column(self,*column): # col: COLUMN obj
		for col in column:
			self.columns[col.name] = col # 我们不检查列是否存在,因为我们相信使用者

	def del_column(self,*colname): # 涉及到alter table drop column操作
		for cname in colname:
			del self.columns[cname]

	def get_ddl_drop(self):
		return f"DROP TABLE IF EXISTS `{self.name}`"

	def get_ddl(self,):
		ddl = f"CREATE TABLE IF NOT EXISTS `{self.name}`(\n"
		# 字段
		for colname in self.columns:
			ddl += f"  {self.columns[colname].get_ddl()},\n"
		# 索引(有点简陋,但本模块主要是生成数据的,这玩意没啥影响..) 
		for key in self.keys:
			ddl += f"  {key},\n"
		# ddl += self.keys
		ddl = ddl[:-2] # 去掉结尾的,\n
		# 属性
		ddl += f"\n) ENGINE={self.engine} ROW_FORMAT={self.row_format}"
		if self.charset is not None:
			ddl += f' charset {self.charset}'
		if self.charset is not None and self.collate is not None:
			ddl += f' collate {self.collate}'
		if self.comment is not None:
			ddl += f' comment {repr(self.comment)}'
		if self.attr != []:
			ddl += ' ' + ' '.join([ k for k in self.attr ])
		# 分区信息 (分区表也不用管)
		if self.partition != '':
			ddl += ' ' + self.partition
		return ddl

	def get_dml_min(self):
		return self._get_dml_pre() +  ",".join([ f"{self._get_col_min(self.columns[colname])}" for colname in self._get_column() ]) + ")"

	def get_dml_max(self):
		return self._get_dml_pre() +  ",".join([ f"{self._get_col_max(self.columns[colname])}" for colname in self._get_column() ]) + ")"

	def get_dml_special(self)->list: # 每个字段的特殊值+其它字段的随机值
		dml_pre = self._get_dml_pre()
		dml = []
		for colname in self._get_column():
			col = self.columns[colname]
			special = self._get_col_special(col)
			if len(special) == 0:
				continue
			for v in special:
				dml.append(dml_pre + ",".join([ f"{v if cname == colname else self._get_col_random(self.columns[cname])}" for cname in self._get_column() ]) + ")" )
		return dml

	def get_dml_default(self)->list: # 测试默认值(一个default,其余random)
		dml = []
		for colname in self._get_column():
			col = self.columns[colname]
			if col.default is None:
				continue
			dml_pre = f"INSERT INTO `{self.name}`("
			value = []
			cnl = []
			for cname in self._get_column():
				if cname != colname: # 排除有默认值的字段,其余使用random
					cnl.append(cname)
					value.append(f"{self._get_col_random(self.columns[cname])}")
			dml_pre += ",".join([ f"`{c}`" for c in cnl ]) + ") VALUES(" + ",".join([ f"{v}" for v in value ]) + ')'
			dml.append(dml_pre)
		return dml

	def get_dml_null(self)->list: #测试Null (一个个null测试)
		dml_pre = self._get_dml_pre()
		dml = []
		for colname in self._get_column():
			col = self.columns[colname]
			if not col.nullable: # 非空的跳过
				continue
			dml.append(dml_pre + ",".join([ f"{'null' if cname == colname else self._get_col_random(self.columns[cname])}" for cname in self._get_column() ]) + ")" )
		return dml

	def get_dml_random(self): # 随机值
		dml_pre = self._get_dml_pre()
		return dml_pre + ",".join([ f"{self._get_col_random(self.columns[cname])}" for cname in self._get_column() ]) + ")"

class COLUMN(object):
	def __init__(self,name):
		self.name = name
		self.ctype = None
		self.metadata = None # 元数据信息, 比如decimal(10,2),就是(10,2)
		self.special = []
		self.maxvalue = None
		self.minvalue = None
		self.maxsize = 65536 # 字段大小限制(防止产生的表太大,主要是text)
		self.nullable = True
		self.signed = None #None表示没有相关属性 
		self.zerofill = False
		self.comment = None
		self.visible = True
		self.charset = None #None表示不设置这个属性,也就是使用表的字符集
		self.collate = None
		self.auto_increment = None # 序列功能我们暂时不考虑
		self.default = None # 为了支持表达式,所以使用字符串的使用需要添加引号, 比如 xx.default = "'aa'"
		self.srid = None # 空间坐标字段
		self.character_set_client = None # 字符类型输出的编码(None表示hex),目前不实现
		self.tmzone = None # 时区设置(目前ibd2sql使用当前服务器系统时区,所以这个选项不建议设置)
		self.tzs = datetime.now().astimezone().utcoffset().seconds # 当前时区的秒数
		self.ischar = False # 返回是否是字符类型,sql拼接需要的
		self.nocharset = ['binary','varbinary','blob','tinyblob','mediumblob','longblob']
		self.generated = None # 生成列表达式

	def get_max(self):
		return self.maxvalue

	def get_min(self):
		return self.minvalue

	def get_random(self): # 不同的类型和字符集要求实现的random是不同的
		pass

	def get_special(self):
		return self.special

	def get_ddl(self):
		# name
		ddl = self.name + ' '
		# type
		ddl += f'{self.ctype}'
		if self.metadata is not None and self.ctype not in ('text','tinytext','mediumtext','longtext','blob','tinyblob','mediumblob','longblob'):
			#ddl += f' {str(self.metadata) if isinstance(self.metadata,tuple) or isinstance(self.metadata,list) else "("+str(self.metadata)+")"}'
			if isinstance(self.metadata,(tuple,list)):
				if self.ctype in ['set','enum']:
					ddl += ' (' + ','.join(repr(str(v)) for v in self.metadata) + ')' # 防止单元素
				else:
					ddl += f' {str(self.metadata)}'
			else:
				ddl += f' ({self.metadata})'
		# signed
		if not self.signed and self.signed is not None:
			ddl += ' unsigned'
		# charset/collate
		if self.charset is not None and self.ctype not in self.nocharset:
			ddl += f' charset {self.charset}'
		if self.charset is not None and self.collate is not None and self.ctype not in self.nocharset:
			ddl += f' collate {self.collate}'
		# generated & virtual
		if self.generated is not None:
			ddl += f' {self.generated}'
		# nullable
		ddl += f" {'' if self.nullable else 'not '}null"
		# default 
		if self.default is not None:
			ddl += f' default {self.default}'
		# srid
		if self.srid is not None:
			ddl += f"/*!80003 SRID {self.srid} */"
		# on update
		# auto_increment
		if self.auto_increment:
			ddl += ' AUTO_INCREMENT'
		# visible
		if not self.visible:
			ddl += ' INVISIBLE'
		# comment
		if self.comment is not None:
			ddl += f' comment {repr(self.comment)}'
		return ddl

# 数字类型
class INT(COLUMN):
	def __init__(self,name,seq=10):
		super().__init__(name)
		self._int_bit_ = 32
		self.ctype = 'int'
		self.signed = True
		self.seq = seq

	def get_seq(self,n=1):
		self.seq += n
		return self.seq

	def get_max(self):
		return 2**(self._int_bit_-1)-1 if self.signed else 2**self._int_bit_-1

	def get_min(self):
		return -2**(self._int_bit_-1) if self.signed else 0

	def get_random(self):
		return random.randint(self.get_min(),self.get_max())

class TINYINT(INT):
	def __init__(self,name):
		super().__init__(name)
		self._int_bit_ = 8
		self.ctype = 'tinyint'
		self.special = [0,126,127]

class SMALLINT(INT):
	def __init__(self,name):
		super().__init__(name)
		self._int_bit_ = 16
		self.ctype = 'smallint'

class MEDIUMINT(INT):
	def __init__(self,name):
		super().__init__(name)
		self._int_bit_ = 24
		self.ctype = 'mediumint'

class BIGINT(INT):
	def __init__(self,name):
		super().__init__(name)
		self._int_bit_ = 64
		self.ctype = 'bigint'

class BIT(COLUMN):
	def __init__(self,name,metadata=1):
		super().__init__(name)
		self.signed = True
		self.metadata = metadata
		self.ctype = 'bit'
		self.minvalue = 0
		self.maxvalue = 2**self.metadata - 1 # 固定值(生成对象的时候就固定)

	def get_random(self):
		return random.randint(0,self.maxvalue)

# 字符类型
class CHAR(COLUMN):
	def __init__(self,name,metadata=1,charset=None):
		super().__init__(name)
		#self.ischar = True
		self.ctype = 'char'
		self.charset = charset or 'utf8' # 设置默认字符集
		self.metadata = metadata # 字符类型基本上强制要求metadata

	# 本来准备使用码点表,但输入可能是非法的(也能存), 那我们也需要考虑这个,也就不需要考虑字符集是否合法了..能存就行
	# 但是mysql也会检查是否合法:ERROR 1366 (HY000): Incorrect string value
	# 所以我们的编码只要通过这个检查就行...-_-
	# 也就是需要一个编码范围表. mysql做类型转换的时候,需要先转为unicode,所以我们就直接看这部分即可
	# 还有部分是能存储(非该字符集编码),但不能转码的.也得考虑,所以我们只需要判断是否能存储就行
	# 但是我们的ibd2sql是基于合法区间而不是能存区间的(因为会统一转化为utf8,方便输出.当然--set hex就没得这个问题了)
	# 所以使用的时候需要注意: 只有utf8之类的python/ibd2sql才能完全支持, 其它的需要使用--set hex格式
	def get_char(self,n=1): # 获取n个字符的相关编码
		return '0x'+READ_RANDOM_CHAR(self.charset,n).hex()

	def get_max(self,): # 这里的max是metadata,而不是编码的最大值. 编码的范围测试放在special里面的
		if self.metadata == 0: # 应对char(0)的
			return self.get_min()
		return self.get_char(self.metadata)

	def get_min(self,): # ''
		return "''"

	def get_random(self,):
		if self.metadata == 0:
			return self.get_min()
		return self.get_char(random.randint(1,self.metadata))

class VARCHAR(CHAR):
	def __init__(self,name,metadata=1,):
		super().__init__(name,metadata)
		self.ctype = 'varchar'

class TEXT(CHAR): # TEXT/BLOB等上限是字节,而不是字符....
	def __init__(self,name):
		super().__init__(name,)
		self.ctype = 'text'
		self.metadata = min(self.maxsize,2**16-1)

	def get_char(self,n=1): # 计算方式是字节(又不能是0)
		return '0x'+READ_RANDOM_CHAR(self.charset,max(1,int(n//CHARSET_BYTES[self.charset][0]))).hex()

class TINYTEXT(TEXT):
	def __init__(self,name):
		super().__init__(name,)
		self.ctype = 'tinytext'
		self.metadata = min(self.maxsize,2**8-1)

class MEDIUMTEXT(TEXT):
	def __init__(self,name):
		super().__init__(name,)
		self.ctype = 'mediumtext'
		self.metadata = min(self.maxsize,2**24-1)

class LONGTEXT(TEXT):
	def __init__(self,name):
		super().__init__(name,)
		self.ctype = 'longtext'
		self.metadata = min(self.maxsize,2**32-1)

class BINARY(CHAR):
	def __init__(self,name,metadata=1,):
		super().__init__(name,metadata)
		self.ctype = 'binary'
		self.charset = 'binary'
		self.ischar = False

class VARBINARY(BINARY):
	def __init__(self,name,metadata=1,):
		super().__init__(name,metadata)
		self.ctype = 'varbinary'

class BLOB(TEXT):
	def __init__(self,name):
		super().__init__(name,)
		self.ctype = 'blob'
		self.charset = 'binary'
		self.metadata = min(self.maxsize,2**16-1)
		self.ischar = False

class TINYBLOB(BLOB):
	def __init__(self,name):
		super().__init__(name,)
		self.ctype = 'tinyblob'
		self.metadata = min(self.maxsize,2**8-1)

class MEDIUMBLOB(BLOB):
	def __init__(self,name):
		super().__init__(name,)
		self.ctype = 'mediumblob'
		self.metadata = min(self.maxsize,2**24-1)

class LONGBLOB(BLOB):
	def __init__(self,name):
		super().__init__(name,)
		self.ctype = 'longblob'
		self.metadata = min(self.maxsize,2**32-1)


# 时间类型
class DATETIME(COLUMN):
	def __init__(self,name,metadata=None): # metadata要求1-6, 但我们懒得检查了,相信使用者
		super().__init__(name)
		self.metadata = metadata
		self.ctype = 'datetime'
		self.date_format = "%Y-%m-%d %H:%M:%S" # 返回的时间格式
		self.minvalue = '1000-01-01 00:00:00'
		self.maxvalue = '9999-12-31 23:59:59'
		self.ischar = True

	#def get_min(self):
	#	return (datetime.strptime(self.minvalue, self.date_format) + timedelta(seconds=self.tzs)).strftime(self.date_format)
	#def get_max(self):
	#	return (datetime.strptime(self.maxvalue, self.date_format) + timedelta(seconds=self.tzs)).strftime(self.date_format)

	def get_random(self):
		start = datetime.strptime(self.minvalue, self.date_format)
		stop = datetime.strptime(self.maxvalue, self.date_format)
		rangesecond = int((stop - start).total_seconds())
		frac = ('.'+str(random.randint(0,10**int(self.metadata)-1))) if self.metadata is not None else ''
		return str( (start + timedelta(seconds=random.randint(0,rangesecond))).strftime(self.date_format) ) + frac

class DATE(DATETIME):
	def __init__(self,name,):
		super().__init__(name)
		self.ctype = 'date'
		self.date_format = "%Y-%m-%d"
		self.minvalue = '1000-01-01'
		self.maxvalue = '9999-12-31'

class TIME(DATETIME):
	def __init__(self,name,metadata=None):
		super().__init__(name,metadata)
		self.ctype = 'time'
		self.date_format = "%H:%M:%S"
		self.minvalue = '00:00:00'
		self.maxvalue = '23:59:59'

class TIMESTAMP(DATETIME):
	def __init__(self,name,metadata=None):
		super().__init__(name,metadata)
		self.ctype = 'timestamp'
		self.date_format = "%Y-%m-%d %H:%M:%S"
		#self.minvalue = '1970-01-01 00:00:01'
		#self.maxvalue = '2038-01-19 03:14:07'
		self.minvalue = '1971-01-01 00:00:01' # 避免夏令时之类的坑....
		self.maxvalue = '2037-01-19 03:14:07'

	def get_min(self):
		return (datetime.strptime(self.minvalue, self.date_format) + timedelta(seconds=self.tzs)).strftime(self.date_format)

class YEAR(COLUMN):
	def __init__(self,name,):
		super().__init__(name)
		self.ctype = 'year'
		self.minvalue = 1901
		self.maxvalue = 2155

	def get_random(self):
		return random.randint(self.minvalue,self.maxvalue)

# 浮点数
class FLOAT(COLUMN):
	def __init__(self,name,):
		super().__init__(name)
		self.signed = True
		self.maxvalue = 2**128 - 2**104
		self.minvalue = 2.0**-149
		self.ctype = 'float'

	def get_random(self):
		while True:
			bits = random.getrandbits(32) # 来4字节
			if (bits >> 23) & 0xFF == 0xFF: # 排除nan (指数非法)
				continue
			v = struct.unpack('<f', struct.pack('<I', bits))[0] # mysql使用的是小端字节序
			if v<0 and not self.signed: # 无符号的时候不需要小于0的情况
				continue
			else:
				return v

class DOUBLE(COLUMN):
	def __init__(self,name,):
		super().__init__(name)
		self.signed = True
		self.maxvalue = 2**1024 - 2**971
		self.minvalue = 2.0**-1074
		self.ctype = 'double'

	def get_random(self):
		while True:
			bits = random.getrandbits(64) # double是8字节
			if (bits >> 52) & 0x7FF == 0x7FF:
				continue
			v = struct.unpack('<d', struct.pack('<Q', bits))[0]
			if v<0 and not self.signed:
				continue
			else:
				return v

class DECIMAL(COLUMN):
	def __init__(self,name,metadata=(10,0)):
		super().__init__(name,)
		self.signed = True
		self.nullable = True
		self.ctype = 'decimal'
		self.metadata = metadata
		self.intermetadata = (10,0) if self.metadata == (0,0) or self.metadata is None else self.metadata
		m = int(self.intermetadata[0])-int(self.intermetadata[1])
		d = int(self.intermetadata[1])
		self.md = 10**m-1 if m > 0 else 0
		self.dd = 10**d-1 if d > 0 else 0
		self.d = d
		self.maxvalue = f"{self.md}{'.'+str(self.dd) if d>0 else ''}"
		self.minvalue = '-'+self.maxvalue 

	def get_min(self):
		return self.minvalue if self.signed else '0'

	def get_random(self):
		s = '' if not self.signed else random.choice(('','-')) # 符号
		md = random.randint(0,self.md)
		dd = random.randint(0,self.dd)
		r = f'{s}{md}'
		return r if self.d <= 0 else f'{r}.{dd}'

# set/enum
class SET(COLUMN):
	def __init__(self,name,metadata):
		super().__init__(name,)
		self.metadata = metadata
		self.ctype = 'set'
		self.special = [ '',','.join([ x for x in self.metadata ])]
		self.ischar = True

	def get_min(self,):
		return self.metadata[0]

	def get_max(self):
		return self.metadata[-1]

	def get_random(self):
		r = list(set([ random.choice(self.metadata) for _ in range(random.randint(1,len(self.metadata)))]))
		return ','.join([ x for x in r ])
		
class ENUM(SET):
	def __init__(self,name,metadata):
		super().__init__(name,metadata)
		self.ctype = 'enum'
		self.special = []
	def get_random(self):
		return random.choice(self.metadata)

# json
class JSON(COLUMN):
	def __init__(self,name,):
		super().__init__(name,)
		self.ctype = 'json'
		self.maxdepth = 100 # JSON_DOCUMENT_MAX_DEPTH # 5.x检查方式有区别,5.x实际上是99
		self.minvalue = '0' # 字面量
		self.ischar = True
		self.special = [
			str(0),str(1),
			str(2**15-1), str(-2**15),
			str(2**31-1), str(-2**31),
			str(2**63-1), str(-2**63),
			'3.1415', '0.1', '0.10', '1.0', '1.00',
			'true',
			'false',
			'"string"',
			'"中文"',
			'null', # json的null, 非字段nullable
			'"null"', # 字符串null
			'{}', 
			'[]',
			json.dumps(['k1','k2',None,'null','NULL',True,'true',False,'false','1.0',1.0]),
			json.dumps({'k':'v'}),
			json.dumps([{'k':'v'}]),
			json.dumps([{'k':['v1','v2',None,False,{'k2':1,'k3':1.2,'k4':False,'k5':True,'k6':'null','k7':None}]}]),
		]

	def get_max(self):
		return json.dumps(self._rand(self.maxdepth))

	def _rand(self,n):
		if n > 1:
			return {f'k{n}':self._rand(n-1)}
		else:
			return {f'k{n}':1}

	def get_random(self):
		return json.dumps(self._rand(random.randint(1,self.maxdepth)))

# 空间坐标(按照WKT来)
# header: 4(srid) + 5(WKB_HEADER_SIZE(1:byte order + 4:type))
# payload: 不同的类型不同
class GEOMETRY(COLUMN):
	def __init__(self,name,):
		super().__init__(name,)
		self.ctype = 'geometry'
		self.srid = 0
		self.choice_func = {'point':self._get_point,'linestring':self._get_linestring,'polygon':self._get_polygon,'multipoint':self._get_multipoint,'multilinestring':self._get_multilinestring,'multipolygon':self._get_multipolygon,'geometrycollection':self._get_geometrycollection}
		#self.maxvalue = self.get_random()
		#self.minvalue = self.get_random()

	def get_min(self):
		return self.get_random()

	def get_max(self):
		return self.get_random()

	def _get_xy(self,):
		if self.srid == 4326:
			return (round(random.uniform(-90,90),6), round(random.uniform(-179.999999,180),6))
		elif self.srid == 3857: # Web Mercator
			return (round(random.uniform(-20037508, 20037508),3), round(random.uniform(-20048966,20048966),3))
		return (random.randint(0,100000), random.randint(0,100000)) # 剩下的srid就都这个范围吧

	def _get_random(self):
		t = random.choice(('point','linestring','polygon'))
		return f'{t}({self.choice_func[t]()})'

	def get_random(self): # 随机返回各类型
		if self.ctype == 'geometry':
			wkt = self._get_random()
		else:
			wkt = f'{self.ctype}({self.choice_func[self.ctype]()})'
		return f"ST_GeomFromText('{wkt}', {self.srid})"

	def _get_point(self): # 8+8 (double,double)
		#return f"{random.choice([DOUBLE.get_random(),random.randint(0,100000)])} {random.choice([DOUBLE.get_random(),random.randint(0,100000)])}"  # 随机的double有点抽象,而且还要考虑srid... 
		x, y = self._get_xy()
		return f'{x} {y}'

	def _get_linestring(self): # 4(记录的n值,小端) + n*16
		return ','.join([ self._get_point() for _ in range(random.randint(2,2)) ])

	def _get_ring(self): # 我们就只考虑矩形吧(不然检查合法性比较麻烦)
		x1, y1 = self._get_xy()
		x2, y2 = self._get_xy()
		while x1 == x2 or y1 == y2: # 我们只有2个点,所以不能相等,不然就共线了(一条线的矩形).
			x2, y2 = self._get_xy()
		return f'{x1} {y1},{x1} {y2},{x2} {y2},{x2} {y1},{x1} {y1}'

	def _get_polygon(self): # 4(记录n) + n*(linestring)
		return '(' + '),('.join([ self._get_ring() for _ in range(random.randint(2,2)) ]) + ')'

	def _get_multipoint(self):
		return '(' + '),('.join([ self._get_point() for _ in range(random.randint(2,2)) ]) + ')'

	def _get_multilinestring(self):
		return self._get_polygon() # 偷个懒..

	def _get_multipolygon(self):
		return '(' + '),('.join([ self._get_polygon() for _ in range(random.randint(2,2)) ]) + ')'

	def _get_geometrycollection(self):
		return ','.join([ self._get_random() for _ in range(random.randint(2,2)) ])

class POINT(GEOMETRY):
	def __init__(self,name,):
		super().__init__(name,)
		self.ctype = 'point'
		self.minvalue = "ST_GeomFromText('point(0 0)')"
		self.maxvalue = "ST_GeomFromText('point(90 90)')" # 懒得考虑那么多了,存储都是固定的长度,而且我们的ibd2sql不会转为WKT

class LINESTRING(GEOMETRY):
	def __init__(self,name,):
		super().__init__(name,)
		self.ctype = 'linestring'
		self.minvalue = self.get_random()
		self.maxvalue = self.get_random() 

class POLYGON(GEOMETRY):
	def __init__(self,name,):
		super().__init__(name,)
		self.ctype = 'polygon'
		self.minvalue = f"ST_GeomFromText('polygon((0 0, 1 0, 0 1, 0 0))')" 
		self.maxvalue = self.get_random() 

class MULTIPOINT(GEOMETRY):
	def __init__(self,name,):
		super().__init__(name,)
		self.ctype = 'multipoint'
		self.minvalue = self.get_random()
		self.maxvalue = self.get_random() 

class MULTILINESTRING(GEOMETRY):
	def __init__(self,name,):
		super().__init__(name,)
		self.ctype = 'multilinestring'
		self.minvalue = self.get_random()
		self.maxvalue = self.get_random() 

class MULTIPOLYGON(GEOMETRY):
	def __init__(self,name,):
		super().__init__(name,)
		self.ctype = 'multipolygon'
		self.minvalue = self.get_random()
		self.maxvalue = self.get_random() 

class GEOMETRYCOLLECTION(GEOMETRY):
	def __init__(self,name,):
		super().__init__(name,)
		self.ctype = 'geometrycollection'
		self.minvalue = self.get_random()
		self.maxvalue = self.get_random() 

# 向量(mmtable不管版本问题,那是testexample干的)
# 这格式很简单, 就是一串float
class VECTOR(COLUMN):
	def __init__(self,name,metadata=2048):
		super().__init__(name,)
		self.metadata = metadata 
		self.ctype = 'vector'
		self.minvalue = f"TO_VECTOR('[0]')"

	def get_max(self):
		return f"TO_VECTOR({repr(str([ self._rand_float() for _ in range(self.metadata) ]))})"

	def _rand_float(self): # FLOAT包含了次正规数,会报错ERROR 6138 (HY000): Data cannot be converted to a valid vector
		while True:
			bits = random.getrandbits(32)
			exp = (bits >> 23) & 0xFF
			if exp == 0 or exp == 0xFF:
				continue
			return struct.unpack('<f', struct.pack('<I', bits))[0]

	def get_random(self):
		return f"TO_VECTOR({repr(str([ self._rand_float() for _ in range(random.randint(1,self.metadata)) ]))})"


# 自检(其实只是输出sql,让使用者自行测试...)
if __name__ == '__main__':
	CASES = [
		# 整数
		INT('c'), TINYINT('c'), SMALLINT('c'), MEDIUMINT('c'), BIGINT('c'),
		# 字符
		CHAR('c', 10), VARCHAR('c', 20),
		TINYTEXT('c'), TEXT('c'), MEDIUMTEXT('c'), LONGTEXT('c'),
		BINARY('c', 10), VARBINARY('c', 20),
		TINYBLOB('c'), BLOB('c'), MEDIUMBLOB('c'), LONGBLOB('c'),
		# 时间
		DATE('c'), TIME('c'), DATETIME('c'), TIMESTAMP('c'), YEAR('c'),
		# 浮点
		FLOAT('c'), DOUBLE('c'), DECIMAL('c', (10, 2)),
		# 枚举
		SET('c', ('a', 'b')), ENUM('c', ('a', 'b', 'c')),
		# json
		JSON('c'),
		# 空间
		GEOMETRY('c'), POINT('c'), LINESTRING('c'), POLYGON('c'),
		MULTIPOINT('c'), MULTILINESTRING('c'), MULTIPOLYGON('c'),
		GEOMETRYCOLLECTION('c'),
		# 向量
		#VECTOR('c', 4), VECTOR('c2', 64),
	]
	# 注释
	cm_01 = CHAR('cm_01',10)
	cm_01.comment = 'test comment'
	CASES.append(cm_01)

	# 字符集
	for charset in CHARSET_BYTES:
		col = CHAR(f'char_{charset}',10,charset)
		CASES.append(col)

	# 默认值
	df_01 = CHAR('df_01',10)
	df_01.default = repr('default x')
	CASES.append(df_01)

	# 非空
	nn_01 = CHAR('nn_01',10)
	nn_01.nullable = False
	CASES.append(nn_01)

	print('SET NAMES utf8mb4;USE ddcw_test;')
	for col in CASES: # 我们一个字段一张表
		tabname = f't_{col.ctype}_{col.name}'
		tab = TABLE(tabname)
		tab.add_column(INT('id'), col)
		tab.comment = f'tab: {tabname}'
		print(f'DROP TABLE IF EXISTS `{tabname}`;')
		for sql in [ tab.get_ddl(), tab.get_dml_min(), tab.get_dml_max(), *tab.get_dml_special(), *tab.get_dml_default(), *tab.get_dml_null()]:
			print(sql,';')
		for i in range(20):
			print(tab.get_dml_random(),';')

# 请爱护自己的牙齿!
# 急性牙髓炎非常疼,可使用冰水/冰块缓解,布洛芬无效
