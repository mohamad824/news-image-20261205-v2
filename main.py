#!/usr/bin/env python3
"""news-image-20261205 v2 NEAT - vector stroke font, 2x supersample, stdlib only."""
import os, sys, zlib, struct, math

SS = 2
W = 1024 * SS
H = 1024 * SS

def C(r, g, b):
    return (r, g, b)

PAPER = C(247, 241, 227)
INK = C(22, 22, 24)
RED = C(178, 24, 24)
NAVY = C(22, 38, 74)
GREY = C(105, 100, 92)
RULE = C(160, 150, 132)
AMBER = C(255, 193, 7)
WHITE = C(255, 255, 255)

class Canvas:
    def __init__(self, w, h, bg):
        self.w = w; self.h = h
        self.buf = bytearray(w * h * 3)
        r, g, b = bg
        row = bytes([r, g, b]) * w
        for y in range(h):
            s = y * w * 3
            self.buf[s:s + w * 3] = row
    def px(self, x, y, col):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i] = col[0]; self.buf[i+1] = col[1]; self.buf[i+2] = col[2]
    def rect(self, x, y, w, h, col):
        x = int(round(x*SS)); y = int(round(y*SS)); w = int(round(w*SS)); h = int(round(h*SS))
        r, g, b = col
        row = bytes([r, g, b]) * max(w, 0)
        for yy in range(max(y, 0), min(y+h, self.h)):
            s = (yy * self.w + max(x, 0)) * 3
            e = s + len(row)
            if e <= len(self.buf):
                self.buf[s:e] = row
    def rect_ss(self, x, y, w, h, col):
        r, g, b = col
        row = bytes([r, g, b]) * max(w, 0)
        for yy in range(max(y, 0), min(y+h, self.h)):
            s = (yy * self.w + max(x, 0)) * 3
            self.buf[s:s+len(row)] = row
    def poly(self, pts, col):
        # pts in logical coords; scanline fill at SS
        P = [(p[0]*SS, p[1]*SS) for p in pts]
        ys = [p[1] for p in P]
        y0 = max(0, int(math.floor(min(ys)))); y1 = min(self.h-1, int(math.ceil(max(ys))))
        r, g, b = col
        n = len(P)
        for yy in range(y0, y1+1):
            yc = yy + 0.5
            xs = []
            for i in range(n):
                x1, y1p = P[i]; x2, y2p = P[(i+1) % n]
                if y1p == y2p:
                    continue
                if (yc >= min(y1p, y2p)) and (yc < max(y1p, y2p)):
                    xs.append(x1 + (yc - y1p) * (x2 - x1) / (y2p - y1p))
            xs.sort()
            for k in range(0, len(xs)-1, 2):
                xa = max(0, int(math.floor(xs[k]))); xb = min(self.w-1, int(math.ceil(xs[k+1])))
                if xb >= xa:
                    s = (yy * self.w + xa) * 3
                    self.buf[s:s+(xb-xa+1)*3] = bytes([r, g, b]) * (xb-xa+1)
    def circle(self, cx, cy, rad, col):
        cx *= SS; cy *= SS; rad *= SS
        y0 = max(0, int(cy-rad)); y1 = min(self.h-1, int(cy+rad))
        r, g, b = col
        for yy in range(y0, y1+1):
            dy = yy + 0.5 - cy
            if abs(dy) > rad:
                continue
            dx = math.sqrt(rad*rad - dy*dy)
            xa = max(0, int(cx-dx)); xb = min(self.w-1, int(cx+dx))
            s = (yy * self.w + xa) * 3
            self.buf[s:s+(xb-xa+1)*3] = bytes([r, g, b]) * (xb-xa+1)
    def ring(self, cx, cy, rad, thick, col):
        # draw via many small circles along circumference
        steps = max(24, int(rad * 8))
        for i in range(steps):
            a = 2*math.pi*i/steps
            self.circle(cx + rad*math.cos(a), cy + rad*math.sin(a), thick/2, col)
    def line(self, x1, y1, x2, y2, thick, col):
        # thick line as polygon + round caps
        dx = x2-x1; dy = y2-y1
        L = math.hypot(dx, dy)
        if L < 1e-6:
            self.circle(x1, y1, thick/2, col); return
        nx = -dy/L*thick/2; ny = dx/L*thick/2
        self.poly([(x1+nx, y1+ny), (x2+nx, y2+ny), (x2-nx, y2-ny), (x1-nx, y1-ny)], col)
        self.circle(x1, y1, thick/2, col)
        self.circle(x2, y2, thick/2, col)
    def polyline(self, pts, thick, col):
        for i in range(len(pts)-1):
            self.line(pts[i][0], pts[i][1], pts[i+1][0], pts[i+1][1], thick, col)
    def outline_rect(self, x, y, w, h, thick, col):
        self.line(x, y, x+w, y, thick, col); self.line(x+w, y, x+w, y+h, thick, col)
        self.line(x+w, y+h, x, y+h, thick, col); self.line(x, y+h, x, y, thick, col)
    def downsample(self):
        ow, oh = self.w//SS, self.h//SS
        out = bytearray(ow*oh*3)
        for y in range(oh):
            for x in range(ow):
                r = g = b = 0
                for dy in range(SS):
                    base = ((y*SS+dy)*self.w + x*SS)*3
                    for dx in range(SS):
                        i = base + dx*3
                        r += self.buf[i]; g += self.buf[i+1]; b += self.buf[i+2]
                o = (y*ow+x)*3; n = SS*SS
                out[o] = r//n; out[o+1] = g//n; out[o+2] = b//n
        return ow, oh, out

def write_png(path, w, h, rgb):
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t+d) & 0xffffffff)
    raw = bytearray()
    stride = w*3
    for y in range(h):
        raw.append(0)
        raw += rgb[y*stride:(y+1)*stride]
    data = b"\x89PNG\r\n\x1a\n"
    data += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    data += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    data += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(data)

# ---- stroke font: glyph = (advance, [stroke,...]); coords x:0..6, y:0 cap-top .. 10 baseline, desc 13
def S(*pts):
    return list(pts)

GLYPH = {}
def defg(ch, adv, strokes):
    GLYPH[ch] = (adv, strokes)

