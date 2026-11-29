"""A QR code, made here (nothing to install): what's given as bytes (byte mode), the smallest version that holds it
(1 to 10: up to 213 bytes), error correction M (a seventh of it can be lost), and the mask that reads best (of the
eight, the one with the least penalty). As the standard (ISO/IEC 18004) lays it out: the finder, timing and alignment
patterns, the format and version information, the data and its Reed-Solomon codewords in their blocks, interleaved
and placed in the zigzag. qr_matrix(text): its modules, rows of booleans (True: dark), with no quiet zone round it.
The eyes show the web page's address as one (screens/dualeye.py)."""

# error correction M, by version (1 to 10): Reed-Solomon codewords in each block, and how many blocks
ECC_PER_BLOCK = (None, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26)
BLOCKS = (None, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5)
FORMAT_M = 0                 # (the level's two bits in the format information: L 1, M 0, Q 3, H 2)
MOST_VERSION = 10


def raw_modules(ver):
    """How many modules carry data and its codewords (and remainder bits), in a version."""
    n = (16 * ver + 128) * ver + 64
    if ver >= 2:
        align = ver // 7 + 2
        n -= (25 * align - 10) * align - 55
        if ver >= 7:
            n -= 36
    return n


def data_codewords(ver):
    return raw_modules(ver) // 8 - ECC_PER_BLOCK[ver] * BLOCKS[ver]


def gf_mul(x, y):
    """Two bytes multiplied in GF(256), as QR codes have it (x^8 + x^4 + x^3 + x^2 + 1)."""
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def rs_divisor(degree):
    """The generator polynomial for this many codewords, its leading 1 left out (highest power first)."""
    out = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(degree):
            out[j] = gf_mul(out[j], root)
            if j + 1 < degree:
                out[j] ^= out[j + 1]
        root = gf_mul(root, 2)
    return out


def rs_codewords(data, divisor):
    """The Reed-Solomon codewords for some data: what's left over dividing it by the generator."""
    out = [0] * len(divisor)
    for b in data:
        factor = b ^ out[0]
        out = out[1:] + [0]
        for i, d in enumerate(divisor):
            out[i] ^= gf_mul(d, factor)
    return out


def alignment_places(ver):
    """Where alignment patterns' middles are, across and down (none in version 1)."""
    if ver == 1:
        return []
    n = ver // 7 + 2
    step = (ver * 4 + n * 2 + 1) // (n * 2 - 2) * 2
    out = [6] + [0] * (n - 1)
    pos = ver * 4 + 10
    for i in range(n - 1, 0, -1):
        out[i] = pos
        pos -= step
    return out


def codewords_for(data, ver):
    """The data (bytes) as the version's codewords: its bit stream (byte mode, its length, the bytes, an end, padding),
    split into blocks, each with its Reed-Solomon codewords, all interleaved."""
    bits = []

    def put(value, n):
        bits.extend((value >> i) & 1 for i in range(n - 1, -1, -1))

    put(0b0100, 4)                                     # byte mode
    put(len(data), 8 if ver <= 9 else 16)
    for b in data:
        put(b, 8)
    room = data_codewords(ver) * 8
    put(0, min(4, room - len(bits)))                   # (its end)
    put(0, (8 - len(bits) % 8) % 8)
    pad = 0xEC
    while len(bits) < room:
        put(pad, 8)
        pad ^= 0xEC ^ 0x11
    words = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    nblocks, ecc = BLOCKS[ver], ECC_PER_BLOCK[ver]
    raw = raw_modules(ver) // 8
    short = nblocks - raw % nblocks                    # (blocks a codeword shorter than the rest)
    short_len = raw // nblocks
    div = rs_divisor(ecc)
    blocks, k = [], 0
    for i in range(nblocks):
        n = short_len - ecc + (0 if i < short else 1)
        part = words[k:k + n]
        k += n
        blocks.append((part, rs_codewords(part, div)))
    out = []
    for i in range(short_len - ecc + 1):               # (the data, a codeword of each block in turn...)
        for part, _ in blocks:
            if i < len(part):
                out.append(part[i])
    for i in range(ecc):                               # (...then their Reed-Solomon codewords the same way)
        for _, rs in blocks:
            out.append(rs[i])
    return out


