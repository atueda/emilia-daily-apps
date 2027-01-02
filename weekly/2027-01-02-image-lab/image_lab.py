#!/usr/bin/env python3
"""ImageLab Mini: render, process and analyse small images locally.
Pipeline: shapes (rect/circle/gradient) on canvas -> seeded noise ->
box blur -> Sobel edge stats -> median-cut palette -> WCAG contrast
-> PPM + JSON report + SVG (image preview + palette + histogram).
Standard library only. No network, no file reading beyond the JSON config.
"""
import json, math, sys
from pathlib import Path

def clamp(v): return max(0, min(255, int(round(v))))

def lcg(seed):
    s = seed & 0x7fffffff
    while True:
        s = (1103515245 * s + 12345) & 0x7fffffff
        yield s / 0x7fffffff

def render(cfg):
    w = int(cfg.get("width", 64)); h = int(cfg.get("height", 48))
    if not (4 <= w <= 256 and 4 <= h <= 256): raise ValueError("width/height must be 4..256")
    bg = cfg.get("background", [240,240,240])
    img = [[list(bg) for _ in range(w)] for _ in range(h)]
    for sh in cfg.get("shapes", []):
        kind = sh.get("type"); color = sh.get("color", [0,0,0])
        if kind == "rect":
            x0,y0,x1,y1 = int(sh["x"]),int(sh["y"]),int(sh["x"]+sh["w"]),int(sh["y"]+sh["h"])
            for y in range(max(0,y0), min(h,y1)):
                for x in range(max(0,x0), min(w,x1)): img[y][x]=list(color)
        elif kind == "circle":
            cx,cy,r = float(sh["cx"]),float(sh["cy"]),float(sh["r"])
            for y in range(h):
                for x in range(w):
                    if (x-cx)**2+(y-cy)**2 <= r*r: img[y][x]=list(color)
        elif kind == "gradient":
            c2 = sh.get("color2", color)
            for y in range(h):
                t = y/(h-1) if h>1 else 0
                row=[color[i]+(c2[i]-color[i])*t for i in range(3)]
                for x in range(w): img[y][x]=[clamp(v) for v in row]
        else: raise ValueError(f"unknown shape type: {kind!r}")
    noise = float(cfg.get("noise", 0.0))
    if not (0 <= noise <= 64): raise ValueError("noise must be 0..64")
    if noise:
        rnd = lcg(int(cfg.get("seed", 1)))
        for y in range(h):
            for x in range(w):
                d = (next(rnd)*2-1)*noise
                img[y][x]=[clamp(c+d) for c in img[y][x]]
    return img

def box_blur(img, radius):
    if radius < 0: raise ValueError("blur must be >=0")
    if radius == 0: return [[list(p) for p in row] for row in img]
    h=len(img); w=len(img[0]); out=[]
    for y in range(h):
        row=[]
        for x in range(w):
            acc=[0,0,0]; n=0
            for dy in range(-radius, radius+1):
                for dx in range(-radius, radius+1):
                    xx,yy=x+dx,y+dy
                    if 0<=xx<w and 0<=yy<h:
                        for c in range(3): acc[c]+=img[yy][xx][c]
                        n+=1
            row.append([clamp(a/n) for a in acc])
        out.append(row)
    return out

def sobel_stats(img):
    h=len(img); w=len(img[0])
    gray=[[0.299*p[0]+0.587*p[1]+0.114*p[2] for p in row] for row in img]
    total=0.0; strong=0; n=0; mx=0.0
    for y in range(1,h-1):
        for x in range(1,w-1):
            gx=-gray[y-1][x-1]-2*gray[y][x-1]-gray[y+1][x-1]+gray[y-1][x+1]+2*gray[y][x+1]+gray[y+1][x+1]
            gy=-gray[y-1][x-1]-2*gray[y-1][x]-gray[y-1][x+1]+gray[y+1][x-1]+2*gray[y+1][x]+gray[y+1][x+1]
            m=math.hypot(gx,gy); total+=m; n+=1; mx=max(mx,m)
            if m>200: strong+=1
    return {"edge_mean": round(total/n,3) if n else 0.0, "edge_strong": strong, "edge_max": round(mx,3)}

def median_cut_palette(img, k=5):
    pixels=[tuple(p) for row in img for p in row]
    boxes=[pixels]
    while len(boxes)<k:
        # split box with largest channel range
        best=None
        for i,b in enumerate(boxes):
            if len(b)<2: continue
            ranges=[max(p[c] for p in b)-min(p[c] for p in b) for c in range(3)]
            r=max(ranges)
            if best is None or r>best[0]: best=(r,i,ranges.index(r))
        if best is None or best[0]==0: break
        _,idx,ch=best; b=sorted(boxes.pop(idx), key=lambda p:p[ch]); mid=len(b)//2
        boxes.append(b[:mid]); boxes.append(b[mid:])
    total=len(pixels); pal=[]
    for b in boxes:
        avg=[round(sum(p[c] for p in b)/len(b),1) for c in range(3)]
        pal.append({"color":[int(round(v)) for v in avg],"share":round(len(b)/total,4),"count":len(b)})
    pal.sort(key=lambda e:-e["count"])
    return pal

