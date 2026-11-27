import numpy as np
import os
import random
import shutil
import sys
import time

FPS = 24
SPIN_SPEED = 0.6
TILT = 0.30
CAM_DIST = 4.0
MESSAGE = 'Sunflower ♥'
NUM_SEEDS = 26
PETAL = [130, 172, 178, 214, 220, 226]
DISC = [52, 52, 58, 94, 94, 130, 136]
RING = [94, 130, 136, 172, 178, 214]
GREENS = [22, 28, 28, 34, 35, 71, 77, 114]
EARTH = [52, 58, 94, 95, 130, 136]
SEED_COLORS = [178, 214, 220, 226, 229, 231]
GLINT_COLORS = [231, 229, 222]
MSG_COLORS = [178, 214, 220, 226, 229, 231, 229, 226, 220, 214]
SHADE = '.:-=+*%@'
RESET = '\033[0m'
PIVOT_Y = 0.25
SCENE_H = 1.5
ROOT_Y = -0.38
GOLDEN = np.pi * (3 - np.sqrt(5))


def norm(v):
    v = np.asarray(v, dtype=float)
    return v / (np.linalg.norm(v) or 1.0)


LIGHT = norm((-0.45, 0.6, 0.66))


def cross(a, b):
    return np.cross(a, b)


def basis(axis):
    helper = (0., 1., 0.) if abs(axis[1]) < 0.9 else (1., 0., 0.)
    u = norm(cross(helper, axis))
    return u, cross(axis, u)


def mix(p, *terms):
    result = np.array(p, dtype=float)
    for d, k in terms:
        result += np.asarray(d) * k
    return result


def bezier(p0, p1, p2, t):
    return (1-t)**2*p0 + 2*(1-t)*t*p1 + t*t*p2


def bezier_tangent(p0, p1, p2, t):
    return 2*(1-t)*(p1-p0) + 2*t*(p2-p1)


def add_disc(pts, c, ax, u, v, Rd):
    N = 380
    n = np.arange(N)
    r = Rd * np.sqrt((n + .5)/N)
    a = n * GOLDEN
    o = np.cos(a)[:, None]*u + np.sin(a)[:, None]*v
    k = r/Rd
    p = c + r[:, None]*o + (.015 + .03*(1-k*k))[:, None]*ax
    normals = ax + (.5*k)[:, None]*o
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    for i in range(N):
        if k[i] > .84:
            pts.append((*p[i], *normals[i], RING, -.12+.1*((i%3)-1), True, '*+o'[i%3]))
        else:
            pts.append((*p[i], *normals[i], DISC, -.38+.12*((i%3)-1), True, '@%o'[i%3]))


def add_back(pts, c, ax, u, v, Rd):
    N = 240
    n = np.arange(N)
    r = Rd*.98*np.sqrt((n+.5)/N)
    a = n*GOLDEN
    o = np.cos(a)[:,None]*u + np.sin(a)[:,None]*v
    k = r/Rd
    p = c + r[:,None]*o + (-.035-.05*(1-k*k))[:,None]*ax
    pts.extend((*q, *(-ax), GREENS, .05, True, None) for q in p)


def add_bracts(pts, c, ax, u, v, rnd):
    nrm = -ax
    for layer, (count, phase, length) in enumerate([(18,0.,.25),(18,.5,.22)]):
        for i in range(count):
            a = (i+phase)/count*2*np.pi + rnd.uniform(-.05,.05)
            out = u*np.cos(a)+v*np.sin(a)
            side = cross(ax,out)
            for ti in range(7):
                t = ti/6
                W = .045*(1-t)**.7
                for wi in range(-2,3):
                    p = mix(c,(out,.07+length*t),(ax,-.06-.05*layer-.07*t*t),(side,W*wi/2))
                    pts.append((*p,*nrm,GREENS,(.2 if wi==0 else 0)-.05*layer,True,None))


def add_petals(pts, c, ax, u, v, Rd, rnd):
    layers = [(21,0.,.18,.052,0.,.05),(21,.5,.15,.046,.012,0.)]
    for count,phase,Lp,hw,base_off,tone in layers:
        for i in range(count):
            a = (i+phase)/count*2*np.pi + rnd.uniform(-.06,.06)
            out = u*np.cos(a)+v*np.sin(a)
            side = cross(ax,out)
            L = Lp*rnd.uniform(.9,1.1)
            droop = rnd.uniform(.2,1.)
            t = np.arange(10)/9
            r = Rd*.9+L*t
            off = base_off+.025*np.sin(np.pi*.8*t)-droop*.07*t*t
            W = hw*np.sin(np.pi*t**.8)**.7
            normals = ax + (.45*droop*t)[:,None]*out
            normals /= np.linalg.norm(normals,axis=1,keepdims=True)
            w = np.arange(-2,3)/2
            p = (c+r[:,None]*out+off[:,None]*ax)[:,None,:] + W[:,None,None]*w[None,:,None]*side
            for ti in range(10):
                for wi in range(5):
                    vein = -.12 if wi==2 else 0.
                    pts.append((*p[ti,wi],*normals[ti],PETAL,tone+vein+.08*t[ti],True,None))