MASKS = (lambda r, c: (r + c) % 2 == 0, lambda r, c: r % 2 == 0, lambda r, c: c % 3 == 0,
         lambda r, c: (r + c) % 3 == 0, lambda r, c: (r // 2 + c // 3) % 2 == 0,
         lambda r, c: r * c % 2 + r * c % 3 == 0, lambda r, c: (r * c % 2 + r * c % 3) % 2 == 0,
         lambda r, c: ((r + c) % 2 + r * c % 3) % 2 == 0)


class Code:
    """A QR code's modules as it's made: dark or light, and which are its patterns (not data)."""

    def __init__(self, ver):
        self.ver, self.n = ver, ver * 4 + 17
        self.dark = [[False] * self.n for _ in range(self.n)]
        self.fixed = [[False] * self.n for _ in range(self.n)]

    def put(self, c, r, dark):
        self.dark[r][c], self.fixed[r][c] = dark, True

    def patterns(self):
        n = self.n
        for i in range(n):                             # (the timing patterns)
            self.put(6, i, i % 2 == 0)
            self.put(i, 6, i % 2 == 0)
        for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):   # (the finder patterns, and the light round them)
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    c, r = cx + dx, cy + dy
                    if 0 <= c < n and 0 <= r < n:
                        self.put(c, r, max(abs(dx), abs(dy)) not in (2, 4))
        places = alignment_places(self.ver)
        last = len(places) - 1
        for i, ax in enumerate(places):
            for j, ay in enumerate(places):
                if (i, j) in ((0, 0), (0, last), (last, 0)):
                    continue                           # (where the finders are)
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self.put(ax + dx, ay + dy, max(abs(dx), abs(dy)) != 1)
        self.format_bits(0)                            # (its place kept: the mask's own, later)
        if self.ver >= 7:
            rem = self.ver
            for _ in range(12):
                rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
            bits = self.ver << 12 | rem
            for i in range(18):
                bit = (bits >> i) & 1 == 1
                a, b = n - 11 + i % 3, i // 3
                self.put(a, b, bit)
                self.put(b, a, bit)

    def format_bits(self, mask):
        n = self.n
        data = FORMAT_M << 3 | mask
        rem = data
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        bits = (data << 10 | rem) ^ 0x5412

        def bit(i):
            return (bits >> i) & 1 == 1

        for i in range(6):
            self.put(8, i, bit(i))
        self.put(8, 7, bit(6))
        self.put(8, 8, bit(7))
        self.put(7, 8, bit(8))
        for i in range(9, 15):
            self.put(14 - i, 8, bit(i))
        for i in range(8):
            self.put(n - 1 - i, 8, bit(i))
        for i in range(8, 15):
            self.put(8, n - 15 + i, bit(i))
        self.put(8, n - 8, True)                       # (always dark)

    def place(self, words):
        """The codewords' bits, in the zigzag up and down two columns at a time, from the bottom right."""
        n, i, total = self.n, 0, len(words) * 8
        right = n - 1
        while right >= 1:
            if right == 6:
                right = 5                              # (the timing column)
            for vert in range(n):
                for j in range(2):
                    c = right - j
                    r = n - 1 - vert if ((right + 1) & 2) == 0 else vert
                    if not self.fixed[r][c] and i < total:
                        self.dark[r][c] = (words[i >> 3] >> (7 - (i & 7))) & 1 == 1
                        i += 1
            right -= 2

    def masked(self, mask):
        test = MASKS[mask]
        return [[d != (not self.fixed[r][c] and test(r, c)) for c, d in enumerate(row)]
                for r, row in enumerate(self.dark)]


def penalty(m):
    """How badly a masked code reads (the standard's four rules): long runs, 2x2 blocks, things that look like a
    finder pattern, and too much dark or light."""
    n = len(m)
    score = 0
    cols = [[m[r][c] for r in range(n)] for c in range(n)]
    finder = ([True, False, True, True, True, False, True, False, False, False, False],
              [False, False, False, False, True, False, True, True, True, False, True])
    for line in list(m) + cols:
        run, prev = 0, None
        for v in line:
            if v == prev:
                run += 1
            else:
                if run >= 5:
                    score += 3 + run - 5
                run, prev = 1, v
        if run >= 5:
            score += 3 + run - 5
        for i in range(n - 10):
            if line[i:i + 11] in finder:
                score += 40
    for r in range(n - 1):
        for c in range(n - 1):
            if m[r][c] == m[r][c + 1] == m[r + 1][c] == m[r + 1][c + 1]:
                score += 3
    dark, total = sum(map(sum, m)), n * n
    score += 10 * max(0, (abs(dark * 20 - total * 10) + total - 1) // total - 1)   # (each 5% from half, past the first)
    return score


def qr_matrix(text):
    """A QR code for this (text, or bytes): rows of modules, True where dark. ValueError: too long for version 10."""
    data = text.encode("utf-8") if isinstance(text, str) else bytes(text)
    ver = next((v for v in range(1, MOST_VERSION + 1)
                if 4 + (8 if v <= 9 else 16) + 8 * len(data) <= data_codewords(v) * 8), None)
    if ver is None:
        raise ValueError("Too long for a QR code here")
    code = Code(ver)
    code.patterns()
    code.place(codewords_for(data, ver))
    best = None
    for mask in range(8):
        code.format_bits(mask)
        m = code.masked(mask)
        p = penalty(m)
        if best is None or p < best[0]:
            best = (p, m)
    return best[1]
