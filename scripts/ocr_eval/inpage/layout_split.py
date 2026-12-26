"""Cut each page of a multi-column PDF into single-column blocks and write every block as its own page of a new PDF
(vector copy with show_pdf_page), in reading order: bands top to bottom, columns of a band right to left.
A gutter is a white vertical strip at least GW pt wide and at least GH pt tall, inside the text area.
Usage: py -3 layout_split.py <in.pdf> <out.pdf> <out.json>"""
import json, sys
import fitz, numpy as np

DPI = 100
S = DPI / 72
GW = int(5 * S)
GH = int(40 * S)
MARGIN = 2


def runs(mask):
    out, start = [], None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start, i)); start = None
    if start is not None:
        out.append((start, len(mask)))
    return out


def gutters(ink):
    H, W = ink.shape
    xs = np.where(ink.any(axis=0))[0]
    lo, hi = xs[0] + int(30 * S), xs[-1] - int(30 * S)
    cs = np.hstack([np.zeros((H, 1), int), np.cumsum(ink.astype(int), axis=1)])
    found = []
    for x in range(lo, hi - GW):
        white = (cs[:, x + GW] - cs[:, x]) == 0
        for a, b in runs(white):
            if b - a >= GH:
                found.append((x, a, b))
    # cluster neighbouring x with overlapping y runs; keep the centre x and the union of y
    found.sort()
    groups = []
    for x, a, b in found:
        for g in groups:
            if x - g["x1"] <= 1 and a < g["b"] and b > g["a"]:
                g["x1"] = x; g["a"] = min(g["a"], a); g["b"] = max(g["b"], b); break
        else:
            groups.append({"x0": x, "x1": x, "a": a, "b": b})
    frags = [((g["x0"] + g["x1"]) // 2 + GW // 2, g["a"], g["b"]) for g in groups]
    # chain fragments at about the same x whose y ranges touch or nearly touch (a column gutter broken by a frame)
    frags.sort(key=lambda f: f[1])
    chains = []
    for x, a, b in frags:
        for c in chains:
            if abs(c["x"] - x) <= int(8 * S) and a <= c["b"] + int(30 * S):
                c["b"] = max(c["b"], b); c["xs"].append(x); break
        else:
            chains.append({"x": x, "a": a, "b": b, "xs": [x]})
    return [(int(np.median(c["xs"])), c["a"], c["b"]) for c in chains if c["b"] - c["a"] >= int(150 * S)]


def trim_frames(sub, l, r):
    """Cut a decorated frame strip off the left and right edge of a column block. A strip is a piece at the edge, at
    most 22 pt wide, cut off from the text by a nearly white column (ink on at most 3% of the rows: a frame border
    line may cross it), whose columns have ink on at least 40% of the rows (within 2 px). Text has line gaps."""
    H = sub.shape[0]
    if H < 100 * S:
        return l, r
    empty = sub.mean(axis=0) <= 0.03
    share = np.array([sub[:, max(0, x - 1):x + 2].any(axis=1).mean() for x in range(sub.shape[1])])
    reach = int(22 * S)
    # right edge
    e = r
    while e > l and (share[e - 1] < 0.2 or empty[e - 1]):   # skip sparse columns at the edge (stray marks of the next column)
        e -= 1
    for x in range(e - 1, max(l, e - reach), -1):
        if empty[x]:
            if share[x + 1:e].mean() >= 0.4:
                r = x
                while r > l and empty[r - 1]:
                    r -= 1
            break
    # left edge
    s = l
    while s < r and (share[s] < 0.2 or empty[s]):
        s += 1
    for x in range(s, min(r, s + reach)):
        if empty[x]:
            if x > s and share[s:x].mean() >= 0.4:
                l = x + 1
                while l < r and empty[l]:
                    l += 1
            break
    return l, r


def page_blocks(ink):
    H, W = ink.shape
    ys = np.where(ink.any(axis=1))[0]
    xs = np.where(ink.any(axis=0))[0]
    gs = gutters(ink)
    cuts = sorted({ys[0], ys[-1] + 1} | {a for _, a, _ in gs} | {b for _, _, b in gs})
    bands = []
    for y0, y1 in zip(cuts, cuts[1:]):
        if y1 - y0 < 2:
            continue
        active = tuple(sorted(x for x, a, b in gs if a <= y0 and b >= y1))
        if bands and bands[-1][2] == active:
            bands[-1][1] = y1
        else:
            bands.append([y0, y1, active])
    out = []
    for y0, y1, active in bands:
        edges = [xs[0]] + list(active) + [xs[-1] + 1]
        for xa, xb in reversed(list(zip(edges, edges[1:]))):
            sub = ink[y0:y1, xa:xb]
            if not sub.any():
                continue
            yy = np.where(sub.any(axis=1))[0]; xx = np.where(sub.any(axis=0))[0]
            l, r = trim_frames(sub[yy[0]:yy[-1] + 1], xx[0], xx[-1] + 1)
            out.append((xa + l, y0 + yy[0], xa + r, y0 + yy[-1] + 1))
    return out, gs


def main():
    src = fitz.open(sys.argv[1]); dst = fitz.open(); meta = []
    for n in range(src.page_count):
        pix = src[n].get_pixmap(matrix=fitz.Matrix(S, S), colorspace=fitz.csGRAY)
        g = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width)
        ink = g < 160
        ink[int(pix.height * 0.95):] = False   # pdfFactory trial footer
        blocks, gs = page_blocks(ink)
        for k, (a, b, c, d) in enumerate(blocks):
            r = fitz.Rect(a / S - MARGIN, b / S - MARGIN, c / S + MARGIN, d / S + MARGIN) & src[n].rect
            if r.height < 8 or r.width < 8:
                continue
            pg = dst.new_page(width=r.width, height=r.height)
            pg.show_pdf_page(pg.rect, src, n, clip=r)
            meta.append({"block": len(meta) + 1, "page": n + 1, "k": k, "rect": [round(v, 1) for v in r]})
        print(n + 1, "gutters", [(round(x / S), round(a / S), round(b / S)) for x, a, b in gs], "blocks", len(blocks), flush=True)
    dst.save(sys.argv[2])
    json.dump(meta, open(sys.argv[3], "w"), indent=0)
    print(len(meta), "blocks from", src.page_count, "pages")


main()
