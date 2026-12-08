import re
import sys


def cells(tr):
    out = []
    for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S):
        sup = " ".join(re.findall(r"<sup>(.*?)</sup>", c, re.S))
        txt = re.sub(r"<sup>.*?</sup>", "", c, flags=re.S)
        txt = re.sub(r"<[^>]+>", "", txt)
        href = re.search(r'href="([^"]+)"', c)
        out.append((txt.strip(), sup.strip(), href.group(1) if href else ""))
    return out


def load(f):
    h = open(f, encoding="utf-8").read()
    res = {}
    for m in re.finditer(r"<h3>(?:<a[^>]*>)?(?:Values of|Lower bounds for) A\(n,(\d+),(\d+)\)", h):
        d, w = int(m.group(1)), int(m.group(2))
        t0 = h.find("<table", m.end())
        t1 = h.find("</table>", t0)
        trs = re.findall(r"<tr>(.*?)</tr>", h[t0:t1], re.S)
        i = 0
        while i < len(trs):
            cs = cells(trs[i])
            if cs and all(re.fullmatch(r"\d+", c[0]) for c in cs) and i + 1 < len(trs):
                vs = cells(trs[i + 1])
                if len(vs) == len(cs) and not all(re.fullmatch(r"\d+", v[0]) and int(v[0]) < 100 for v in vs):
                    for c, v in zip(cs, vs):
                        mm = re.match(r"\d+", v[0])
                        if mm:
                            res[(int(c[0]), d, w)] = (int(mm.group()), v[1], v[2])
                    i += 2
                    continue
            i += 1
    return res


snap = load(sys.argv[1])
live = load(sys.argv[2])
ours = []
for l in open(sys.argv[3]):
    if re.match(r"^\d+ & \d+", l):
        v = [int(x) for x in re.findall(r"\d+", l)]
        ours.append(tuple(v[:5]))
        if len(v) >= 10:
            ours.append(tuple(v[5:10]))
for n, d, w, prior, size in sorted(ours, key=lambda x: (x[1], x[2], x[0])):
    s = snap.get((n, d, w))
    L = live.get((n, d, w))
    f = []
    if s is None:
        f.append("NOTFOUND")
    else:
        if s[0] == size:
            f.append("snap=ours")
        elif s[0] > size:
            f.append("SNAP>OURS")
        elif s[0] != prior:
            f.append("snap!=prior")
    if L and s and L[0] != s[0]:
        f.append("LIVE CHANGED")
    if L and L[0] > size:
        f.append("LIVE>OURS")
    print(
        f"A({n},{d},{w}) prior={prior} ours={size} | snap={s[:2] if s else None} live={L[:2] if L else None} {' '.join(f)}"
    )