defg('A', 6.6, [S((0.3,10),(3,0),(5.7,10)), S((1.5,6.8),(4.5,6.8))])
defg('B', 6.2, [S((0.6,0),(0.6,10)), S((0.6,0),(3.6,0),(5.0,1.6),(5.0,3.4),(3.6,5),(0.6,5)), S((0.6,5),(4.0,5),(5.4,6.7),(5.4,8.3),(4.0,10),(0.6,10))])
defg('C', 6.4, [S((5.6,2.2),(4.2,0.4),(2.4,0.2),(0.8,2.2),(0.5,5),(0.8,7.8),(2.4,9.8),(4.2,9.6),(5.6,7.8))])
defg('D', 6.6, [S((0.6,0),(0.6,10)), S((0.6,0),(3.4,0),(5.6,2.5),(5.8,5),(5.6,7.5),(3.4,10),(0.6,10))])
defg('E', 5.8, [S((5.2,0),(0.6,0),(0.6,10),(5.2,10)), S((0.6,5),(4.2,5))])
defg('F', 5.4, [S((5.2,0),(0.6,0),(0.6,10)), S((0.6,4.8),(4.2,4.8))])
defg('G', 6.8, [S((5.8,2.2),(4.2,0.4),(2.4,0.2),(0.8,2.2),(0.5,5),(0.8,7.8),(2.4,9.8),(4.4,9.8),(5.9,8.2),(5.9,5.6),(3.6,5.6))])
defg('H', 6.6, [S((0.6,0),(0.6,10)), S((5.4,0),(5.4,10)), S((0.6,5),(5.4,5))])
defg('I', 3.4, [S((1.7,0),(1.7,10)), S((0.5,0),(2.9,0)), S((0.5,10),(2.9,10))])
defg('J', 5.6, [S((5.0,0),(5.0,7.6),(3.8,9.8),(1.6,9.8),(0.5,8.0))])
defg('K', 6.4, [S((0.6,0),(0.6,10)), S((5.6,0),(0.8,5.4)), S((2.2,4.2),(5.8,10))])
defg('L', 5.4, [S((0.6,0),(0.6,10),(5.2,10))])
defg('M', 7.6, [S((0.4,10),(0.4,0),(3.4,6.4),(6.4,0),(6.4,10))])
defg('N', 6.8, [S((0.6,10),(0.6,0),(5.6,10),(5.6,0))])
defg('O', 6.8, [S((3.2,0.2),(1.2,1.2),(0.5,3.4),(0.5,6.6),(1.2,8.8),(3.2,9.8),(5.2,8.8),(5.9,6.6),(5.9,3.4),(5.2,1.2),(3.2,0.2))])
defg('P', 6.2, [S((0.6,10),(0.6,0),(3.8,0),(5.4,1.8),(5.4,3.8),(3.8,5.4),(0.6,5.4))])
defg('Q', 6.8, [S((3.2,0.2),(1.2,1.2),(0.5,3.4),(0.5,6.6),(1.2,8.8),(3.2,9.8),(5.2,8.8),(5.9,6.6),(5.9,3.4),(5.2,1.2),(3.2,0.2)), S((3.6,7.0),(6.0,10.2))])
defg('R', 6.4, [S((0.6,10),(0.6,0),(3.8,0),(5.4,1.8),(5.4,3.8),(3.8,5.4),(0.6,5.4)), S((3.2,5.4),(5.8,10))])
defg('S', 6.0, [S((5.4,2.0),(3.8,0.3),(1.8,0.5),(0.8,2.2),(1.4,4.2),(4.4,5.8),(5.2,7.8),(4.2,9.7),(2.0,9.7),(0.6,8.2))])
defg('T', 6.2, [S((0.4,0),(5.8,0)), S((3.1,0),(3.1,10))])
defg('U', 6.6, [S((0.6,0),(0.6,7.4),(1.8,9.7),(4.2,9.7),(5.4,7.4),(5.4,0))])
defg('V', 6.4, [S((0.4,0),(3.1,10),(5.8,0))])
defg('W', 8.0, [S((0.3,0),(1.8,10),(3.7,3.2),(5.6,10),(7.1,0))])
defg('X', 6.2, [S((0.4,0),(5.6,10)), S((5.6,0),(0.4,10))])
defg('Y', 6.2, [S((0.4,0),(3.1,4.6),(5.8,0)), S((3.1,4.6),(3.1,10))])
defg('Z', 6.0, [S((0.5,0),(5.5,0),(0.5,10),(5.5,10))])
defg('0', 6.2, [S((3.0,0.2),(1.2,1.4),(0.7,4.0),(0.7,6.0),(1.2,8.6),(3.0,9.8),(4.8,8.6),(5.3,6.0),(5.3,4.0),(4.8,1.4),(3.0,0.2))])
defg('1', 5.4, [S((1.4,2.0),(3.2,0.3),(3.2,10)), S((1.2,10),(5.0,10))])
defg('2', 6.0, [S((0.8,2.4),(2.0,0.4),(4.0,0.4),(5.2,2.2),(4.6,4.4),(0.7,10),(5.4,10))])
defg('3', 6.0, [S((0.9,1.8),(2.4,0.3),(4.2,0.8),(4.6,2.8),(3.4,4.6),(2.0,4.8)), S((3.4,4.6),(4.8,6.2),(4.6,8.6),(2.8,9.8),(0.9,8.4))])
defg('4', 6.2, [S((4.2,10),(4.2,0),(0.4,7.0),(5.8,7.0))])
defg('5', 6.0, [S((5.2,0),(1.0,0),(0.9,4.2),(3.6,4.0),(5.2,5.8),(5.0,8.4),(3.0,9.8),(0.9,8.6))])
defg('6', 6.2, [S((4.8,1.6),(2.6,0.4),(1.0,2.4),(0.7,5.6),(1.6,8.8),(3.4,9.8),(5.2,8.4),(5.4,6.0),(4.0,4.4),(1.4,4.8))])
defg('7', 5.8, [S((0.5,0),(5.4,0),(2.4,10))])
defg('8', 6.2, [S((3.0,4.8),(1.4,3.6),(1.5,1.6),(3.0,0.3),(4.5,1.6),(4.6,3.6),(3.0,4.8),(4.8,6.2),(4.7,8.6),(3.0,9.8),(1.3,8.6),(1.2,6.2),(3.0,4.8))])
defg('9', 6.2, [S((1.4,8.4),(3.4,9.6),(5.0,7.6),(5.3,4.4),(4.4,1.2),(2.6,0.2),(0.8,1.6),(0.6,4.0),(2.0,5.6),(4.6,5.2))])

