#!/usr/bin/env python
# -*- coding: utf-8 -*-
# 把以前写的minipymysql.py甩给dsh后生成的(这部分没啥需要设计的,全是固定的知识), 只用作本工具测试
# 不得不承认dsh写的代码比我好很多
"""
minipymysql2.py - 纯 Python 标准库实现的极简 MySQL 客户端

设计目标:
  * 零第三方依赖 (不需要 cryptography / pymysql)
  * 支持 MySQL 5.0 ~ 9.x 的连接协议
  * 只做 "执行 SQL + 拿结果" 这一件事, 不做连接池/ORM/参数绑定

支持范围:
  认证插件   mysql_native_password   (5.0+)
             sha256_password         (5.6.6+)
             caching_sha2_password   (8.0+, 含 RSA-OAEP full auth)
  协议特性   Protocol 41 / 分包读写 / CLIENT_DEPRECATE_EOF
             Auth Switch Request / Auth More Data / 多因素认证循环
  命令       COM_QUERY / COM_PING / COM_INIT_DB / COM_QUIT

参考:
  https://dev.mysql.com/doc/dev/mysql-server/latest/PAGE_PROTOCOL.html
"""

import base64
import hashlib
import os
import socket
import struct
import sys
from decimal import Decimal

__all__ = ["connect", "cursor", "MySQLError", "OperationalError", "ProgrammingError"]


# =============================================================================
# 异常
# =============================================================================
class MySQLError(Exception):
	"""所有错误的基类"""

	def __init__(self, code=None, msg="", sqlstate=""):
		self.code = code
		self.sqlstate = sqlstate
		self.msg = msg
		super(MySQLError, self).__init__("%s (%s): %s" % (code, sqlstate, msg))


class OperationalError(MySQLError):
	"""连接/网络/认证类错误"""


class ProgrammingError(MySQLError):
	"""SQL 语法/权限类错误"""


# =============================================================================
# 能力标志
# =============================================================================
CLIENT_LONG_PASSWORD = 1 << 0
CLIENT_FOUND_ROWS = 1 << 1
CLIENT_LONG_FLAG = 1 << 2
CLIENT_CONNECT_WITH_DB = 1 << 3
CLIENT_NO_SCHEMA = 1 << 4
CLIENT_COMPRESS = 1 << 5
CLIENT_ODBC = 1 << 6
CLIENT_LOCAL_FILES = 1 << 7
CLIENT_IGNORE_SPACE = 1 << 8
CLIENT_PROTOCOL_41 = 1 << 9
CLIENT_INTERACTIVE = 1 << 10
CLIENT_SSL = 1 << 11
CLIENT_IGNORE_SIGPIPE = 1 << 12
CLIENT_TRANSACTIONS = 1 << 13
CLIENT_RESERVED = 1 << 14
CLIENT_SECURE_CONNECTION = 1 << 15
CLIENT_MULTI_STATEMENTS = 1 << 16
CLIENT_MULTI_RESULTS = 1 << 17
CLIENT_PS_MULTI_RESULTS = 1 << 18
CLIENT_PLUGIN_AUTH = 1 << 19
CLIENT_CONNECT_ATTRS = 1 << 20
CLIENT_PLUGIN_AUTH_LENENC_CLIENT_DATA = 1 << 21
CLIENT_CAN_HANDLE_EXPIRED_PASSWORDS = 1 << 22
CLIENT_SESSION_TRACK = 1 << 23
CLIENT_DEPRECATE_EOF = 1 << 24
CLIENT_OPTIONAL_RESULTSET_METADATA = 1 << 25
CLIENT_ZSTD_COMPRESSION_ALGORITHM = 1 << 26
CLIENT_QUERY_ATTRIBUTES = 1 << 27

# =============================================================================
# 命令
# =============================================================================
COM_QUIT = 0x01
COM_INIT_DB = 0x02
COM_QUERY = 0x03
COM_FIELD_LIST = 0x04
COM_PING = 0x0E
COM_CHANGE_USER = 0x11
COM_RESET_CONNECTION = 0x1F

# =============================================================================
# 字段类型 (ColumnDefinition41.type)
# =============================================================================
MYSQL_TYPE_DECIMAL = 0
MYSQL_TYPE_TINY = 1
MYSQL_TYPE_SHORT = 2
MYSQL_TYPE_LONG = 3
MYSQL_TYPE_FLOAT = 4
MYSQL_TYPE_DOUBLE = 5
MYSQL_TYPE_NULL = 6
MYSQL_TYPE_TIMESTAMP = 7
MYSQL_TYPE_LONGLONG = 8
MYSQL_TYPE_INT24 = 9
MYSQL_TYPE_DATE = 10
MYSQL_TYPE_TIME = 11
MYSQL_TYPE_DATETIME = 12
MYSQL_TYPE_YEAR = 13
MYSQL_TYPE_NEWDATE = 14
MYSQL_TYPE_VARCHAR = 15
MYSQL_TYPE_BIT = 16
MYSQL_TYPE_JSON = 245
MYSQL_TYPE_NEWDECIMAL = 246
MYSQL_TYPE_ENUM = 247
MYSQL_TYPE_SET = 248
MYSQL_TYPE_TINY_BLOB = 249
MYSQL_TYPE_MEDIUM_BLOB = 250
MYSQL_TYPE_LONG_BLOB = 251
MYSQL_TYPE_BLOB = 252
MYSQL_TYPE_VAR_STRING = 253
MYSQL_TYPE_STRING = 254
MYSQL_TYPE_GEOMETRY = 255

