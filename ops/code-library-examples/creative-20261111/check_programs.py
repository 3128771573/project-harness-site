"""Local content checks. Never connects to any API or production database."""
from pathlib import Path
import subprocess, importlib.util, sys, os, xml.etree.ElementTree as ET
from collections import deque

ROOT=Path(__file__).resolve().parent
WORK=ROOT.parents[2]/'.deploy-work/creative-20261111'
WORK.mkdir(parents=True,exist_ok=True)
exe=WORK/('maze.exe' if sys.platform=='win32' else 'maze')
subprocess.run(['gcc',str(ROOT/'c-maze-forge/main.c'),'-std=c11','-Wall','-Wextra','-Werror','-O2','-o',str(exe)],check=True,env={**os.environ,'TMP':str(WORK),'TEMP':str(WORK),'TMPDIR':str(WORK)})
for w,h,seed in [(5,5,1),(39,25,73),(99,99,2026)]:
    svg=ROOT/'c-maze-forge/sample.svg' if w==39 else WORK/f'maze-{w}.svg'
    run=subprocess.run([str(exe),str(w),str(h),str(seed),str(svg)],check=True,capture_output=True,text=True)
    rows=run.stdout.splitlines()[:h];assert len(rows)==h and all(len(row)==w for row in rows)
    queue=deque([(1,1,0)]);seen={(1,1)};distance=None
    while queue:
        x,y,d=queue.popleft()
        if (x,y)==(w-2,h-2):distance=d;break
        for nx,ny in [(x+1,y),(x-1,y),(x,y+1),(x,y-1)]:
            if 0<=nx<w and 0<=ny<h and rows[ny][nx]!='#' and (nx,ny) not in seen:
                seen.add((nx,ny));queue.append((nx,ny,d+1))
    assert distance is not None and distance==sum(row.count('.') for row in rows)+1
    assert 'shortest route: '+str(distance) in run.stdout
    ET.parse(svg)
assert subprocess.run([str(exe),'6','5','1',str(WORK/'bad.svg')],capture_output=True).returncode==2
spec=importlib.util.spec_from_file_location('poster',ROOT/'python-generative-posters/poster.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
for style in ['tides','orbit']:
    data=m.create_svg(style,42,'mint','A < B & C')
    assert data==m.create_svg(style,42,'mint','A < B & C')
    assert data!=m.create_svg(style,43,'mint','A < B & C')
    ET.fromstring(data)
(ROOT/'python-generative-posters/sample.svg').write_text(m.create_svg(),encoding='utf-8')
(WORK/'orbit.svg').write_text(m.create_svg('orbit',7,'violet','AFTER HOURS'),encoding='utf-8')
out=WORK/'exists.svg';out.write_text('keep',encoding='utf-8')
run=subprocess.run([sys.executable,str(ROOT/'python-generative-posters/poster.py'),'--output',str(out)],capture_output=True)
assert run.returncode==2 and out.read_text()=='keep'
print('PASS: C11 strict compile; 3 maze sizes + independent BFS + invalid input; Python repeatability, styles, safe SVG and no-overwrite.')
