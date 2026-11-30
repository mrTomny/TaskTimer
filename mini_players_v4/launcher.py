"""Independent MiniPlayer V4 visual-first launcher. No application services."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys


def main(argv=None):
    parser=argparse.ArgumentParser(description='TaskTimer Mini Players V4 — Design Alignment VISUAL DEMO')
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--compact',action='store_true',help='Start all windows compact (default)')
    group.add_argument('--expanded',action='store_true',help='Start all windows expanded')
    parser.add_argument('--only',choices=('all','crystal','vinyl','chronograph','athena'),default='all')
    parser.add_argument('--screenshot-dir',type=Path,help='Save real Qt screenshots then quit')
    args=parser.parse_args(argv)

    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QApplication
    from .window import (CrystalMiniPlayerWindow,VinylMiniPlayerWindow,
                         ChronographMiniPlayerWindow,AthenaMiniWindow)
    app=QApplication(sys.argv[:1]);app.setApplicationName('TaskTimer 4.0 Mini Players V4 — VISUAL DEMO')
    classes={'crystal':CrystalMiniPlayerWindow,'vinyl':VinylMiniPlayerWindow,
             'chronograph':ChronographMiniPlayerWindow,'athena':AthenaMiniWindow}
    chosen=list(classes) if args.only=='all' else [args.only]
    compact=not args.expanded
    windows=[classes[name](compact=compact) for name in chosen]

    geom=app.primaryScreen().availableGeometry()
    gap=20;margin=24
    cols=2 if geom.width()>850 and len(windows)>1 else 1
    cell_w=max(w.width() for w in windows)+gap
    cell_h=max(w.height() for w in windows)+gap
    for i,w in enumerate(windows):
        x=geom.left()+margin+(i%cols)*cell_w
        y=geom.top()+margin+(i//cols)*cell_h
        w.move(max(geom.left(),min(x,geom.right()-w.width()-8)),
               max(geom.top(),min(y,geom.bottom()-w.height()-8)))
        w.show()
    if args.screenshot_dir:
        def capture():
            dest=args.screenshot_dir.expanduser().resolve()
            dest.mkdir(parents=True,exist_ok=True)
            okay=True
            for key,w in zip(chosen,windows):
                path=dest/(key+('_compact' if compact else '_expanded')+'.png')
                status=w.grab().save(str(path),'PNG')
                print(('PASS' if status else 'FAIL')+' screenshot '+str(path),flush=True)
                okay=okay and bool(status)
            app.exit(0 if okay else 1)
        QTimer.singleShot(900,capture)
    return app.exec()


if __name__=='__main__':
    raise SystemExit(main())