def luminance(rgb):
    def f(c):
        c=c/255.0
        return c/12.92 if c<=0.03928 else ((c+0.055)/1.055)**2.4
    r,g,b=[f(c) for c in rgb]; return 0.2126*r+0.7152*g+0.0722*b

def contrast(a,b):
    la,lb=luminance(a),luminance(b)
    hi,lo=max(la,lb),min(la,lb); return round((hi+0.05)/(lo+0.05),3)

def analyse(img, palette):
    h=len(img); w=len(img[0]); n=w*h
    means=[]; stds=[]
    for c in range(3):
        vals=[p[c] for row in img for p in row]; m=sum(vals)/n
        means.append(round(m,3)); stds.append(round(math.sqrt(sum((v-m)**2 for v in vals)/n),3))
    sob=sobel_stats(img)
    maxc={"pair":[0,1],"ratio":0}
    if len(palette)>=2:
        for i in range(len(palette)):
            for j in range(i+1,len(palette)):
                r=contrast(palette[i]["color"],palette[j]["color"])
                if r>maxc["ratio"]: maxc={"pair":[i,j],"ratio":r}
    return {"pixels":n,"width":w,"height":h,"channel_mean":means,"channel_std":stds,
            **sob,"palette":palette,"max_contrast":maxc}

def write_ppm(img, path):
    h=len(img); w=len(img[0])
    with open(path,"wb") as f:
        f.write(f"P6\n{w} {h}\n255\n".encode())
        for row in img:
            for p in row: f.write(bytes(p))

def svg_report(img, report, path):
    w=report["width"]; h=report["height"]; scale=4
    # downsample preview as rects per pixel (small images only)
    rects=[]
    for y in range(h):
        for x in range(w):
            r,g,b=img[y][x]; rects.append(f'<rect x="{x*scale}" y="{y*scale}" width="{scale}" height="{scale}" fill="rgb({r},{g},{b})"/>')
    pal=report["palette"]; px=w*scale+20; pw=220
    bars=[]
    for i,e in enumerate(pal):
        r,g,b=e["color"]; y=10+i*34
        bars.append(f'<rect x="{px}" y="{y}" width="{pw}" height="24" fill="rgb({r},{g},{b})" stroke="#888"/>'
                    f'<text x="{px}" y="{y+48}" font-size="11" fill="#222">#{r:02x}{g:02x}{b:02x} {e["share"]*100:.1f}%</text>')
    # histogram of red channel, 8 bins
    bins=[0]*8
    for row in img:
        for p in row: bins[min(7,p[0]//32)]+=1
    mx=max(bins) or 1; hy=10+len(pal)*34+30; hist=[]
    for i,cnt in enumerate(bins):
        bh=cnt/mx*60; hist.append(f'<rect x="{px+i*26}" y="{hy+60-bh:.1f}" width="20" height="{bh:.1f}" fill="#c0392b"/>')
    total_w=px+pw+10; total_h=max(h*scale, hy+80)+30
    svg=(f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{total_h}">'
         f'<rect width="100%" height="100%" fill="white"/>{"".join(rects)}{"".join(bars)}{"".join(hist)}'
         f'<text x="{px}" y="{hy-8}" font-size="12" fill="#222">Red histogram (8 bins)</text>'
         f'<text x="10" y="{total_h-8}" font-size="12" fill="#222">edge_mean {report["edge_mean"]} / strong {report["edge_strong"]} / max contrast {report["max_contrast"]["ratio"]}</text></svg>')
    Path(path).write_text(svg, encoding="utf-8")

def run(cfg, out_prefix):
    img=render(cfg)
    img=box_blur(img, int(cfg.get("blur",0)))
    pal=median_cut_palette(img, int(cfg.get("palette",5)))
    rep=analyse(img, pal)
    write_ppm(img, out_prefix+".ppm")
    Path(out_prefix+"-report.json").write_text(json.dumps(rep,ensure_ascii=False,indent=2),encoding="utf-8")
    svg_report(img, rep, out_prefix+".svg")
    return rep

def main(argv):
    if len(argv)<2: print("usage: image_lab.py config.json [--out prefix]"); return 2
    cfg=json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    prefix="out"
    if "--out" in argv: prefix=argv[argv.index("--out")+1]
    rep=run(cfg, prefix); print(json.dumps(rep,ensure_ascii=False)); return 0
if __name__=="__main__": raise SystemExit(main(sys.argv))
