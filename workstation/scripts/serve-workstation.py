"""Isolated loopback deployment; do not use the preview database or multiple workers."""
import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import create_app
from backend.workstation import Workstation
import uvicorn

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--port",type=int,default=8026)
    args=parser.parse_args()
    worker=Workstation(args.root)
    tmp=worker.root/"upload-temp"
    tmp.mkdir(exist_ok=True)
    tempfile.tempdir=str(tmp)
    bundle=worker.root/"web-builds"/"stage1-events"
    uvicorn.run(create_app(worker.data,station=worker,frontend_dir=bundle if bundle.is_dir() else None),
                host="127.0.0.1",port=args.port,workers=1)