defg('a', 5.6, [S((4.6,3.2),(3.0,2.9),(1.2,3.6),(0.7,6.0),(1.2,8.6),(3.0,9.9),(4.6,9.4)), S((4.6,3.2),(4.6,10))])
defg('b', 5.6, [S((0.8,0),(0.8,10)), S((0.8,6.4),(2.8,3.4),(4.6,4.2),(4.8,7.4),(3.2,9.9),(0.8,9.6))])
defg('c', 5.0, [S((4.8,4.4),(3.4,3.1),(1.6,3.4),(0.7,5.4),(0.8,7.8),(2.2,9.7),(4.0,9.6),(4.9,8.6))])
defg('d', 5.6, [S((4.6,0),(4.6,10)), S((4.6,6.4),(2.8,3.4),(1.0,4.2),(0.8,7.4),(2.4,9.9),(4.6,9.6))])
defg('e', 5.2, [S((0.7,6.2),(4.6,6.2),(4.4,4.4),(3.0,3.1),(1.4,3.6),(0.7,5.6),(0.9,8.0),(2.4,9.8),(4.2,9.6),(4.8,8.6))])
defg('f', 3.6, [S((3.2,1.2),(2.0,0.4),(1.4,1.6),(1.4,10)), S((0.4,4.4),(3.2,4.4))])
defg('g', 5.6, [S((4.6,3.2),(3.0,2.9),(1.2,3.6),(0.7,6.0),(1.2,8.6),(3.0,9.9),(4.6,9.4)), S((4.6,3.2),(4.6,10.6),(3.6,12.6),(1.4,12.4),(0.6,11.2))])
defg('h', 5.6, [S((0.8,0),(0.8,10)), S((0.8,5.6),(2.8,3.2),(4.6,4.0),(4.6,10))])
defg('i', 2.8, [S((1.4,3.2),(1.4,10)), S((1.4,0.6),(1.4,1.4))])
defg('j', 3.0, [S((2.2,3.2),(2.2,10.8),(1.2,12.6),(0.2,11.6)), S((2.2,0.6),(2.2,1.4))])
defg('k', 5.2, [S((0.8,0),(0.8,10)), S((4.6,3.2),(1.0,6.4)), S((2.0,5.2),(4.8,10))])
defg('l', 2.8, [S((1.4,0),(1.4,10))])
defg('m', 8.2, [S((0.7,10),(0.7,3.2)), S((0.7,5.4),(2.4,3.2),(3.8,4.0),(3.8,10)), S((3.8,5.4),(5.6,3.2),(7.0,4.0),(7.0,10))])
defg('n', 5.6, [S((0.7,10),(0.7,3.2)), S((0.7,5.4),(2.7,3.2),(4.5,4.0),(4.5,10))])
defg('o', 5.6, [S((2.7,3.0),(1.1,3.8),(0.7,6.0),(1.1,8.6),(2.7,9.9),(4.3,8.6),(4.7,6.0),(4.3,3.8),(2.7,3.0))])
defg('p', 5.6, [S((0.8,13),(0.8,3.2)), S((0.8,6.4),(2.8,3.4),(4.6,4.2),(4.8,7.4),(3.2,9.9),(0.8,9.6))])
defg('q', 5.6, [S((4.6,13),(4.6,3.2)), S((4.6,6.4),(2.8,3.4),(1.0,4.2),(0.8,7.4),(2.4,9.9),(4.6,9.6))])
defg('r', 4.2, [S((0.7,10),(0.7,3.2)), S((0.7,5.6),(2.2,3.4),(3.8,3.4))])
defg('s', 4.8, [S((4.4,4.2),(3.2,3.1),(1.6,3.4),(1.0,5.0),(2.2,6.4),(4.0,7.2),(4.4,8.8),(3.0,9.9),(1.2,9.4),(0.7,8.4))])
defg('t', 3.8, [S((1.8,1.2),(1.8,8.4),(2.8,9.8),(3.6,9.4)), S((0.4,4.2),(3.4,4.2))])
defg('u', 5.6, [S((0.7,3.2),(0.7,7.8),(2.0,9.9),(3.8,9.6),(4.6,8.0)), S((4.6,3.2),(4.6,10))])
defg('v', 5.2, [S((0.4,3.2),(2.6,10),(4.8,3.2))])
defg('w', 7.4, [S((0.3,3.2),(1.6,10),(3.2,5.0),(4.8,10),(6.4,3.2))])
defg('x', 5.0, [S((0.4,3.2),(4.4,10)), S((4.4,3.2),(0.4,10))])
defg('y', 5.2, [S((0.4,3.2),(2.6,8.2),(4.8,3.2)), S((2.6,8.2),(1.8,12.4),(0.6,12.8))])
defg('z', 4.8, [S((0.5,3.2),(4.3,3.2),(0.5,10),(4.3,10))])
defg(' ', 3.2, [])
defg('.', 2.6, [S((1.3,9.2),(1.3,10))])
defg(',', 2.8, [S((1.6,9.0),(1.0,11.0))])
defg(':', 2.8, [S((1.4,4.2),(1.4,5.0)), S((1.4,9.0),(1.4,9.8))])
defg(';', 2.8, [S((1.4,4.2),(1.4,5.0)), S((1.6,9.0),(1.0,11.0))])
defg('-', 4.0, [S((0.5,5.4),(3.5,5.4))])
defg('—', 6.0, [S((0.3,5.4),(5.7,5.4))])
defg('–', 4.6, [S((0.3,5.4),(4.3,5.4))])
defg('/', 4.6, [S((3.8,0),(0.8,10))])
defg('(', 3.6, [S((2.8,0.4),(1.4,2.4),(1.0,5),(1.4,7.6),(2.8,9.6))])
defg(')', 3.6, [S((0.8,0.4),(2.2,2.4),(2.6,5),(2.2,7.6),(0.8,9.6))])
defg('$', 6.0, [S((4.8,2.0),(3.4,0.4),(1.8,0.6),(1.0,2.4),(2.2,4.4),(4.2,5.6),(4.8,7.6),(3.4,9.6),(1.6,9.4),(0.8,8.0)), S((3.0,0),(3.0,10))])
defg('%', 7.4, [S((1.8,0.6),(0.6,1.8),(0.8,3.6),(2.0,4.2),(3.0,3.0),(2.8,1.2),(1.8,0.6)), S((5.8,0.4),(1.2,9.6)), S((5.6,5.8),(4.4,7.0),(4.6,8.8),(5.8,9.4),(6.8,8.2),(6.6,6.4),(5.6,5.8))])
defg('+', 5.0, [S((2.5,2.4),(2.5,7.6)), S((0.4,5),(4.6,5))])
defg('=', 5.0, [S((0.4,3.8),(4.6,3.8)), S((0.4,6.4),(4.6,6.4))])
defg('!', 2.8, [S((1.4,0.4),(1.4,7.2)), S((1.4,9.2),(1.4,10))])
defg('?', 5.6, [S((0.9,2.2),(2.2,0.4),(4.0,0.8),(4.6,2.8),(3.4,4.8),(2.7,5.8),(2.7,7.4)), S((2.7,9.2),(2.7,10))])
defg("'", 2.6, [S((1.5,0.4),(1.1,2.6))])
defg('"', 3.6, [S((1.1,0.4),(0.8,2.6)), S((2.7,0.4),(2.4,2.6))])
defg('·', 2.8, [S((1.4,5.0),(1.4,5.8))])
defg('•', 3.0, [S((1.5,4.6),(1.5,6.0))])
defg('→', 6.4, [S((0.4,5),(5.6,5)), S((3.8,2.8),(5.8,5),(3.8,7.2))])
defg('½', 5.4, [S((0.4,3.4),(1.6,1.8),(1.6,6.2)), S((4.2,1.6),(1.2,8.6)), S((2.8,5.6),(3.8,4.4),(4.9,5.0),(4.7,6.8),(2.9,8.6),(5.0,8.6))])
defg('−', 4.0, [S((0.5,5.4),(3.5,5.4))])
defg('×', 4.6, [S((0.6,3.0),(4.0,7.4)), S((4.0,3.0),(0.6,7.4))])
defg('°', 3.4, [S((1.7,0.4),(0.7,1.2),(0.7,2.6),(1.7,3.4),(2.7,2.6),(2.7,1.2),(1.7,0.4))])
defg('Á', 6.6, [S((0.3,10),(3,0),(5.7,10)), S((1.5,6.8),(4.5,6.8)), S((3.4,-1.4),(4.6,-2.4))])
defg('É', 5.8, [S((5.2,0),(0.6,0),(0.6,10),(5.2,10)), S((0.6,5),(4.2,5)), S((2.8,-1.4),(4.0,-2.4))])
defg('á', 5.6, [S((4.6,3.2),(3.0,2.9),(1.2,3.6),(0.7,6.0),(1.2,8.6),(3.0,9.9),(4.6,9.4)), S((4.6,3.2),(4.6,10)), S((2.6,1.4),(3.8,0.4))])

def text_w(s, size, bold=False, tracking=0.0):
    sc = size / 10.0
    w = 0.0
    for ch in s:
        adv, _ = GLYPH.get(ch, GLYPH.get(ch.upper(), (5.0, [])))
        w += adv * sc + tracking
    return w

def draw_text(cv, s, x, y, size, col, bold=False, align='left', italic=0.0, tracking=0.0, serif=False):
    """y = baseline. size = cap-height px."""
    sc = size / 10.0
    thick = max(0.7, size * (0.16 if bold else 0.11))
    if size >= 30:
        thick = size * (0.13 if bold else 0.10)
    tw = text_w(s, size, bold, tracking)
    if align == 'center':
        x = x - tw/2
    elif align == 'right':
        x = x - tw
    cx = x
    for ch in s:
        adv, strokes = GLYPH.get(ch, GLYPH.get(ch.upper(), (5.0, [])))
        for st in strokes:
            pts = []
            for (gx, gy) in st:
                px = cx + gx*sc + italic*(10-gy)*sc*0.35
                py = y - (10-gy)*sc
                pts.append((px, py))
            if len(pts) == 1:
                cv.circle(pts[0][0], pts[0][1], thick*0.6, col)
            elif len(pts) >= 2:
                cv.polyline(pts, thick, col)
            if serif and ch.isupper() and len(st) >= 2:
                pass
        cx += adv*sc + tracking
    return tw

def wrap(s, size, maxw, bold=False):
    words = s.split()
    lines = []; cur = ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if text_w(t, size, bold) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines

def draw_wrapped(cv, s, x, y, size, col, maxw, leading, bold=False, maxlines=99, align='left'):
    lines = wrap(s, size, maxw, bold)[:maxlines]
    for i, ln in enumerate(lines):
        if align == 'center':
            draw_text(cv, ln, x+maxw/2, y+i*leading, size, col, bold, align='center')
        else:
            draw_text(cv, ln, x, y+i*leading, size, col, bold)
    return len(lines)

def fit_size(s, maxw, base, bold=False, floor=10.5):
    sz = base
    while sz > floor and text_w(s, sz, bold) > maxw:
        sz -= 0.5
    return sz

def box3d(cv, x, y, w, h, d, top, front, side):
    # isometric-ish box: front rect, top parallelogram, side
    cv.poly([(x, y), (x+d, y-d*0.55), (x+w+d, y-d*0.55), (x+w, y)], top)
    cv.poly([(x+w, y), (x+w+d, y-d*0.55), (x+w+d, y+h-d*0.55), (x+w, y+h)], side)
    cv.rect(x, y, w, h, front)

def shadow(cv, x, y, w, h):
    cv.rect(x+3, y+3, w, h, C(205, 195, 172))

SKY = C(186, 214, 235); SEA = C(52, 110, 160); SEA2 = C(38, 86, 130)
SAND = C(222, 196, 140); SAND2 = C(190, 160, 105); GREEN = C(86, 150, 84); GREEN2 = C(60, 115, 60)
GOLD = C(230, 170, 40); GOLD2 = C(190, 130, 25); DARK = C(35, 38, 48)