_INT_TYPES = frozenset((
	MYSQL_TYPE_TINY, MYSQL_TYPE_SHORT, MYSQL_TYPE_LONG,
	MYSQL_TYPE_LONGLONG, MYSQL_TYPE_INT24, MYSQL_TYPE_YEAR,
))
_FLOAT_TYPES = frozenset((MYSQL_TYPE_FLOAT, MYSQL_TYPE_DOUBLE))
_DECIMAL_TYPES = frozenset((MYSQL_TYPE_DECIMAL, MYSQL_TYPE_NEWDECIMAL))
_TIME_TYPES = frozenset((
	MYSQL_TYPE_DATE, MYSQL_TYPE_TIME, MYSQL_TYPE_DATETIME,
	MYSQL_TYPE_TIMESTAMP, MYSQL_TYPE_NEWDATE,
))
_BINARY_TYPES = frozenset((
	MYSQL_TYPE_TINY_BLOB, MYSQL_TYPE_MEDIUM_BLOB, MYSQL_TYPE_LONG_BLOB,
	MYSQL_TYPE_BLOB, MYSQL_TYPE_GEOMETRY,
))

# collation id -> python codec
# 只覆盖常用字符集; 没列到的按 utf-8 尝试, 失败返回 bytes
_COLLATION_CODEC = {
	8: "latin1",     # latin1_swedish_ci
	33: "utf-8",     # utf8mb3_general_ci
	45: "utf-8",     # utf8mb4_general_ci
	46: "utf-8",     # utf8mb4_bin
	63: None,        # binary
	83: "utf-8",     # utf8mb3_bin
	255: "utf-8",    # utf8mb4_0900_ai_ci
}

# 连接时允许用字符集名而不是 collation id
_CHARSET_NAME_TO_ID = {
	"ascii": 11,
	"latin1": 8,
	"utf8": 33,
	"utf8mb3": 33,
	"utf8mb4": 45,
	"binary": 63,
}

MAX_PACKET = 0xFFFFFF


# =============================================================================
# Length-encoded 编解码
# =============================================================================
def read_lenenc_int(buf, pos):
	"""读一个 length-encoded integer, 返回 (value_or_None, new_pos)"""
	b = buf[pos]
	if b < 0xFB:
		return b, pos + 1
	if b == 0xFB:
		return None, pos + 1                     # NULL
	if b == 0xFC:
		return int.from_bytes(buf[pos + 1:pos + 3], "little"), pos + 3
	if b == 0xFD:
		return int.from_bytes(buf[pos + 1:pos + 4], "little"), pos + 4
	if b == 0xFE:
		return int.from_bytes(buf[pos + 1:pos + 9], "little"), pos + 9
	raise OperationalError(None, "bad length-encoded integer prefix 0x%02x" % b)


def read_lenenc_str(buf, pos):
	"""读一个 length-encoded string, 返回 (bytes_or_None, new_pos)"""
	ln, pos = read_lenenc_int(buf, pos)
	if ln is None:
		return None, pos
	return buf[pos:pos + ln], pos + ln


def encode_lenenc_int(i):
	if i < 0:
		raise ValueError("negative length")
	if i < 0xFB:
		return bytes([i])
	if i < (1 << 16):
		return b"\xfc" + struct.pack("<H", i)
	if i < (1 << 24):
		return b"\xfd" + struct.pack("<I", i)[:3]
	if i < (1 << 64):
		return b"\xfe" + struct.pack("<Q", i)
	raise ValueError("length too large for length-encoded integer")


def encode_lenenc_str(data):
	return encode_lenenc_int(len(data)) + data


# =============================================================================
# 认证: scramble
# =============================================================================
def scramble_native(password, salt):
	"""mysql_native_password: SHA1(pw) XOR SHA1(salt + SHA1(SHA1(pw)))"""
	if not password:
		return b""
	p1 = hashlib.sha1(password).digest()
	p2 = hashlib.sha1(p1).digest()
	p3 = hashlib.sha1(salt[:20] + p2).digest()
	return bytes(a ^ b for a, b in zip(p1, p3))


def scramble_sha256(password, salt):
	"""caching_sha2_password: SHA256(pw) XOR SHA256(SHA256(SHA256(pw)) + salt)"""
	if not password:
		return b""
	p1 = hashlib.sha256(password).digest()
	p2 = hashlib.sha256(p1).digest()
	p3 = hashlib.sha256(p2 + salt[:20]).digest()
	return bytes(a ^ b for a, b in zip(p1, p3))


def xor_password_with_salt(password, salt):
	"""把 (password + '\0') 逐字节和 salt 循环异或 (RSA full auth 用)"""
	salt = salt[:20]
	if not salt:
		return password
	return bytes(p ^ salt[i % len(salt)] for i, p in enumerate(password))


