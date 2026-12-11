"""Command-line capture, with atomic output and an explicit authorization flag."""
import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from . import __version__
from .engine import capture
from .collection import collect, archive_zip, report_only


def write(path, data, overwrite=False):
    path=Path(path)
    if path.exists() and not overwrite: raise FileExistsError(f'{path} already exists. Use --force to replace it.')
    path.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(dir=path.parent,delete=False) as f:
        temp=Path(f.name)
        try: f.write(data)
        except Exception: temp.unlink(missing_ok=True); raise
    try: temp.replace(path)
    finally: temp.unlink(missing_ok=True)


def main():
    p=argparse.ArgumentParser(prog='webfreeze',description='Local, read-only web archive studio')
    p.add_argument('--version',action='version',version=__version__)
    sub=p.add_subparsers(dest='command',required=True)
    c=sub.add_parser('capture');c.add_argument('url');c.add_argument('-o','--output',required=True,type=Path);c.add_argument('--authorized',action='store_true',help='Confirm you have permission to archive this content');c.add_argument('--pages',type=int,choices=range(1,25),default=12);c.add_argument('--width',type=int,choices=[390,768,1440],default=1440);c.add_argument('--no-visual',action='store_true');c.add_argument('--no-deep',action='store_true');c.add_argument('--force',action='store_true')
    a=p.parse_args()
    if not a.authorized: p.error('Confirm permission using --authorized.')
    if a.output.suffix.lower() not in ('.html','.zip'): p.error('Output must end in .html or .zip.')
    if a.output.exists() and not a.force: p.error('Output already exists. Use --force to replace it.')
    try:
        if a.pages>1: html,stats,_=collect(a.url,a.width,not a.no_visual,a.pages,not a.no_deep)
        else: html,stats=capture(a.url,a.width,not a.no_visual,deep=not a.no_deep)
        payload=archive_zip(html,stats) if a.output.suffix.lower()=='.zip' else html.encode('utf-8')
        write(a.output,payload,a.force)
        print(json.dumps(report_only(stats),indent=2,ensure_ascii=False))
    except Exception as e: p.exit(1,f'webfreeze: {e}\n')

if __name__=='__main__':main()