def chip(cv, x, y, n):
    cv.circle(x+11, y+11, 10, RED)
    cv.ring(x+11, y+11, 10, 1.6, WHITE)
    draw_text(cv, str(n), x+11, y+15.5, 11, WHITE, bold=True, align='center')

def art_frame(cv, x, y, w, h, bg):
    cv.rect(x, y, w, h, bg)
    cv.outline_rect(x, y, w, h, 1.4, C(90, 80, 64))

def art_lead1(cv, x, y, w, h):
    art_frame(cv, x, y, w, h, SEA)
    # land masses top (Iran) and bottom (Oman) leaving strait
    cv.poly([(x,y),(x+w*0.62,y),(x+w*0.52,y+h*0.42),(x+w*0.28,y+h*0.34),(x,y+h*0.30)], SAND)
    cv.poly([(x,y+h*0.72),(x+w*0.40,y+h*0.66),(x+w*0.58,y+h),(x,y+h)], SAND2)
    cv.poly([(x+w*0.78,y+h*0.62),(x+w,y+h*0.55),(x+w,y+h),(x+w*0.86,y+h)], SAND)
    # tankers
    for tx in (x+w*0.60, x+w*0.80):
        cv.rect(tx, y+h*0.52, 30, 7, DARK); cv.rect(tx+4, y+h*0.52-5, 8, 5, C(200,60,50))
    # drone boat
    bx, by = x+w*0.44, y+h*0.58
    cv.poly([(bx,by),(bx+26,by),(bx+20,by+7),(bx+5,by+7)], C(240,240,240))
    cv.rect(bx+9, by-6, 8, 6, RED)
    # parachute + pilot
    px, py = x+w*0.34, y+h*0.30
    cv.poly([(px-14,py),(px+14,py),(px,py-10)], C(245,245,245))
    cv.line(px-10, py, px, py+12, 1.2, INK); cv.line(px+10, py, px, py+12, 1.2, INK)
    cv.circle(px, py+15, 3.2, INK)
    # F-16 silhouette
    fx, fy = x+w*0.66, y+14
    cv.poly([(fx,fy),(fx+34,fy+4),(fx+26,fy+9),(fx+8,fy+8)], DARK)
    cv.poly([(fx+10,fy+7),(fx+2,fy+14),(fx+16,fy+9)], DARK)
    cv.circle(fx+22, fy+4, 2.4, C(140,200,240))
    draw_text(cv, 'HORMUZ', x+w-6, y+13, 10.5, WHITE, bold=True, align='right')

def art_lead2(cv, x, y, w, h):
    art_frame(cv, x, y, w, h, C(30, 34, 52))
    # bars: +90k tall green, -6k below zero red
    base = y+h*0.62
    cv.line(x+10, base, x+w-10, base, 1.4, WHITE)
    box3d(cv, x+18, base-26, 30, 26, 6, C(120,200,130), GREEN, GREEN2)
    draw_text(cv, '+90K', x+52, base-30, 10.5, WHITE, bold=True, align='center')
    box3d(cv, x+66, base, 30, 14, 6, C(240,120,110), RED, C(140,20,20))
    draw_text(cv, '-6K', x+81, base+24, 10.5, C(255,150,140), bold=True, align='center')
    # cracked chip
    cx0, cy0 = x+w*0.52, y+14
    cv.rect(cx0, cy0, 34, 30, C(70, 160, 90)); cv.outline_rect(cx0, cy0, 34, 30, 1.6, WHITE)
    cv.polyline([(cx0+4,cy0+2),(cx0+16,cy0+14),(cx0+12,cy0+22),(cx0+26,cy0+28)], 2.0, C(20,30,20))
    draw_text(cv, 'AI', cx0+17, cy0+20, 13, WHITE, bold=True, align='center')
    # BTC coin falling
    kx, ky = x+w*0.82, y+h*0.34
    cv.circle(kx, ky, 15, GOLD); cv.ring(kx, ky, 15, 2.0, GOLD2)
    draw_text(cv, 'B', kx, ky+5.5, 16, C(90,55,0), bold=True, align='center')
    cv.line(kx+10, ky+14, kx+18, ky+26, 2.6, RED)
    cv.poly([(kx+18,ky+26),(kx+10,ky+22),(kx+22,ky+18)], RED)
    draw_text(cv, '$44,077', x+w-6, y+h-5, 11, GOLD, bold=True, align='right')

def art_lead3(cv, x, y, w, h):
    art_frame(cv, x, y, w, h, SKY)
    # isometric highland terrain
    cv.poly([(x,y+h),(x+w*0.30,y+h*0.38),(x+w*0.55,y+h*0.62),(x+w*0.42,y+h)], GREEN2)
    cv.poly([(x+w*0.30,y+h*0.38),(x+w*0.62,y+h*0.20),(x+w,y+h*0.55),(x+w*0.55,y+h*0.62)], GREEN)
    cv.poly([(x+w*0.55,y+h*0.62),(x+w,y+h*0.55),(x+w,y+h),(x+w*0.42,y+h)], C(70,130,70))
    # houses
    for hx, hy in ((x+w*0.36,y+h*0.52),(x+w*0.50,y+h*0.46),(x+w*0.64,y+h*0.50)):
        cv.rect(hx, hy, 14, 9, C(150,100,60)); cv.poly([(hx-2,hy),(hx+7,hy-7),(hx+16,hy)], C(120,50,40))
    # toll bars
    bx = x+w*0.70
    for i,(lab,val,hh) in enumerate((('62',62,30),('69',69,34),('11,111',11111,12))):
        xx = bx+i*30
        cv.rect(xx, y+h-6-hh, 20, hh, RED if i==0 else C(220,120,60) if i==1 else C(60,60,70))
        draw_text(cv, lab, xx+10, y+h-8-hh, 10.5, INK, bold=True, align='center')
    draw_text(cv, 'WAMENA', x+6, y+h-5, 10.5, WHITE, bold=True)

def g_kyiv(cv, x, y, w, h):
    art_frame(cv, x, y, w, h, C(40,48,70))
    cv.rect(x, y+h-12, w, 12, SEA2)
    for i in range(3):
        bx = x+16+i*44
        cv.rect(bx, y+h-34, 26, 22, C(150,145,135))
        for r in range(2):
            for c in range(3):
                cv.rect(bx+4+c*7, y+h-30+r*8, 4, 5, GOLD)
    for mx in (x+34, x+96):
        cv.polyline([(mx,y+4),(mx+18,y+18),(mx+24,y+h-32)], 2.0, C(255,150,80))
        cv.circle(mx+24, y+h-32, 5, C(255,120,60))
    draw_text(cv, '2 DEAD', x+w-5, y+12, 10.5, WHITE, bold=True, align='right')

def g_reko(cv, x, y, w, h):
    art_frame(cv, x, y, w, h, C(235,205,155))
    cv.poly([(x,y+h),(x+w*0.4,y+h*0.45),(x+w,y+h*0.6),(x+w,y+h)], SAND2)
    cv.rect(x+14, y+h-26, 44, 16, C(120,90,60))
    cv.poly([(x+14,y+h-26),(x+36,y+h-34),(x+58,y+h-26)], C(90,60,40))
    # truck
    cv.rect(x+w-58, y+h-22, 34, 12, C(180,110,50)); cv.circle(x+w-48, y+h-8, 4.5, DARK); cv.circle(x+w-32, y+h-8, 4.5, DARK)
    cv.circle(x+w-41, y+h-17, 6, GOLD2)
    # helicopter
    hx, hy = x+w*0.55, y+12
    cv.rect(hx, hy, 22, 8, DARK); cv.line(hx-12, hy-3, hx+34, hy-3, 2.0, DARK)
    draw_text(cv, 'Cu Au', x+6, y+12, 10.5, C(120,70,20), bold=True)

def g_sarov(cv, x, y, w, h):
    art_frame(cv, x, y, w, h, C(210,225,240))
    cv.rect(x, y+h-10, w, 10, WHITE)
    cv.poly([(x+40,y+h-10),(x+62,y+16),(x+84,y+h-10)], C(160,165,175))
    cv.circle(x+62, y+16, 9, C(180,185,195))
    cv.circle(x+100, y+16, 11, C(255,140,60)); cv.circle(x+108, y+10, 8, C(255,180,90))
    cv.rect(x+w-52, y+h-26, 44, 16, WHITE); cv.outline_rect(x+w-52, y+h-26, 44, 16, 1.2, GREEN2)
    draw_text(cv, 'RAD OK', x+w-30, y+h-15, 10.5, GREEN2, bold=True, align='center')
    draw_text(cv, '5 DEAD', x+6, y+h-4, 10.5, RED, bold=True)