# =============================================================================
# 认证: 纯 Python RSA-OAEP
# =============================================================================
def _der_tlv(data, pos):
	"""读一个 DER TLV, 返回 (tag, value, next_pos)"""
	tag = data[pos]
	pos += 1
	ln = data[pos]
	pos += 1
	if ln & 0x80:
		n = ln & 0x7F
		ln = int.from_bytes(data[pos:pos + n], "big")
		pos += n
	return tag, data[pos:pos + ln], pos + ln


def parse_rsa_public_key(pem):
	"""
	解析 PEM (SubjectPublicKeyInfo) 格式的 RSA 公钥, 返回 (n, e)

	SPKI 结构:
	  SEQUENCE {
	    SEQUENCE { OID rsaEncryption, NULL }
	    BIT STRING {
	      SEQUENCE { INTEGER n, INTEGER e }
	    }
	  }
	"""
	if isinstance(pem, str):
		pem = pem.encode("ascii")
	lines = []
	for line in pem.splitlines():
		line = line.strip()
		if not line or line.startswith(b"-----"):
			continue
		lines.append(line)
	if not lines:
		raise OperationalError(None, "empty RSA public key")
	der = base64.b64decode(b"".join(lines))

	_, spki, _ = _der_tlv(der, 0)                 # 外层 SEQUENCE
	_, _alg, p = _der_tlv(spki, 0)                # AlgorithmIdentifier
	_, bitstr, _ = _der_tlv(spki, p)              # BIT STRING
	inner = bitstr[1:]                            # 去掉 unused bits 计数
	_, rsakey, _ = _der_tlv(inner, 0)             # RSAPublicKey SEQUENCE
	_, nbytes, p2 = _der_tlv(rsakey, 0)
	_, ebytes, _ = _der_tlv(rsakey, p2)
	return int.from_bytes(nbytes, "big"), int.from_bytes(ebytes, "big")


def _mgf1(seed, length, hashfn=hashlib.sha1):
	out = bytearray()
	counter = 0
	while len(out) < length:
		out += hashfn(seed + counter.to_bytes(4, "big")).digest()
		counter += 1
	return bytes(out[:length])


def rsa_oaep_encrypt(message, pem, hashfn=hashlib.sha1):
	"""
	RSA-OAEP 加密 (MySQL 的 caching_sha2_password / sha256_password 用 SHA1)

	EM = 0x00 || maskedSeed || maskedDB
	DB = lHash || PS || 0x01 || M
	"""
	n, e = parse_rsa_public_key(pem)
	k = (n.bit_length() + 7) // 8
	hlen = hashfn().digest_size
	if len(message) > k - 2 * hlen - 2:
		raise OperationalError(None, "password too long for RSA key (%d bytes)" % k)

	lhash = hashfn(b"").digest()
	ps = b"\x00" * (k - len(message) - 2 * hlen - 2)
	db = lhash + ps + b"\x01" + message

	seed = os.urandom(hlen)
	dbmask = _mgf1(seed, k - hlen - 1, hashfn)
	maskeddb = bytes(a ^ b for a, b in zip(db, dbmask))
	seedmask = _mgf1(maskeddb, hlen, hashfn)
	maskedseed = bytes(a ^ b for a, b in zip(seed, seedmask))

	em = b"\x00" + maskedseed + maskeddb
	return pow(int.from_bytes(em, "big"), e, n).to_bytes(k, "big")


# =============================================================================
# 网络层
# =============================================================================
class _PacketStream(object):
	"""MySQL 包读写 (含分包)"""

	def __init__(self, sock):
		self.sock = sock
		self.rfile = sock.makefile("rb")
		self.seq = 0

	def reset_seq(self):
		self.seq = 0

	def read_packet(self):
		"""读一个逻辑包 (自动拼接 >16MB 的分包)"""
		chunks = []
		while True:
			header = self.rfile.read(4)
			if len(header) < 4:
				raise OperationalError(None, "connection closed while reading packet header")
			length = header[0] | (header[1] << 8) | (header[2] << 16)
			seq = header[3]
			self.seq = (seq + 1) & 0xFF
			if length == 0:
				data = b""
			else:
				data = self.rfile.read(length)
				if len(data) < length:
					raise OperationalError(None, "connection closed while reading packet body")
			chunks.append(data)
			if length < MAX_PACKET:
				break
		return b"".join(chunks)

	def write_packet(self, payload):
		"""写一个逻辑包 (自动拆成 <=16MB 的分包)"""
		if payload is None:
			payload = b""
		pos = 0
		total = len(payload)
		while True:
			chunk = payload[pos:pos + MAX_PACKET]
			pos += len(chunk)
			header = bytes((
				len(chunk) & 0xFF,
				(len(chunk) >> 8) & 0xFF,
				(len(chunk) >> 16) & 0xFF,
				self.seq,
			))
			self.sock.sendall(header + chunk)
			self.seq = (self.seq + 1) & 0xFF
			if len(chunk) < MAX_PACKET:
				break

	def close(self):
		try:
			self.rfile.close()
		except Exception:
			pass


# =============================================================================
# 结果集列定义
# =============================================================================
class _Field(object):
	__slots__ = (
		"catalog", "schema", "table", "org_table", "name", "org_name",
		"charset", "length", "type", "flags", "decimals",
	)

	def __init__(self):
		self.catalog = self.schema = self.table = self.org_table = None
		self.name = self.org_name = None
		self.charset = 0
		self.length = 0
		self.type = 0
		self.flags = 0
		self.decimals = 0

	def __repr__(self):
		return "<Field %r type=%d>" % (self.name, self.type)


