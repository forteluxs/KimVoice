"""Install the optional Apache-2.0 WASM engine, ASR models and verbatim Quran data."""
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

from backend.config import directory

revision = '62c54a317dc11726f2c198b432a6cf34ee816f1c'
base = f'https://raw.githubusercontent.com/ghozysamudra/kajian-transcriber/{revision}/'
out = directory('KIMVOICE_MODELS','models')/'kajian'
out.mkdir(exist_ok=True,parents=True)
cache = os.getenv('KAJIAN_CHECKOUT')


def install(name, url, checksum, local):
    dest = out/name
    if dest.exists():
        if hashlib.sha256(dest.read_bytes()).hexdigest() != checksum:
            raise ValueError(f'Unexpected content, back up and move {dest} first')
        return
    if cache:
        data = b''.join((Path(cache)/part).read_bytes() for part in local)
    else:
        with urlopen(url,timeout=180) as response:
            data = response.read(40_000_000)
    if hashlib.sha256(data).hexdigest() != checksum:
        raise ValueError(f'Checksum mismatch: {name}')
    with NamedTemporaryFile(dir=out,delete=False) as f:
        f.write(data)
    Path(f.name).replace(dest)
    print(name)


manifest = json.loads(Path(__file__).with_name('kajian-assets.json').read_text())
for path, digest in manifest['resources'].items():
    install(Path(path).name,base+path,digest,[path])
for key, item in manifest['files'].items():
    parts = [f'public/models/{key}.{i}.bin' for i in range((item['size']-1)//manifest['partSize']+1)]
    install(key+'.gz',manifest['source']+'/'+item['file'],item['sha256'],parts)