def g_tunisia(cv, x, y, w, h):
    art_frame(cv, x, y, w, h, SEA)
    for i in range(4):
        cv.polyline([(x+8+i*38,y+h-8),(x+20+i*38,y+h-13),(x+32+i*38,y+h-8)], 1.8, WHITE)
    bx, by = x+w*0.32, y+h*0.44
    cv.poly([(bx,by),(bx+62,by+4),(bx+48,by+13),(bx+12,by+13)], C(90,60,40))
    cv.line(bx+30, by, bx+30, by-16, 2.0, DARK)
    for i in range(5):
        cv.circle(bx+12+i*10, by-3, 3.0, C(240,200,150))
    cv.circle(x+w-24, y+14, 9, WHITE); cv.circle(x+w-24, y+14, 5, RED)
    draw_text(cv, '23 DEAD', x+6, y+h-4, 10.5, WHITE, bold=True)

def g_havana(cv, x, y, w, h):
    art_frame(cv, x, y, w, h, SKY)
    cv.rect(x, y+h-12, w, 12, SAND)
    cv.rect(x+w*0.62, y+h-30, 16, 18, C(220,215,200)); cv.poly([(x+w*0.62-3,y+h-30),(x+w*0.62+8,y+h-40),(x+w*0.62+19,y+h-30)], C(160,140,110))
    fx, fy = x+22, y+12
    cv.poly([(fx,fy),(fx+36,fy+3),(fx+28,fy+8),(fx+8,fy+7)], C(90,100,120)); cv.polyline([(fx,fy),(fx+36,fy+3),(fx+28,fy+8),(fx+8,fy+7),(fx,fy)], 1.4, DARK)
    for i in range(7):
        cv.rect(fx+8+i*11, fy+14+(i%3)*6, 6, 4, WHITE)
    draw_text(cv, 'FREE VOTE', x+w-5, y+12, 10.5, RED, bold=True, align='right')

def g_knesset(cv, x, y, w, h):
    art_frame(cv, x, y, w, h, C(245,242,235))
    base = y+h-8
    cv.line(x+8, base-24, x+w-8, base-24, 1.8, RED)
    draw_text(cv, '61', x+w-12, base-27, 10.5, RED, bold=True, align='center')
    cv.rect(x+18, base-20, 34, 20, C(50,90,180)); cv.rect(x+62, base-19, 34, 19, C(150,150,155))
    cv.rect(x+106, base-8, 22, 8, GOLD)
    draw_text(cv, '48', x+35, base-23, 12, C(50,90,180), bold=True, align='center')
    draw_text(cv, '46', x+79, base-22, 12, C(110,110,115), bold=True, align='center')
    draw_text(cv, 'UTJ 7', x+117, base-11, 10.5, C(140,95,0), bold=True, align='center')

def g_caracas(cv, x, y, w, h):
    art_frame(cv, x, y, w, h, C(230,240,250))
    cv.rect(x+14, y+8, 58, 11, C(240,200,40)); cv.rect(x+14, y+19, 58, 11, C(40,90,180)); cv.rect(x+14, y+30, 58, 10, C(200,40,40))
    for i in range(5):
        cv.circle(x+28+i*9, y+24, 1.8, WHITE)
    cv.line(x+14, y+8, x+14, y+h-4, 2.2, DARK)
    cv.rect(x+w-52, y+14, 40, 24, WHITE); cv.outline_rect(x+w-52, y+14, 40, 24, 1.4, DARK)
    draw_text(cv, '2027', x+w-32, y+30, 13, RED, bold=True, align='center')
    draw_text(cv, 'VOTE', x+w-32, y+h-3, 10.5, DARK, bold=True, align='center')

def g_nz(cv, x, y, w, h):
    art_frame(cv, x, y, w, h, C(240,244,238))
    cv.rect(x+26, y+8, 34, 20, WHITE); cv.outline_rect(x+26, y+8, 34, 20, 1.3, DARK)
    draw_text(cv, '19,863', x+43, y+22, 10.5, RED, bold=True, align='center')
    # seat row: filled + one empty
    for i in range(8):
        col = C(200,40,40) if i < 4 else C(50,90,180) if i < 7 else C(210,210,210)
        cv.rect(x+66+i*12, y+14, 9, 12, col)
    draw_text(cv, '-1 SEAT', x+w-5, y+h-4, 10.5, DARK, bold=True, align='right')
    draw_text(cv, 'LABOUR HOLDS', x+6, y+h-4, 10.5, C(200,40,40), bold=True)

def g_chess(cv, x, y, w, h):
    art_frame(cv, x, y, w, h, C(245,240,230))
    bx, by, s = x+14, y+7, 9
    for r in range(4):
        for c in range(5):
            cv.rect(bx+c*s, by+r*s, s, s, C(90,60,40) if (r+c)%2 else C(240,230,210))
    draw_text(cv, '5.5-3.5', x+w-5, y+16, 14, INK, bold=True, align='right')
    draw_text(cv, 'GAME 9 DRAW', x+w-5, y+30, 10.5, GREY, bold=True, align='right')
    cv.circle(x+w-14, y+h-9, 6, WHITE); cv.ring(x+w-14, y+h-9, 6, 1.4, DARK)
    cv.line(x+w-14, y+h-9, x+w-14, y+h-14, 1.4, RED)

def g_myanmar(cv, x, y, w, h):
    art_frame(cv, x, y, w, h, C(250,238,210))
    cv.poly([(x+16,y+h-6),(x+30,y+8),(x+44,y+h-6)], GOLD)
    cv.rect(x+27, y+2, 6, 8, GOLD2)
    for i in range(5):
        mx = x+62+i*16
        cv.circle(mx, y+h-18, 4, C(180,120,80))
        cv.rect(mx-5, y+h-14, 10, 12, C(220,120,30))
    cv.rect(x+w-46, y+6, 38, 12, WHITE); cv.outline_rect(x+w-46, y+6, 38, 12, 1.2, RED)
    draw_text(cv, 'ICJ NO', x+w-27, y+15.5, 10.5, RED, bold=True, align='center')

# ---- world landmass: rows lat 72..-55, cols lon -180..180 (96x34 grid, '#' = land)
LAND = [
"....................................####........................................",
"....########....................###############...............................",
"..##############...............####################..........###...............",
".################.............#######################......#######..##.........",
"..#################...........########################...#############........",
"...################..........#########################.################.......",
"....###############..........##########################################.......",
".....##############...........######################.##################.......",
"......############.............####################..#################........",
".......##########...............#################....################.........",
"........########.................###############......##############..........",
".........#######..................#############........############...........",
"..........######...................###########..........##########............",
"...........#####....................#########............########.............",
"...........####......................#######..............######..............",
"...........###........................#####................####...............",
"...........##..........................###..................##................",
"...........##...........................##......................................",
"...........#............................#.......................................",
"...........#....................................................................",
"..........##....................................................................",
"..........##....................................................................",
"..........#.....................................................................",
"..........#.....................................................................",
"..........#.....................................................................",
"...............................................................................",
"...............................................................................",
"...............................................................................",
"...............................................................................",
"...............................................................................",
"...............................................................................",
"...............................................................................",
"...............................................................................",
"...............................................................................",
]
# The rows above are schematic; continents refined by explicit shapes in draw_map.
PINS = [
(1,"Hormuz",26.56,56.25),(2,"Washington",38.89,-77.03),(3,"Wamena",-4.10,138.95),
(4,"Kyiv",50.45,30.52),(5,"Reko Diq",29.00,61.80),(6,"Sarov",54.92,43.32),
(7,"Mahdia",35.50,11.06),(8,"Havana",23.11,-82.36),(9,"Jerusalem",31.77,35.21),
(10,"Caracas",10.48,-66.90),(11,"Wellington",-41.28,174.77),(12,"Geneva",46.20,6.14),
(13,"Yangon",16.80,96.16),(14,"Tokyo",35.68,139.69),(15,"London",51.51,-0.13),
(16,"New York",40.71,-74.00),(17,"Fort Hood",31.13,-97.73),(18,"Greenbelt",38.99,-76.88),
(19,"Seoul",37.56,126.97),(20,"Daraa",32.62,36.10),(21,"Geneva",46.20,6.14),
(22,"Paris",48.85,2.35),(23,"Madrid",40.41,-3.70),(24,"Antananarivo",-18.91,47.52),
(25,"Khartoum",15.50,32.56),(26,"Gqeberha",-33.96,25.60),(27,"York",53.96,-1.08),
(28,"Santa Clara",37.35,-121.95),(29,"San Francisco",37.77,-122.41),(30,"Seoul",37.56,126.97),
(31,"Singapore",1.35,103.82),(32,"Khasab",26.16,56.24),(33,"Hormuz",26.56,56.25),
(34,"Jayapura",-2.53,140.70),(35,"Geneva",46.20,6.14),(36,"Summerland Key",24.66,-81.45),
]
LEGEND = ["Hormuz F-16","US jobs","Papua","Kyiv","Reko Diq","Sarov","Tunisia","Havana","Jerusalem",
"Caracas","Wellington","Geneva chess","Yangon","Tokyo","London","New York","Fort Hood","Greenbelt",
"Seoul Yoon","Daraa","Geneva WEF","Paris OECD","Madrid","Madagascar","Khartoum","Gqeberha","York",
"Santa Clara","San Francisco","Seoul KOSPI","Singapore","Khasab","Hormuz drone","Jayapura","Geneva G10","Florida Keys"]