def parse_column_definition(pkt):
	f = _Field()
	pos = 0
	f.catalog, pos = read_lenenc_str(pkt, pos)
	f.schema, pos = read_lenenc_str(pkt, pos)
	f.table, pos = read_lenenc_str(pkt, pos)
	f.org_table, pos = read_lenenc_str(pkt, pos)
	f.name, pos = read_lenenc_str(pkt, pos)
	f.org_name, pos = read_lenenc_str(pkt, pos)
	pos += 1                                         # length of fixed fields (0x0c)
	f.charset = int.from_bytes(pkt[pos:pos + 2], "little"); pos += 2
	f.length = int.from_bytes(pkt[pos:pos + 4], "little"); pos += 4
	f.type = pkt[pos]; pos += 1
	f.flags = int.from_bytes(pkt[pos:pos + 2], "little"); pos += 2
	f.decimals = pkt[pos]; pos += 1
	return f


# =============================================================================
# 游标
# =============================================================================
class cursor(object):
	"""
	只实现 execute/fetch*, 够用就行

	binary=True 时所有列值原样返回 bytes (NULL 仍然是 None), 不做类型解析;
	binary=False (默认) 时按列类型解析成 Python 对象:
	    int 系        -> int
	    float/double  -> float
	    decimal       -> Decimal
	    date/time     -> str (MySQL 的文本表示)
	    char/text     -> str (按 collation 解码)
	    blob/geometry/vector -> bytes
	"""

	def __init__(self, conn, binary=False):
		self.connection = conn
		self.binary = bool(binary)
		self.description = None
		self.rowcount = -1
		self.lastrowid = None
		self._fields = None
		self._rows = None
		self._pos = 0

	# -- 空实现, 保持 DB-API 形状 -------------------------------------------
	def close(self):
		self._rows = None

	def callproc(self, procname, parameters=None):
		raise NotImplementedError("callproc not supported")

	def executemany(self, sql, seq_of_parameters):
		raise NotImplementedError("executemany not supported")

	def nextset(self):
		return None

	def setinputsizes(self, sizes):
		pass

	def setoutputsizes(self, size, column=None):
		pass

	# -- 核心 ---------------------------------------------------------------
	def execute(self, sql, parameters=None):
		"""
		执行一条 SQL

		返回 self (方便链式调用). 不支持 %s 占位符, 需要自己拼 SQL.
		"""
		if parameters is not None:
			raise ProgrammingError(None, "parameter binding not supported; format SQL yourself")

		if isinstance(sql, bytes):
			sql_bytes = sql
		else:
			sql_bytes = sql.encode("utf-8")

		self._fields = None
		self._rows = None
		self._pos = 0
		self.description = None
		self.rowcount = -1

		self.connection._send_command(COM_QUERY, sql_bytes)
		self.connection._read_result(self)
		return self

	# -- 取数 ---------------------------------------------------------------
	def _ensure_rows(self):
		if self._rows is None:
			self._rows = []

	def fetchone(self):
		self._ensure_rows()
		if self._pos >= len(self._rows):
			return None
		row = self._rows[self._pos]
		self._pos += 1
		return row

	def fetchmany(self, size=None):
		if size is None:
			size = 1
		self._ensure_rows()
		end = min(self._pos + size, len(self._rows))
		rows = self._rows[self._pos:end]
		self._pos = end
		return rows

	def fetchall(self):
		self._ensure_rows()
		rows = self._rows[self._pos:]
		self._pos = len(self._rows)
		return rows