def add_leaf(pts, base, a, Lb):
    c_,s_ = np.cos(a),np.sin(a)
    side = np.array((-s_,0.,c_))
    pet = .07
    for j in range(12):
        t = j/11
        p = base + np.array((c_*pet*t,.015*t,s_*pet*t))
        pts.append((*p,c_,0.,s_,GREENS,.1,True,None))
    start = base + np.array((c_*pet,.015,s_*pet))
    Wm = Lb*.42
    for ti in range(30):
        t = ti/29
        p0 = start+np.array((c_*Lb*t,.12*t-.24*t*t,s_*Lb*t))
        d = norm((c_*Lb,.12-.48*t,s_*Lb))
        n = norm(cross(side,d))
        W = Wm*2*t**.5*(1-t)**.8*(.92+.08*((t*7)%1.))
        for wi in range(-5,6):
            w = wi/5
            p = p0+side*W*w+n*(-.02*w*w)
            pts.append((*p,*n,GREENS,.25 if wi==0 else 0.,True,None))


def build_scene():
    rnd = random.Random(7)
    pts = []
    root = np.array((0.,ROOT_Y,0.))
    ax = norm((.67,.74,0.))
    C = np.array((.09,.62,0.))
    u,v = basis(ax)
    Rd = .20
    E = mix(C,(ax,-.07))
    P1 = mix(E,(ax,-.38))
    stem = []
    for j in range(80):
        t = j/79
        p = bezier(root,P1,E,t)
        stem.append(p)
        su,sv = basis(norm(bezier_tangent(root,P1,E,t)))
        rad = .028-.010*t
        for k in range(6):
            b = k/6*2*np.pi
            o = su*np.cos(b)+sv*np.sin(b)
            q = p+o*rad
            pts.append((*q,*o,GREENS,.1,True,None))
    for i,(t,Lb) in enumerate([(.14,.34),(.28,.30),(.42,.26),(.56,.20)]):
        add_leaf(pts,stem[int(t*79)],.9+i*2.4,Lb)
    add_back(pts,C,ax,u,v,Rd)
    add_bracts(pts,C,ax,u,v,rnd)
    add_petals(pts,C,ax,u,v,Rd,rnd)
    add_disc(pts,C,ax,u,v,Rd)
    for i in range(10):
        a = rnd.random()*2*np.pi
        c_,s_ = np.cos(a),np.sin(a)
        r0 = rnd.uniform(.04,.16)
        h = rnd.uniform(.10,.20)
        lean = rnd.uniform(.04,.12)
        for j in range(22):
            t = j/21
            pts.append(((r0+lean*t*t)*c_,ROOT_Y+h*t,(r0+lean*t*t)*s_,c_,0.,s_,GREENS,-.05,True,None))
    for _ in range(260):
        r = .32*np.sqrt(rnd.random())
        a = rnd.random()*2*np.pi
        pts.append((r*np.cos(a),ROOT_Y-.01+.05*(1-r/.32),r*np.sin(a),0.,1.,0.,EARTH,rnd.uniform(-.2,.2),False,None))
    floaters = []
    for _ in range(50):
        a = rnd.random()*2*np.pi
        el = rnd.uniform(-.2,1.3)
        rr = rnd.uniform(.55,.68)
        floaters.append((rr*np.cos(a)*np.cos(el),.5+rr*np.sin(el)*.8,rr*np.sin(a)*np.cos(el),rnd.uniform(0,6.28)))
    glints = []
    for _ in range(30):
        a = rnd.random()*2*np.pi
        rr = rnd.uniform(.62,.78)
        glints.append((rr*np.cos(a),rnd.uniform(-.3,.95),rr*np.sin(a),rnd.uniform(0,6.28),rnd.uniform(1.5,4.)))
    # Convert geometry once, not on every frame. Keep the original point metadata.
    positions = np.array([p[:3] for p in pts])
    normals = np.array([p[3:6] for p in pts])
    tones = np.array([p[7] for p in pts])
    two_sided = np.array([p[8] for p in pts])
    overrides = np.array([p[9] or '' for p in pts])
    lengths = np.array([len(p[6]) for p in pts])
    palettes = np.zeros((len(pts),max(lengths)),dtype=int)
    for i,p in enumerate(pts):
        palettes[i,:lengths[i]] = p[6]
    return (positions,normals,tones,two_sided,overrides,lengths,palettes), np.array(floaters), np.array(glints)


def update_seeds(seeds,dt):
    while len(seeds)<NUM_SEEDS:
        seeds.append([random.random(),random.uniform(0.,1.2),random.uniform(.04,.10),random.uniform(0,6.28),random.choice(SEED_COLORS),random.choice("*·'.")])
    for s in seeds:
        s[1] -= s[2]*dt
        if s[1]<0:
            s[0],s[1],s[4],s[5] = random.random(),1.,random.choice(SEED_COLORS),random.choice("*·'.")


