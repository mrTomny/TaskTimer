"""V4 release selection, bounded downloads and source patch validation."""
from __future__ import annotations
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import tempfile
import urllib.request
from urllib.parse import quote, urlsplit
import zipfile
from packaging.version import Version, InvalidVersion

REPO='https://github.com/mrTomny/TaskTimer'
API='https://api.github.com/repos/mrTomny/TaskTimer/releases?per_page=100'
MAX_DOWNLOAD=2*1024**3

def current_version():
    from .runtime import resource_root
    value=json.loads((resource_root()/'tasktimer-v4-runtime.json').read_text('utf-8'))
    return str(Version(value['version']))

def select_release(releases,beta,current='4.0.0',source=True):
    candidates=[]
    for release in releases:
        if not isinstance(release,dict) or release.get('draft') or (release.get('prerelease') and not beta):continue
        try:version=Version(str(release.get('tag_name','')).removeprefix('v'))
        except InvalidVersion:continue
        if version<=Version(current) or (version.is_prerelease and not beta):continue
        url=release.get('html_url','')
        if not isinstance(url,str) or not url.startswith(REPO+'/releases/tag/'):continue
        parts=urlsplit(url)
        if parts.query or parts.fragment or parts.netloc!='github.com':continue
        asset=None
        for item in release.get('assets',[]):
            if not isinstance(item,dict):continue
            name=item.get('name','')
            pattern=rf'TaskTimer[_ -]{version.major}[^/\\]*Source[_ -]Update\.zip' if source else rf'TaskTimer[_ -]{version.major}[^/\\]*Setup\.exe'
            if not isinstance(name,str) or not re.fullmatch(pattern,name,re.I) or re.search('unverified|arm64|x86',name,re.I):continue
            address=item.get('browser_download_url','')
            prefix=REPO+'/releases/download/'+quote(str(release['tag_name']),safe='')+'/'
            if address!=prefix+quote(name,safe=''):continue
            size=item.get('size');digest=item.get('digest','')
            if item.get('state')!='uploaded' or type(size) is not int or not 0<size<=MAX_DOWNLOAD:continue
            if not isinstance(digest,str) or not re.fullmatch('sha256:[0-9a-f]{64}',digest):continue
            asset={'name':name,'download_url':address,'size':size,'sha256':digest[7:]}
            break
        candidates.append((version,{'version':str(version),'url':url,'asset':asset,
                                    'prerelease':bool(release.get('prerelease') or version.is_prerelease)}))
    if not candidates:return {'text':'Новых опубликованных выпусков TaskTimer в выбранном канале нет.','url':''}
    result=max(candidates,key=lambda x:x[0])[1]
    result['text']='Доступна версия '+result['version']+'.'
    if not result['asset']:result['text']+=' Совместимый пакет с контрольной суммой ещё не опубликован.'
    return result

def fetch_release(beta,current,source,worker):
    request=urllib.request.Request(API,headers={'User-Agent':'TaskTimer-V4','Accept':'application/vnd.github+json'})
    with urllib.request.urlopen(request,timeout=20) as response:data=response.read(2*1024*1024+1)
    worker.check_cancel()
    if len(data)>2*1024*1024:raise ValueError('Release response too large')
    value=json.loads(data)
    if not isinstance(value,list):raise ValueError('Invalid releases')
    return select_release(value,beta,current,source)

def download(asset,folder,worker):
    folder=Path(folder)
    if folder.is_symlink() or (hasattr(folder,'is_junction') and folder.is_junction()):raise ValueError('Linked update folder')
    folder.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='download-',suffix='.part',dir=folder);path=Path(name)
    digest=hashlib.sha256();total=0
    try:
        with os.fdopen(fd,'wb') as stream:
            request=urllib.request.Request(asset['download_url'],headers={'User-Agent':'TaskTimer-V4'})
            with urllib.request.urlopen(request,timeout=20) as response:
                final=urlsplit(response.geturl())
                if final.scheme!='https' or final.hostname not in ('github.com','release-assets.githubusercontent.com','objects.githubusercontent.com'):raise ValueError('Unexpected download redirect')
                while True:
                    worker.check_cancel();chunk=response.read(256*1024)
                    if not chunk:break
                    total+=len(chunk)
                    if total>asset['size'] or total>MAX_DOWNLOAD:raise ValueError('Download size exceeded')
                    stream.write(chunk);digest.update(chunk)
                    worker.progress.emit('Загрузка обновления: '+str(total*100//asset['size'])+'%')
            stream.flush();os.fsync(stream.fileno())
        if total!=asset['size'] or digest.hexdigest()!=asset['sha256']:raise ValueError('Update checksum mismatch')
        target=folder/('payload.zip' if asset['name'].lower().endswith('.zip') else 'setup.exe')
        os.replace(path,target);return target
    finally:
        if path.exists():path.unlink()

def extract_patch(archive,destination):
    """Reject traversal, links, case collisions, zip bombs and multiple roots."""
    destination=Path(destination);destination.mkdir()
    with zipfile.ZipFile(archive) as zipped:
        infos=zipped.infolist()
        if not infos or len(infos)>10000 or sum(i.file_size for i in infos)>MAX_DOWNLOAD:raise ValueError('Invalid update archive size')
        roots=set();seen=set()
        for info in infos:
            name=info.filename;parts=PurePosixPath(name)
            if '\\' in name or ':' in name or parts.is_absolute() or '..' in parts.parts or not parts.parts:raise ValueError('Unsafe archive path')
            if any(p.endswith((' ','.')) or p.split('.')[0].upper() in ('CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]) for p in parts.parts):raise ValueError('Unsafe Windows path')
            if name.rstrip('/').casefold() in seen or (info.external_attr>>16)&0o170000==0o120000:raise ValueError('Archive collision/link')
            seen.add(name.rstrip('/').casefold());roots.add(parts.parts[0])
        if len(roots)!=1:raise ValueError('Expected one patch root')
        zipped.extractall(destination)
    package=destination/roots.pop()
    if not (package/'manifest.json').is_file():raise ValueError('Patch manifest missing')
    return package

def load_engine(path):
    spec=importlib.util.spec_from_file_location('tasktimer_update_patch_engine',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
