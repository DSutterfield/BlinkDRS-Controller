from pathlib import Path
R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');P=Path(__file__).resolve().parent/'candidate'
def replace(s,old,new):
 assert s.count(old)==1,(old[:80],s.count(old));return s.replace(old,new,1)
s=(R/'subject_type_learning.py').read_text()
s=replace(s,"item['vector'] = normalized(json.loads(item['embedding']))", "if read_only:\n                        from type_reference_preparation import normalized_reference\n                        item['vector'] = normalized_reference(item['embedding'],normalized)\n                    else:item['vector'] = normalized(json.loads(item['embedding']))")
(P/'subject_type_learning.py').write_text(s,encoding='utf-8',newline='\n')
s=(R/'pc_helper_route_transfer.py').read_text()
s=replace(s,'@scoped_decode\ndef replay(', 'from type_reference_preparation import scoped_type_references\n\n@scoped_type_references\n@scoped_decode\ndef replay(')
(P/'pc_helper_route_transfer.py').write_text(s,encoding='utf-8',newline='\n')
s=(R/'name_first_review.py').read_text()
s=replace(s,"item=dict(row);item['vector']=normalized(json.loads(item['embedding']))", "from type_reference_preparation import normalized_reference\n                item=dict(row);item['vector']=normalized_reference(item['embedding'],normalized)")
(P/'name_first_review.py').write_text(s,encoding='utf-8',newline='\n')
s=(R/'name_first_evidence.py').read_text()
s=replace(s,"try:return normalized(json.loads(v) if isinstance(v,str) else v)", "try:\n        if isinstance(v,str):\n            from type_reference_preparation import normalized_reference\n            return normalized_reference(v,normalized)\n        return normalized(v)")
(P/'name_first_evidence.py').write_text(s,encoding='utf-8',newline='\n')
s=(R/'identity_candidates.py').read_text()
start=s.index('def normalized_reference(conn,raw):');end=s.index('\ndef _drop_prepared_heads',start);body=s[start:end]
body=body.replace(' from identity_analysis import normalized\n',' from identity_analysis import normalized\n from type_reference_preparation import normalized_reference as exact_parse\n')
assert body.count('normalized(json.loads(raw))')==3
body=body.replace('normalized(json.loads(raw))','exact_parse(raw,normalized)');s=s[:start]+body+s[end:]
(P/'identity_candidates.py').write_text(s,encoding='utf-8',newline='\n')
s=(R/'pc_helper_queue.py').read_text();s=replace(s,'    def commit(self,', '    from type_reference_preparation import scoped_type_references\n    @scoped_type_references\n    def commit(self,')
(P/'pc_helper_queue.py').write_text(s,encoding='utf-8',newline='\n')
s=(R/'portable_video.py').read_text()
s=replace(s,"self.indices=frozenset(values);", "self.encoding=os.environ.get('BLINK_ROUTE_VALIDATION_CACHE_ENCODING','raw')\n        if self.encoding not in('raw','zlib1'):raise ValueError('Invalid validation cache encoding')\n        self.indices=frozenset(values);")
s=replace(s,"self.stats=dict(version='1.0.0',", "self.stats=dict(encoding=self.encoding,compressed_frames=0,raw_fallbacks=0,decompressed_hits=0,compression_seconds=0.,decompression_seconds=0.,raw_input_bytes=0,encoded_bytes=0,version='1.1.0',")
s=replace(s,"try:return np.frombuffer(value,dtype=np.uint8).reshape(reader.height,reader.width,3)", "try:\n            if isinstance(value,tuple):\n                compressed,value=value\n                if compressed:\n                    import zlib,time\n                    started=time.monotonic();decoder=zlib.decompressobj();size=reader.height*reader.width*3\n                    try:pixels=decoder.decompress(value,size+1)\n                    except zlib.error as error:raise ValueError('Corrupt exact validation frame cache')from error\n                    if len(pixels)!=size or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:raise ValueError('Invalid exact validation frame cache length')\n                    value=pixels;self.stats['decompressed_hits']+=1;self.stats['decompression_seconds']+=time.monotonic()-started\n            return np.frombuffer(value,dtype=np.uint8).reshape(reader.height,reader.width,3)")
start=s.index('        size=image.nbytes\n',s.index('    def remember('));end=s.index('    def finish(self):',start)
s=s[:start]+'''        size=image.nbytes
        if size>self.limit_bytes and self.encoding=='raw':return
        try:
            data=image.tobytes(order='C')
            if len(data)!=size:raise ValueError('Incomplete validation source frame')
            if self.encoding=='zlib1':
                import zlib,time
                started=time.monotonic();encoded=zlib.compress(data,1);self.stats['compression_seconds']+=time.monotonic()-started
                compressed=len(encoded)<len(data);data=(compressed,encoded if compressed else data)
                size=len(data[1])+256
                self.stats['compressed_frames'if compressed else'raw_fallbacks']+=1
                self.stats['raw_input_bytes']+=image.nbytes;self.stats['encoded_bytes']+=len(data[1])
        except MemoryError:self.disable_for_pressure();return
        if size>self.limit_bytes:return
        if self.bytes+size>self.limit_bytes and self.frames and index<=min(self.frames):return
        while self.bytes+size>self.limit_bytes and self.frames:
            key=min(self.frames);value=self.frames.pop(key);self.bytes-=len(value[1])+256 if isinstance(value,tuple)else len(value);self.stats['evictions']+=1
        try:self.frames[index]=data
        except MemoryError:self.disable_for_pressure();return
        self.bytes+=size;self.stats['stored_frames']+=1;self.stats['peak_bytes']=max(self.stats['peak_bytes'],self.bytes)
''' +s[end:]
(P/'portable_video.py').write_text(s,encoding='utf-8',newline='\n')
import ast
for p in P.glob('*.py'):ast.parse(p.read_text())
print('Built isolated lossless frame and pure Type-vector preparation candidates; production unchanged')