def render(scene,t,cols,rows,seeds):
    pts,floaters,glints = scene
    positions,normals,tones,two_sided,overrides,lengths,palettes = pts
    chars = np.full((rows,cols),' ',dtype='<U1')
    colors = np.zeros((rows,cols),dtype=int)
    zbuf = np.full((rows,cols),-1e9)
    view_rows = rows-2
    scale = max(1.,min((view_rows-2)/SCENE_H,(cols-2)/3.))
    sx_scale = scale*2
    cx,cy = cols/2,view_rows/2
    ang = t*SPIN_SPEED
    ca,sa = np.cos(ang),np.sin(ang)
    ct,st = np.cos(TILT),np.sin(TILT)
    Ry = np.array([[ca,0,-sa],[0,1,0],[sa,0,ca]])
    Rx = np.array([[1,0,0],[0,ct,-st],[0,st,ct]])
    R = Rx @ Ry

    def project(points):
        transformed = (np.asarray(points)-np.array([0,PIVOT_Y,0])) @ R.T
        xr,yt,zt = transformed.T
        f = CAM_DIST/(CAM_DIST-zt)
        return (cx+xr*f*sx_scale).astype(int),(cy-yt*f*scale).astype(int),zt

    def plot(col,row,z,ch,color):
        if 0<=row<view_rows and 0<=col<cols and z>zbuf[row,col]:
            zbuf[row,col] = z
            chars[row,col] = ch
            colors[row,col] = color

    # Retain the original use of falling speed as the seed's sway phase.
    for x,y,phase,_,color,glyph in seeds:
        col = int((x+.03*np.sin(t*.8+phase))*cols)%cols
        plot(col,int(y*view_rows),-50,glyph,color)

    # Project and light every geometry point at once.
    x,y,z = project(positions)
    dot = (normals @ R.T) @ LIGHT
    dot = np.where(two_sided & (dot<0),-dot*.55,dot)
    b = np.clip(.25+.75*np.maximum(0.,dot)+tones,0.,.999)
    glyphs = np.array(list(SHADE))[(b*len(SHADE)).astype(int)]
    glyphs = np.where(overrides!='',overrides,glyphs)
    point_colors = palettes[np.arange(len(b)),(b*lengths).astype(int)]
    # Keep the original strict depth test and point order.
    for col,row,depth,ch,color in zip(x,y,z,glyphs,point_colors):
        plot(col,row,depth,ch,color)

    p = floaters[:,:3].copy()
    phase = floaters[:,3]
    p[:,1] += .025*np.sin(t*1.5+phase)
    x,y,z = project(p)
    stars = np.sin(t*2+phase)>.6
    for col,row,depth,star in zip(x,y,z,stars):
        plot(col,row,depth+.02,'*' if star else '·',226 if star else 222)
    x,y,z = project(glints[:,:3])
    tw = np.sin(t*glints[:,4]+glints[:,3])
    for col,row,depth,w in zip(x,y,z,tw):
        if w>.85:
            plot(col,row,depth,'*',GLINT_COLORS[0])
        elif w>.4:
            plot(col,row,depth,'+',GLINT_COLORS[1])
        elif w>0:
            plot(col,row,depth,'·',GLINT_COLORS[2])
    mrow = rows-2
    start = max(0,(cols-len(MESSAGE))//2)
    shift = int(t*6)
    for i,ch in enumerate(MESSAGE):
        if start+i<cols:
            chars[mrow,start+i] = ch
            colors[mrow,start+i] = MSG_COLORS[(i+shift)%len(MSG_COLORS)]
    lines = []
    for rc,rcol in zip(chars,colors):
        last = -1
        parts = []
        for ch,color in zip(rc,rcol):
            if ch!=' ' and color!=last:
                last = color
                parts.append(f'\033[38;5;{last}m')
            parts.append(ch)
        lines.append(''.join(parts))
    return '\033[H'+'\n'.join(lines)+RESET


def main():
    if os.name=='nt':
        os.system('')
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    scene = build_scene()
    seeds = []
    sys.stdout.write('\033[?25l\033[2J')
    start = last = time.perf_counter()
    last_size = None
    try:
        while True:
            now = time.perf_counter()
            dt,last = now-last,now
            size = shutil.get_terminal_size((80,30))
            cols,rows = max(20,size.columns-1),max(12,size.lines-1)
            if (cols,rows)!=last_size:
                sys.stdout.write('\033[2J')
                last_size = (cols,rows)
            update_seeds(seeds,dt)
            sys.stdout.write(render(scene,now-start,cols,rows,seeds))
            sys.stdout.flush()
            wait = 1/FPS-(time.perf_counter()-now)
            if wait>0:
                time.sleep(wait)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write(RESET+'\033[?25h\033[2J\033[H')
        print('\033[38;5;220m♥\033[0m')


if __name__=='__main__':
    main()