# =============================================================================
# 连接
# =============================================================================
class connect(object):
	"""
	连接 MySQL

	参数:
	  host        : 主机 (默认 127.0.0.1)
	  port        : 端口 (默认 3306)
	  user        : 用户名 (默认 root)
	  password    : 密码 (str 或 bytes, 默认空)
	  database    : 连接后 USE 的库
	  unix_socket : 走 unix socket 时指定, 优先级高于 host/port
	  charset     : 连接字符集 (None = 按服务器版本自动选 utf8mb4/utf8mb3)
	  timeout     : 连接和读写超时 (秒, None = 不超时)
	  raw         : True 时所有列值返回 bytes (数据校验用)
	  autocommit  : True 时连接后 SET autocommit=1
	"""

	def __init__(self, **kwargs):
		self.host = kwargs.get("host", "127.0.0.1")
		self.port = int(kwargs.get("port", 3306))
		self.user = kwargs.get("user", "root")

		pw = kwargs.get("password", "")
		if pw is None:
			pw = ""
		if isinstance(pw, str):
			pw = pw.encode("utf-8")
		self.password = pw

		self.database = kwargs.get("database")
		self.unix_socket = kwargs.get("unix_socket")
		self.charset = kwargs.get("charset")
		self.timeout = kwargs.get("timeout", None)
		self.raw = bool(kwargs.get("raw", False))
		self.autocommit = bool(kwargs.get("autocommit", False))

		# 运行时状态
		self._sock = None
		self._stream = None
		self.connect_status = False
		self.server_version = ""
		self.server_caps = 0
		self.server_charset = 0
		self.server_status = 0
		self.thread_id = 0
		self.salt = b""
		self.server_plugin = b"mysql_native_password"
		self.client_caps = 0
		self.charset_id = 33

		self._connect()

	# -- 连接建立 -----------------------------------------------------------
	def _connect(self):
		self._stream = None
		self._sock = self._open_socket()
		self._stream = _PacketStream(self._sock)

		self._stream.reset_seq()
		handshake = self._stream.read_packet()
		self._parse_handshake(handshake)

		self.charset_id = self._pick_charset()
		self.client_caps = self._pick_client_caps()

		self._authenticate()
		self.connect_status = True

		if self.database:
			self._init_db(self.database)

		if self.autocommit:
			self._simple_command(b"SET autocommit=1")

	def _open_socket(self):
		if self.unix_socket:
			s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
			if self.timeout is not None:
				s.settimeout(self.timeout)
			s.connect(self.unix_socket)
			return s
		s = socket.create_connection((self.host, self.port), timeout=self.timeout)
		s.settimeout(self.timeout)
		try:
			s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
		except OSError:
			pass
		return s

	def _server_version_tuple(self):
		"""把 server_version 解析成 (major, minor, patch)"""
		base = self.server_version.split("-")[0]
		parts = []
		for p in base.split("."):
			try:
				parts.append(int(p))
			except ValueError:
				break
		while len(parts) < 3:
			parts.append(0)
		return tuple(parts[:3])

	def _pick_charset(self):
		if self.charset:
			if isinstance(self.charset, str):
				cid = _CHARSET_NAME_TO_ID.get(self.charset.lower())
				if cid is None:
					raise OperationalError(None, "unknown charset name: %r" % (self.charset,))
				return cid
			return int(self.charset)
		major, minor, _ = self._server_version_tuple()
		# utf8mb4 (45) 从 5.5.3 开始有; 更老的用 utf8mb3 (33)
		if (major, minor) >= (5, 5):
			return 45
		return 33

	def _pick_client_caps(self):
		caps = (
			CLIENT_LONG_PASSWORD
			| CLIENT_LONG_FLAG
			| CLIENT_PROTOCOL_41
			| CLIENT_TRANSACTIONS
			| CLIENT_SECURE_CONNECTION
		)
		# 只打开服务器也支持的位
		server = self.server_caps
		if server & CLIENT_PLUGIN_AUTH:
			caps |= CLIENT_PLUGIN_AUTH
			if server & CLIENT_PLUGIN_AUTH_LENENC_CLIENT_DATA:
				caps |= CLIENT_PLUGIN_AUTH_LENENC_CLIENT_DATA
		if server & CLIENT_CONNECT_ATTRS:
			caps |= CLIENT_CONNECT_ATTRS
		if server & CLIENT_DEPRECATE_EOF:
			caps |= CLIENT_DEPRECATE_EOF
		if self.database:
			caps |= CLIENT_CONNECT_WITH_DB
		return caps

	# -- 握手解析 -----------------------------------------------------------
	def _parse_handshake(self, pkt):
		"""
		Initial Handshake Packet (Protocol 10)

		注意: 5.0/5.1 的包可能到 reserved 就结束了, 不做越界读取
		"""
		if not pkt:
			raise OperationalError(None, "empty handshake packet")

		pos = 0
		self.protocol_version = pkt[pos]; pos += 1
		if self.protocol_version != 10:
			raise OperationalError(None, "unsupported protocol version %d" % self.protocol_version)

		end = pkt.find(b"\x00", pos)
		if end < 0:
			end = len(pkt)
		self.server_version = pkt[pos:end].decode("ascii", "replace")
		pos = end + 1

		if pos + 4 > len(pkt):
			raise OperationalError(None, "truncated handshake (thread_id)")
		self.thread_id = int.from_bytes(pkt[pos:pos + 4], "little"); pos += 4

		if pos + 8 > len(pkt):
			raise OperationalError(None, "truncated handshake (salt1)")
		salt1 = pkt[pos:pos + 8]; pos += 8
		pos += 1                                       # filler

		if pos + 2 > len(pkt):
			# 极老的版本? 退回最小握手
			self.server_caps = 0
			self.salt = salt1
			self.server_plugin = b"mysql_native_password"
			return
		cap_lower = int.from_bytes(pkt[pos:pos + 2], "little"); pos += 2

		if pos >= len(pkt):
			self.server_caps = cap_lower
			self.salt = salt1
			self.server_plugin = b"mysql_native_password"
			return

		self.server_charset = pkt[pos]; pos += 1
		if pos + 2 > len(pkt):
			self.server_caps = cap_lower
			self.salt = salt1
			self.server_plugin = b"mysql_native_password"
			return
		self.server_status = int.from_bytes(pkt[pos:pos + 2], "little"); pos += 2

		if pos + 2 > len(pkt):
			self.server_caps = cap_lower
			self.salt = salt1
			self.server_plugin = b"mysql_native_password"
			return
		cap_upper = int.from_bytes(pkt[pos:pos + 2], "little"); pos += 2
		self.server_caps = cap_lower | (cap_upper << 16)

		self.server_plugin = b"mysql_native_password"
		salt2 = b""

		if pos < len(pkt):
			auth_data_len = pkt[pos]; pos += 1
			pos += 10                                  # reserved
			# auth_plugin_data_len 是 "salt 总长", 减去前 8 字节就是第二段;
			# 老版本这个字段可能是 0, 用 13 (12 字节 salt + 1 个填充) 兜底
			second = max(13, (auth_data_len - 8) if auth_data_len else 13)
			salt2 = pkt[pos:pos + second]
			pos += second

			if pos < len(pkt):
				raw = pkt[pos:]
				nul = raw.find(b"\x00")
				plugin = raw[:nul] if nul >= 0 else raw
				if plugin:
					self.server_plugin = plugin

		# MySQL 的 salt 实际有效长度是 20 字节
		self.salt = (salt1 + salt2)[:20]

	# -- 认证 ---------------------------------------------------------------
	def _scramble(self, plugin, salt):
		pw = self.password
		if plugin == b"mysql_native_password":
			return scramble_native(pw, salt)
		if plugin == b"caching_sha2_password":
			return scramble_sha256(pw, salt)
		if plugin == b"sha256_password":
			# 首次响应: 发 0x01 表示 "请把公钥发我"
			return b"\x01" if pw else b""
		raise OperationalError(None, "unsupported auth plugin: %r" % plugin)

	def _build_handshake_response(self, plugin, auth):
		buf = bytearray()
		buf += struct.pack("<I", self.client_caps)
		buf += struct.pack("<I", 0xFFFFFF)             # max packet size
		buf += struct.pack("<B", self.charset_id)
		buf += b"\x00" * 23                            # reserved
		buf += self.user.encode("utf-8") + b"\x00"

		if self.client_caps & CLIENT_PLUGIN_AUTH_LENENC_CLIENT_DATA:
			buf += encode_lenenc_str(auth)
		elif self.client_caps & CLIENT_SECURE_CONNECTION:
			buf += bytes([len(auth)]) + auth
		else:
			buf += auth + b"\x00"

		if self.client_caps & CLIENT_CONNECT_WITH_DB and self.database:
			buf += self.database.encode("utf-8") + b"\x00"

		if self.client_caps & CLIENT_PLUGIN_AUTH:
			buf += plugin + b"\x00"

		if self.client_caps & CLIENT_CONNECT_ATTRS:
			attrs = bytearray()
			items = (
				(b"_client_name", b"minipymysql2"),
				(b"_client_version", b"1.0.0"),
				(b"_pid", str(os.getpid()).encode()),
			)
			for k, v in items:
				attrs += encode_lenenc_str(k) + encode_lenenc_str(v)
			buf += encode_lenenc_str(bytes(attrs))

		return bytes(buf)

	def _authenticate(self):
		"""
		认证状态机

		循环处理:
		  OK                  -> 成功
		  ERR                 -> 失败
		  Auth Switch (0xFE)  -> 换插件重发
		  Auth More Data(0x01)-> 0x03 fast / 0x04 full
		"""
		plugin = self.server_plugin or b"mysql_native_password"
		salt = self.salt

		auth = self._scramble(plugin, salt)
		self._stream.write_packet(self._build_handshake_response(plugin, auth))

		while True:
			pkt = self._stream.read_packet()
			if not pkt:
				raise OperationalError(None, "empty auth packet")

			head = pkt[0]

			if head == 0x00:                           # OK
				return

			if head == 0xFF:                           # ERR
				self._raise_err(pkt)

			if head == 0xFE:                           # Auth Switch Request
				body = pkt[1:]
				nul = body.find(b"\x00")
				if nul < 0:
					raise OperationalError(None, "bad auth switch request")
				plugin = body[:nul]
				salt = body[nul + 1:nul + 21]
				self.server_plugin = plugin
				self.salt = salt
				self._stream.write_packet(self._scramble(plugin, salt))
				continue

			if head == 0x01:                           # Auth More Data
				if len(pkt) < 2:
					raise OperationalError(None, "malformed auth-more-data packet")
				status = pkt[1]
				if status == 0x03:                     # fast auth success
					continue                           # 后面还有一个 OK
				if status == 0x04:                     # full auth
					self._full_auth(salt)
					continue
				# sha256_password: 服务器直接把 RSA 公钥发过来了
				if plugin == b"sha256_password":
					self._send_rsa_password(salt, pkt[1:])
					continue
				raise OperationalError(None, "unknown auth-more-data: 0x%02x" % status)

			raise OperationalError(None, "unexpected auth packet: 0x%02x" % head)

	def _send_rsa_password(self, salt, pem):
		"""用服务器公钥加密 (password + '\0') XOR salt 并发送"""
		if not self.password:
			self._stream.write_packet(b"")
			return
		message = xor_password_with_salt(self.password + b"\x00", salt)
		self._stream.write_packet(rsa_oaep_encrypt(message, pem))

	def _full_auth(self, salt):
		"""
		caching_sha2_password 的完整认证

		没有 TLS 时: 发 0x02 请求公钥 -> 收 PEM -> RSA-OAEP 加密
		有 unix_socket 时理论上可以直接发明文, 这里统一走 RSA (少一个分支)
		"""
		if not self.password:
			self._stream.write_packet(b"")
			return

		# 请求公钥
		self._stream.write_packet(b"\x02")
		key_pkt = self._stream.read_packet()
		if key_pkt and key_pkt[0] == 0xFF:
			self._raise_err(key_pkt)
		if not key_pkt or key_pkt[0] != 0x01:
			raise OperationalError(None, "server did not send RSA public key (pkt=%r)" % key_pkt[:16])
		self._send_rsa_password(salt, key_pkt[1:])

	# -- 错误包 -------------------------------------------------------------
	def _raise_err(self, pkt):
		code = int.from_bytes(pkt[1:3], "little")
		pos = 3
		sqlstate = ""
		if pkt[pos:pos + 1] == b"#":
			sqlstate = pkt[pos + 1:pos + 6].decode("ascii", "replace")
			pos += 6
		msg = pkt[pos:].decode("utf-8", "replace")
		cls = OperationalError if code < 2000 else ProgrammingError
		raise cls(code, msg, sqlstate)

	# -- 命令 ---------------------------------------------------------------
	def _send_command(self, command, payload=b""):
		self._stream.reset_seq()
		self._stream.write_packet(bytes([command]) + payload)

	def _simple_command(self, payload):
		"""执行类 COM_* 命令, 只读一个响应包, 返回原始包"""
		self._stream.reset_seq()
		self._stream.write_packet(payload)
		return self._stream.read_packet()

	def _init_db(self, dbname):
		pkt = self._simple_command(bytes([COM_INIT_DB]) + dbname.encode("utf-8"))
		if pkt and pkt[0] == 0xFF:
			self._raise_err(pkt)

	# -- 结果集 -------------------------------------------------------------
	def _read_result(self, cur):
		"""读一个命令的完整结果"""
		pkt = self._stream.read_packet()
		if not pkt:
			raise OperationalError(None, "empty response packet")

		head = pkt[0]

		# OK: 没有结果集
		if head == 0x00:
			self._parse_ok(pkt, cur)
			cur._rows = []
			cur._fields = []
			cur.description = None
			return

		# ERR
		if head == 0xFF:
			self._raise_err(pkt)

		# LOCAL INFILE 请求: 客户端必须发文件内容; 这里拒绝 (发空包)
		if head == 0xFB:
			self._stream.write_packet(b"")
			pkt = self._stream.read_packet()
			if pkt and pkt[0] == 0xFF:
				self._raise_err(pkt)
			if pkt and pkt[0] == 0x00:
				self._parse_ok(pkt, cur)
				cur._rows = []
				cur._fields = []
				cur.description = None
				return
			head = pkt[0]

		# column count
		ncols, _ = read_lenenc_int(pkt, 0)
		if ncols is None:
			raise OperationalError(None, "bad column count packet")

		# column definitions
		fields = []
		for _ in range(ncols):
			fields.append(parse_column_definition(self._stream.read_packet()))

		# 列定义之后的 EOF (DEPRECATE_EOF 时没有)
		if not (self.client_caps & CLIENT_DEPRECATE_EOF):
			self._stream.read_packet()

		# rows
		rows = []
		while True:
			rowpkt = self._stream.read_packet()
			if not rowpkt:
				break
			# 结束包: 0xFE 且长度 < 16MB (DEPRECATE_EOF 时是 OK 包, 也是 0xFE 开头)
			if rowpkt[0] == 0xFE and len(rowpkt) < MAX_PACKET:
				break
			if rowpkt[0] == 0xFF:
				self._raise_err(rowpkt)
			rows.append(self._parse_row(rowpkt, fields, cur.binary))

		cur._fields = fields
		cur._rows = rows
		cur.description = [
			(f.org_name or f.name, f.type, f.length, f.flags, f.decimals) for f in fields
		]
		cur.rowcount = len(rows)

	def _parse_ok(self, pkt, cur):
		pos = 1
		affected, pos = read_lenenc_int(pkt, pos)
		last_id, pos = read_lenenc_int(pkt, pos)
		cur.rowcount = affected or 0
		cur.lastrowid = last_id or 0

	def _parse_row(self, pkt, fields, binary=False):
		row = []
		pos = 0
		n = len(pkt)
		for f in fields:
			if pos >= n:
				raise OperationalError(None, "row packet truncated (expected %d cols)" % len(fields))
			b = pkt[pos]
			if b == 0xFB:                              # NULL
				row.append(None)
				pos += 1
				continue
			pos += 1
			if b < 0xFB:
				ln = b
			elif b == 0xFC:
				ln = int.from_bytes(pkt[pos:pos + 2], "little"); pos += 2
			elif b == 0xFD:
				ln = int.from_bytes(pkt[pos:pos + 3], "little"); pos += 3
			elif b == 0xFE:
				ln = int.from_bytes(pkt[pos:pos + 8], "little"); pos += 8
			else:
				raise OperationalError(None, "bad length prefix 0x%02x in row" % b)
			raw = pkt[pos:pos + ln]
			pos += ln
			row.append(self._convert(raw, f, binary))
		return tuple(row)

	# -- 值转换 -------------------------------------------------------------
	def _convert(self, raw, field, binary=False):
		"""
		按列类型解析

		注意: MySQL 的 ColumnDefinition41 里, 非字符类型 (int/decimal/float/...)
		的 character_set 也是 63 (binary), 所以 63 不能用来判断 "二进制列".
		必须先按 type 分派, 只有落到字符类型时才用 charset 决定怎么解码.
		"""
		if binary:
			return raw
		t = field.type

		# ---- 数值 ----
		if t in _INT_TYPES:
			if not raw:
				return 0
			try:
				return int(raw)
			except ValueError:
				return raw
		if t in _FLOAT_TYPES:
			try:
				return float(raw)
			except ValueError:
				return raw
		if t in _DECIMAL_TYPES:
			try:
				return Decimal(raw.decode("ascii"))
			except (ValueError, ArithmeticError, UnicodeDecodeError):
				return raw

		# ---- 日期时间: 保持 MySQL 的文本表示 ----
		if t in _TIME_TYPES:
			return raw.decode("ascii", "replace")

		# ---- JSON: 底层 binary collation(63), 但内容一定是 UTF-8 文本 ----
		if t == MYSQL_TYPE_JSON:
			try:
				return raw.decode("utf-8")
			except UnicodeDecodeError:
				return raw

		# ---- 剩下的 (CHAR/VARCHAR/TEXT/ENUM/SET/BLOB/BINARY/GEOMETRY/BIT) ----
		# TEXT 和 BLOB 在协议层是同一个 type(252 等), 只能靠 charset 区分:
		#   charset == 63  -> BLOB / BINARY / VARBINARY / GEOMETRY / BIT -> bytes
		#   charset != 63  -> TEXT / CHAR / VARCHAR / ENUM / SET -> 按 collation 解码
		codec = _COLLATION_CODEC.get(field.charset)
		if codec is None:
			return raw
		try:
			return raw.decode(codec)
		except (UnicodeDecodeError, LookupError):
			return raw

	# -- 公共 API -----------------------------------------------------------
	def cursor(self, binary=None):
		"""
		创建游标

		binary=True  : 所有列值返回 bytes (NULL 仍为 None), 不做类型解析
		binary=False : 按列类型解析成 int/float/Decimal/str/bytes
		binary=None  : 用 connect(raw=...) 的默认值
		"""
		if binary is None:
			binary = self.raw
		return cursor(self, binary=binary)

	def query(self, sql):
		"""执行一条 SQL 并返回所有行 (tuple 列表), 方便脚本用"""
		cur = self.cursor()
		cur.execute(sql)
		return cur.fetchall()

	def ping(self):
		pkt = self._simple_command(bytes([COM_PING]))
		return bool(pkt) and pkt[0] == 0x00

	def commit(self):
		if self.autocommit:
			return
		self.query("COMMIT")

	def rollback(self):
		if self.autocommit:
			return
		self.query("ROLLBACK")

	def select_db(self, dbname):
		self._init_db(dbname)
		self.database = dbname

	def close(self):
		if not self.connect_status:
			return
		try:
			self._stream.reset_seq()
			self._stream.write_packet(bytes([COM_QUIT]))
		except Exception:
			pass
		self.connect_status = False
		try:
			if self._stream:
				self._stream.close()
		except Exception:
			pass
		try:
			if self._sock:
				self._sock.close()
		except Exception:
			pass
		self._sock = None
		self._stream = None

	def __enter__(self):
		return self

	def __exit__(self, exc_type, exc, tb):
		self.close()
		return False

	def __str__(self):
		return "CONNECT:%s %s@%s:%s (%s)" % (
			self.connect_status, self.user, self.host, self.port, self.server_version)

	__repr__ = __str__


