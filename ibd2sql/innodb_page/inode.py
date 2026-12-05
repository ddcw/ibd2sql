import struct

def GET_FSP_EXTENT_SIZE(page_size):
	if page_size <= 16384: # 4K=256, 8K=128, 16K=64
		return 1048576 // page_size
	elif page_size <= 32768: # 32K=64
		return 2097152 // page_size
	else: # 64K=64
		return 4194304 // page_size

class INODE(object):
	"""
	INPUT:
		pg: page reader
		inode no: inode number, default 2
	RETURN:
		INODE LIST
	"""
	def __init__(self,pg,inodeno=2,logical_size=None):
		self.pg = pg
		self.inodeno = inodeno
		self.logical_size = logical_size if logical_size is not None else self.pg.PAGE_SIZE
		self.slots = GET_FSP_EXTENT_SIZE(self.logical_size)//2
		self.fseg_size = 64 + self.slots * 4
		self.seg = []
		self.init()

	def _segment(self,data):
		return {
			"FSEG_ID":struct.unpack('>Q',data[:8])[0],
			"FSEG_NOT_FULL_N_USED":struct.unpack('>L',data[8:12])[0],
			"FSEG_FREE":struct.unpack('>LLHLH',data[12:28]), # FLST_BASE_NODE_SIZE
			"FSEG_NOT_FULL":struct.unpack('>LLHLH',data[28:44]), # len=4 first: page=4 offset=2 last: page=4 offset=2
			"FSEG_FULL":struct.unpack('>LLHLH',data[44:60]),
			"FSEG_MAGIC":struct.unpack('>L',data[60:64])[0],
			"FSEG_FRAG_ARR":struct.unpack(f'>{self.slots}L',data[64:self.fseg_size])
		}

	def init(self):
		nextpageno = self.inodeno
		while True:
			data = self.pg.read(nextpageno)
			INODE_PRE  = struct.unpack('>LH',data[38:44])
			INODE_NEXT = struct.unpack('>LH',data[44:50])
			nextpageno = INODE_NEXT[0]
			offset = 50
			for _ in range(self.logical_size//self.fseg_size//2):
				seg1 = self._segment(data[offset:offset+self.fseg_size]) # root node
				offset += self.fseg_size
				seg2 = self._segment(data[offset:offset+self.fseg_size]) # first leaf node
				offset += self.fseg_size
				if seg1['FSEG_MAGIC'] == 97937874:
					self.seg.append([seg1,seg2])
				else:
					break
			if nextpageno == 4294967295 or nextpageno == 0:
				break