def lonlat_to_xy(lon, lat, mx, my, mw, mh):
    x = mx + (lon + 180) / 360.0 * mw
    y = my + (72 - lat) / 127.0 * mh
    return x, y

def draw_map(cv, mx, my, mw, mh):
    cv.rect(mx, my, mw, mh, C(214, 230, 240))
    cols, rows = 92, 33
    for r in range(rows):
        lat = 72 - (r + 0.5) * 127.0 / rows
        for c in range(cols):
            lon = -180 + (c + 0.5) * 360.0 / cols
            if is_land(lon, lat):
                x, y = lonlat_to_xy(lon, lat, mx, my, mw, mh)
                cv.circle(x, y, 1.7, C(110, 140, 110))
    pos = {}
    for (n, name, lat, lon) in PINS:
        pos[n] = lonlat_to_xy(lon, lat, mx, my, mw, mh)
    for n, (x, y) in pos.items():
        cv.circle(x, y, 2.0, RED)
    def disc(cx, cy, label, ax=None, ay=None, r=11):
        if ax is not None:
            cv.line(ax, ay, cx, cy, 1.0, RED)
        cv.circle(cx, cy, r, RED); cv.ring(cx, cy, r, 1.4, WHITE)
        sz = 11 if len(label) <= 2 else 10.5
        draw_text(cv, label, cx, cy+4.2, sz, WHITE, bold=True, align='center')
    # isolated discs offset into oceans/seas (Australia kept fully visible)
    iso = {3:(-6,-17), 8:(-14,12), 10:(2,-16), 11:(-17,-4), 13:(-16,6), 14:(20,-16),
           24:(-16,8), 25:(15,12), 26:(14,6), 31:(14,8), 34:(17,-14), 7:(-14,-8), 4:(-15,-12), 6:(16,-12)}
    for n, (dx, dy) in iso.items():
        x, y = pos[n]
        disc(x+dx, y+dy, str(n), x, y)
    jx, jy = pos[9]; disc(jx-15, jy+4, '9', jx, jy)
    dx_, dy_ = pos[20]; disc(dx_+15, dy_-6, '20', dx_, dy_)
    # Seoul shared pill (19+30) over Pacific east
    sx, sy = pos[19]
    cv.line(sx, sy, sx+20, sy+11, 1.0, RED)
    cv.rect(sx+3, sy+2, 34, 18, RED); cv.outline_rect(sx+3, sy+2, 34, 18, 1.4, WHITE)
    draw_text(cv, '19·30', sx+20, sy+15, 10.5, WHITE, bold=True, align='center')
    rx, ry = pos[5]; disc(rx-14, ry+14, '5', rx, ry)
    def callout(bx, by, bw, title, items, leaders, pitch=13):
        bh = 13 + len(items)*pitch + 3
        cv.rect(bx, by, bw, bh, WHITE)
        cv.outline_rect(bx, by, bw, bh, 1.3, NAVY)
        cv.rect(bx, by, bw, 13, NAVY)
        draw_text(cv, title, bx+4, by+10.5, 10.5, WHITE, bold=True)
        yy = by + 13
        for (lab, name) in items:
            yy += pitch
            cv.circle(bx+10, yy-4, 7, RED)
            draw_text(cv, lab, bx+10, yy-0.8, 10.5, WHITE, bold=True, align='center')
            draw_text(cv, name, bx+20, yy, 10.5, INK)
        for (ex, ey, ax, ay) in leaders:
            cv.line(ex, ey, ax, ay, 1.1, NAVY)
        return bh
    # US WEST over Pacific (left)
    wx, wy = pos[29]
    callout(mx+4, my+62, 96, 'US WEST', [('28','Santa Clara'),('29','San Francisco')],
            [(mx+100, my+74, wx, wy)])
    # EUROPE disc stack over North Atlantic (leaders east, no land covered)
    stack = [(27, 8), (15, 25), (22, 42), (23, 59)]
    for (n, cyoff) in stack:
        ax, ay = pos[n]
        disc(mx+202, my+cyoff, str(n), ax, ay, r=8.5)
    gx, gy = pos[12]
    cv.line(gx, gy, mx+210, my+74, 1.0, RED)
    cv.rect(mx+190, my+66, 42, 16, RED); cv.outline_rect(mx+190, my+66, 42, 16, 1.4, WHITE)
    draw_text(cv, '12·21·35', mx+211, my+78, 10.5, WHITE, bold=True, align='center')
    # US EAST disc-grid box in South Atlantic void (names in legend)
    nxx, nyy = pos[16]; wax, way = pos[2]
    bx, by = mx+186, my+84
    cv.rect(bx, by, 58, 64, WHITE); cv.outline_rect(bx, by, 58, 64, 1.3, NAVY)
    cv.rect(bx, by, 58, 13, NAVY)
    draw_text(cv, 'US EAST', bx+4, by+10.5, 10.5, WHITE, bold=True)
    for k, lab in enumerate(['2', '18', '16', '17', '36']):
        cx = bx + 15 + (k % 2) * 27; cy = by + 21 + (k // 2) * 17
        cv.circle(cx, cy, 8, RED)
        draw_text(cv, lab, cx, cy+3.8, 10.5, WHITE, bold=True, align='center')
    cv.line(bx+4, by+8, wax, way, 1.1, NAVY)
    cv.line(bx+4, by+20, nxx, nyy, 1.1, NAVY)
    # MIDEAST over Indian Ocean (clear of Australia/Madagascar)
    hx2, hy2 = pos[1]; kx2, ky2 = pos[32]
    callout(mx+296, my+94, 72, 'MIDEAST', [('1','Hormuz'),('33','Drone'),('32','Khasab')],
            [(mx+320, my+94, hx2, hy2), (mx+340, my+94, kx2, ky2)], pitch=12.5)
    cv.outline_rect(mx, my, mw, mh, 1.2, C(120, 130, 140))

def is_land(lon, lat):
    # coarse continent tests (lon,lat boxes/polys) - schematic but recognisable
    # North America
    if -168 < lon < -52 and 7 < lat < 72:
        if lon < -140 and lat < 55: return False
        if -98 < lon < -80 and 18 < lat < 29 and not (-82 < lon < -79 and lat > 24): return False
        if -86 < lon < -61 and 9 < lat < 22 and not (-85 < lon < -74 and 19 < lat < 24): return False
        if -125 < lon < -66 and lat < 32 and lon > -100 and lat < 18: return False
        if lon < -95 and lat < 20: return False
        if -95 < lon < -75 and 50 < lat < 63 and lon > -90 and lat < 58: return False
        return True
    # Greenland
    if -58 < lon < -20 and 59 < lat < 84: return True
    # South America
    if -82 < lon < -34 and -56 < lat < 12:
        if lon > -45 and lat < -22: return False
        if lon < -75 and lat < -5: return False
        return True
    # Africa
    if -18 < lon < 52 and -35 < lat < 37:
        if lon > 42 and lat > 12: return True
        if lon < -10 and lat < 5: return False
        return True
    # Madagascar
    if 43 < lon < 51 and -26 < lat < -12: return True
    # Europe
    if -11 < lon < 32 and 36 < lat < 71:
        if lon < -5 and lat < 44 and lon > -10: return True
        return True
    # Asia
    if 32 < lon < 180 and 5 < lat < 77:
        if 68 < lon < 90 and lat < 8: return False
        if 95 < lon < 105 and lat < 6: return False
        if lon > 130 and lat < 32 and lon < 145 and lat > 25: return True
        return True
    # SE Asia islands / Indonesia
    if 95 < lon < 141 and -11 < lat < 6: return True
    if 130 < lon < 150 and -9 < lat < -1: return True
    # Japan
    if 129 < lon < 146 and 31 < lat < 46: return True
    # UK
    if -6 < lon < 2 and 50 < lat < 59: return True
    # Australia
    if 113 < lon < 154 and -39 < lat < -10:
        if lon > 142 and lat > -12: return False
        return True
    # NZ
    if 166 < lon < 179 and -47 < lat < -34: return True
    # UK/Iceland etc
    if -25 < lon < -11 and 63 < lat < 67: return True
    return False

LEADS = [
 dict(n=1, art=art_lead1, date='MUSANDAM / STRAIT OF HORMUZ — MIDDLE EAST',
      head='F-16 down in Hormuz, pilot plucked from sea by drone boat',
      body='A U.S. F-16 went down near Hormuz on Friday; its pilot was rescued first by a drone boat, then by Air Force rescuers, CENTCOM said.',
      src='CNN · CENTCOM · WSJ'),
 dict(n=2, art=art_lead2, date='WASHINGTON / NEW YORK — AMERICAS',
      head='America loses jobs, AI cracks, Bitcoin plunges to $44,077',
      body='The U.S. lost 6,000 jobs in November vs a forecast 90,000 gain; unemployment 4.0%, BLS said. Nasdaq −2.37%, Nvidia $138.81. BTC $44,077.',
      src='REUTERS · BLS · WSJ · COINGECKO'),
 dict(n=3, art=art_lead3, date='WAMENA, HIGHLAND PAPUA — ASIA-PACIFIC',
      head='Papua unrest leaves 62 dead, 11,111 driven from homes',
      body='At least 62 died in Papua unrest, 39 in Wamena, police said Friday, with 69 injured and 11,111 displaced. Followed 1 Dec anniversary.',
      src='AP · REUTERS · INDONESIA POLICE'),
]
GRID = [
 dict(n=4, art=g_kyiv, date='KYIV — EUROPE', head='Ballistic missiles hit Kyiv: two dead, twelve wounded',
      body='2 dead, 11–12 wounded Fri evening, incl. two 16-year-olds.'),
 dict(n=5, art=g_reko, date='REKO DIQ — ASIA-PACIFIC', head='Militants seize hostages at Pakistan copper giant',
      body='Several hostages incl. foreigners seized. Rescue under way.'),
 dict(n=6, art=g_sarov, date='SAROV — EUROPE', head='Blast kills five at Russia\'s secret nuclear city',
      body='Charge self-detonated Thu. Radiation normal, officials said.'),
 dict(n=7, art=g_tunisia, date='MAHDIA — AFRICA', head='23 migrants drown off Tunisia, four of them children',
      body='23 dead incl. 4 children Fri off Mahdia. 14–15 rescued.'),
 dict(n=8, art=g_havana, date='HAVANA — AMERICAS', head='Mystery plane rains "free elections" leaflets on Havana',
      body='Leaflets demanded free elections Fri. Plane landed in Keys.'),
 dict(n=9, art=g_knesset, date='JERUSALEM — MIDDLE EAST', head='Eisenkot races Sunday deadline to replace Netanyahu',
      body='Bloc holds 48 of 120, needs 61. UTJ 7 seats pivotal.'),
 dict(n=10, art=g_caracas, date='CARACAS — AMERICAS', head='González comes home; opposition demands 2027 vote',
      body='Home after 27 months\' exile. 2027 vote demanded.'),
 dict(n=11, art=g_nz, date='WELLINGTON — ASIA-PACIFIC', head='Recount holds Labour seat, blocking Luxon majority',
      body='McAnulty confirmed: 19,863 votes. Luxon one seat short.'),
 dict(n=12, art=g_chess, date='GENEVA — EUROPE', head='Sindarov survives Gukesh gamble, leads 5½–3½',
      body='Game 9 drawn in 41 moves. Needs 2 points for title.'),
 dict(n=13, art=g_myanmar, date='YANGON — ASIA-PACIFIC', head='Monks lead marches against genocide verdict',
      body='Monks reject ICJ ruling Myanmar committed genocide.'),
]
WIRES = [
 (14,'Asia futures steady','Nikkei 60,150; HS 22,352'),
 (15,'Gold holds, Brent slips','Gold $3,782; Brent $91.63'),
 (16,'Fed hike still priced','94.6% for 25bp Wed'),
 (17,'Hasan execution cleared','Sat 13:00 CT, Fort Hood'),
 (18,'Bolton jailed 6 months','$2.25m fine; notes case'),
 (19,'Yoon cut to 23 years','Drone term cut from 30'),
 (20,'Six killed in S. Syria','Israel: six gunmen Fri'),
 (21,'Lagarde to chair WEF','Chair from late March'),
 (22,'OECD lifts growth','2026 world growth 3.2%'),
 (23,'Spain leans rightest','PP–Vox 184; Vox 52'),
 (24,'Madagascar warrant','Arrest: Rajoelina'),
 (25,'UAE quits Sudan Quad','US, Saudi, Egypt stay'),
 (26,'Stubbs 136 seals series','SA won by 123 runs'),
 (27,'Chang beats Williams','6–0; 3 Chinese in semis'),
 (28,'Nvidia misses 10-Q','Control weaknesses cited'),
 (29,'OpenAI stuck at $50bn','20% below target: WSJ'),
 (30,'KOSPI plunged 5%','5,241.55; Nikkei −2.70%'),
 (31,'$3.7bn liquidated','Fear gauge at 9'),
 (32,'Iran: tankers mined','CENTCOM: lanes clear'),
 (33,'U.S. kills mine drone','Second strike this week'),
 (34,'Papua troops due Sat','Services restored'),
 (35,'Game 10 Sunday','Gukesh White 14:00 GMT'),
 (36,'Pilot flew with dog','Mylrea landed in Keys'),
]
DATECHECK = [
 ('NEW IN THIS EDITION', 'BTC $44,077 (low $41,541) · Reko Diq hostages, rescue under way · NZ recount: Labour holds · Kyiv 2 dead, 11–12 hurt · Nvidia missed 10-Q.'),
 ('HAPPENED 5 DEC', 'BTC $44,077 by 04:10 UTC · NZ recount 04:38 UTC · Reko Diq rescue ongoing · Asia futures steadier · Chess rest day.'),
 ('EARLIER, REPORTED 5 DEC', 'Payrolls −6,000 Fri · Nasdaq −2.37% · Kyiv Fri eve · F-16 rescue Fri · Papua 62/11,111 · Tunisia Fri · Havana Fri · Sarov Thu · Game 9 Fri.'),
 ('BACKGROUND ONLY', 'Papua 1961 anniv. 1 Dec · ICJ ruling 19 Nov · Spain vote 29 Nov · U.S.–Iran war · Hasan 2009.'),
 ('STILL TO COME', 'Game 10 Sun · Eisenkot Sun · Hasan Sat 19:00 UTC · Fed Wed 9 Dec · Snooker final Sun.'),
 ('UNVERIFIED FLAGGED', 'Shootdown: indications only · Mine claim vs CENTCOM · Reko 3–4 vs 30 · Papua police-only · OpenAI WSJ.'),
]

def render():
    cv = Canvas(W, H, PAPER)
    # folio
    draw_text(cv, 'THE WORLD IN ONE DAY — MID-DAY EDITION', 24, 18, 11, GREY, bold=True)
    draw_text(cv, '36 STORIES · 6 REGIONS · SATURDAY 5 DECEMBER 2026', 1000, 18, 11, GREY, bold=True, align='right')
    cv.line(24, 22, 1000, 22, 0.8, RULE)
    # masthead
    draw_text(cv, 'Saturday 5 December 2026', 512, 66, 46, INK, bold=True, align='center')
    draw_text(cv, 'F-16 down in Hormuz, pilot saved — US loses 6,000 jobs as Bitcoin plunges — Papua: 62 dead', 512, 88, 14.5, RED, bold=False, align='center', italic=1.0)
    cv.line(24, 94, 1000, 94, 1.6, INK)
    # stat strip
    stats = [('−6,000','US JOBS LOST IN NOVEMBER'),('$44,077','BITCOIN AT 04:10 UTC'),('62','PAPUA RIOT DEAD'),
             ('−7.81%','NVIDIA FRIDAY CLOSE'),('5½–3½','SINDAROV LEADS GUKESH'),('3.2%','OECD 2026 WORLD GROWTH')]
    cw = 976/6
    for i,(num,cap) in enumerate(stats):
        cx = 24 + i*cw
        if i>0: cv.line(cx, 100, cx, 138, 0.8, RULE)
        sz = fit_size(num, cw-14, 28, bold=True)
        draw_text(cv, num, cx+cw/2, 124, sz, RED, bold=True, align='center')
        csz = fit_size(cap, cw-10, 11, bold=True)
        draw_text(cv, cap, cx+cw/2, 137, csz, INK, bold=True, align='center')
    cv.line(24, 142, 1000, 142, 0.8, RULE)
    # timeline
    cv.rect(24, 146, 976, 40, NAVY)
    draw_text(cv, 'THE DAY IN UTC', 32, 157, 11, AMBER, bold=True)
    draw_text(cv, '4 DEC → 5 DEC', 1000-8, 157, 11, WHITE, bold=True, align='right')
    events = [('13:30','PAYROLLS −6,000 SHOCKS'),('15:55','CUBAN JET OVER HAVANA'),('17:44','MADAGASCAR WARRANT'),('19:30','23 DROWN OFF TUNISIA'),
              ('21:00','NASDAQ −2.37% CLOSE'),('21:28','REKO DIQ HOSTAGES'),('23:05','BITCOIN LOW $41,541'),('04:38','NZ RECOUNT HOLDS')]
    ecw = 976/4
    for i,(t,txt) in enumerate(events):
        ex = 24 + (i%4)*ecw + 8
        ey = 170 if i<4 else 183
        draw_text(cv, t, ex, ey, 11, AMBER, bold=True)
        draw_text(cv, txt, ex+38, ey, 11, WHITE)
    # leads
    lw = 312; gap = 20
    for i, L in enumerate(LEADS):
        x = 24 + i*(lw+gap)
        if i>0: cv.line(x-gap/2, 192, x-gap/2, 378, 0.8, RULE)
        L['art'](cv, x, 190, lw, 68)
        chip(cv, x+5, 195, L['n'])
        dsz = fit_size(L['date'], lw-4, 11, bold=True)
        draw_text(cv, L['date'], x, 270, dsz, RED, bold=True)
        draw_wrapped(cv, L['head'], x, 288, 17, INK, lw, 18.5, bold=True, maxlines=2)
        draw_wrapped(cv, L['body'], x, 324, 12, INK, lw, 14.5, maxlines=3)
        draw_text(cv, L['src'], x, 378, 11, GREY, bold=True)
    cv.line(24, 382, 1000, 382, 1.2, INK)
    draw_text(cv, 'MORE TOP STORIES', 24, 400, 15, INK, bold=True)
    draw_text(cv, '10 STORIES · FRIDAY EVENING TO SATURDAY MORNING', 1000, 400, 11, GREY, bold=True, align='right')
    # grid 5x2
    gw, gh, ggap = 184, 106, 14
    for i, G in enumerate(GRID):
        gx = 24 + (i%5)*(gw+ggap); gy = 404 + (i//5)*(gh+2)
        G['art'](cv, gx, gy, gw, 42)
        chip(cv, gx+4, gy+4, G['n'])
        dsz = fit_size(G['date'], gw-2, 10.5, bold=True)
        draw_text(cv, G['date'], gx, gy+53.5, dsz, RED, bold=True)
        hl = wrap(G['head'].upper(), 12, gw, bold=True)[:2]
        for j, ln in enumerate(hl):
            draw_text(cv, ln, gx, gy+66+j*12.5, 12, INK, bold=True)
        bl = wrap(G['body'], 11, gw)[:2]
        for j, ln in enumerate(bl):
            draw_text(cv, ln, gx, gy+91+j*11, 11, INK)
    cv.line(24, 622, 1000, 622, 1.2, INK)
    draw_text(cv, 'ALSO IN SATURDAY\'S MID-DAY WIRES — 23 MORE STORIES', 24, 638, 13, INK, bold=True)
    draw_text(cv, 'WHERE IT HAPPENED', 1000, 638, 13, INK, bold=True, align='right')
    # wires left 500 wide, 3 cols (8/8/7) so each wire gets headline+body lines without overlap
    wire_x = [24, 192, 360]; wire_w = 160
    cols = [WIRES[:8], WIRES[8:16], WIRES[16:]]
    for ci, colwires in enumerate(cols):
        yy = 656
        for (n, head, body) in colwires:
            draw_text(cv, str(n), wire_x[ci], yy, 12, RED, bold=True)
            hsz = fit_size(head, wire_w-24, 11.5, bold=True, floor=10.5)
            draw_text(cv, head, wire_x[ci]+22, yy, hsz, INK, bold=True)
            bsz = fit_size(body, wire_w-22, 11)
            draw_text(cv, body, wire_x[ci]+22, yy+12, bsz, INK)
            yy += 28.5
    cv.line(532, 644, 532, 884, 0.8, RULE)
    # map right
    draw_map(cv, 540, 644, 460, 148)
    # legend 4 cols x 9 rows
    lx0, ly0 = 540, 796
    lcolw = 460/4
    for idx in range(36):
        col = idx//9; row = idx%9
        lx = lx0 + col*lcolw; ly = ly0 + row*11
        draw_text(cv, str(idx+1), lx, ly, 11.5, RED, bold=True)
        lsz = fit_size(LEGEND[idx], lcolw-22, 11)
        draw_text(cv, LEGEND[idx], lx+20, ly, lsz, INK)
    # date check
    cv.rect(24, 888, 976, 104, C(252, 248, 238))
    cv.outline_rect(24, 888, 976, 104, 1.6, RED)
    cv.rect(24, 888, 976, 17, RED)
    draw_text(cv, 'DATE CHECK — MID-DAY EDITION · CUT-OFF 05:30 UTC', 32, 901, 12, WHITE, bold=True)
    dcw = 976/3
    for i,(lab, txt) in enumerate(DATECHECK):
        dx = 32 + (i%3)*dcw; dy = 919 + (i//3)*48
        draw_text(cv, lab, dx, dy, 11, RED, bold=True)
        draw_wrapped(cv, txt, dx, dy+11, 10.8, INK, dcw-16, 10.6, maxlines=3 if i < 3 else 2)
    src_txt = 'Sources: Reuters · AP · AFP · CNN · WSJ · BLS · CENTCOM · OECD · FedWatch · NZ Electoral Commission · Indonesia Police · FIDE · CoinGecko. Cut-off 05:30 UTC, Saturday 5 December 2026.'
    draw_text(cv, src_txt, 512, 1003, fit_size(src_txt, 976, 10.5), GREY, align='center')
    cv.line(24, 1008, 1000, 1008, 0.8, RULE)
    draw_text(cv, 'THE WORLD IN ONE DAY', 24, 1020, 11, INK, bold=True)
    draw_text(cv, 'SATURDAY 5 DECEMBER 2026 · ONE PAGE', 1000, 1020, 11, INK, bold=True, align='right')
    return cv

def main():
    outdir = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    os.makedirs(outdir, exist_ok=True)
    cv = render()
    w, h, rgb = cv.downsample()
    write_png(os.path.join(outdir, 'entry.png'), w, h, rgb)

if __name__ == '__main__':
    main()