# =============================================================================
# 自测 (只在直接运行时执行)
# =============================================================================
def _selftest():
	host = os.environ.get("MYSQL_HOST", "127.0.0.1")
	port = int(os.environ.get("MYSQL_PORT", "3306"))
	user = os.environ.get("MYSQL_USER", "root")
	password = os.environ.get("MYSQL_PASSWORD", "")
	database = os.environ.get("MYSQL_DATABASE") or None

	conn = connect(host=host, port=port, user=user, password=password,
	               database=database, timeout=10)
	print(conn)
	print("server_version =", conn.server_version)
	print("server_caps    = 0x%08x" % conn.server_caps)
	print("server_plugin  =", conn.server_plugin)
	print("charset_id     =", conn.charset_id)
	print("salt(hex)      =", conn.salt.hex())

	cur = conn.cursor()

	cur.execute("SELECT 1, 'abc', NULL, 1.5, 0x41424344")
	print("types:", cur.description)
	print("row  :", cur.fetchone())

	# binary 模式: 所有非 NULL 列值都是 bytes
	curb = conn.cursor(binary=True)
	curb.execute("SELECT 1, 'abc', NULL, 1.5, 0x41424344")
	row = curb.fetchone()
	print("raw  :", row)
	print("raw types:", [type(v).__name__ for v in row])

	cur.execute("SELECT VERSION(), CONNECTION_ID(), @@character_set_client")
	print(cur.fetchone())

	# 大字段 (验证分包/行解析)
	cur.execute("SELECT REPEAT('x', 100000), REPEAT('y', 100000)")
	row = cur.fetchone()
	print("big  :", len(row[0]), len(row[1]))

	conn.ping()
	conn.close()
	print("OK")


if __name__ == "__main__":
	_selftest()

