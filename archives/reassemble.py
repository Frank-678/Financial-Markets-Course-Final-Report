from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parent
for item in json.loads((root/'archive_parts.json').read_text(encoding='utf-8')):
    pieces=[]
    for part in item['parts']:
        b=(root/part['file']).read_bytes()
        assert len(b)==part['bytes'] and hashlib.sha256(b).hexdigest()==part['sha256']
        pieces.append(b)
    data=b''.join(pieces)
    assert len(data)==item['bytes'] and hashlib.sha256(data).hexdigest()==item['sha256']
    target=root/item['file'];target.write_bytes(data)
    print('Reassembled and SHA-256 verified:',target.name)
