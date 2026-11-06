"""Conversions between HSBK, RGB, CIE 1931 xy and CIELAB.

Every constant and formula here is defined in SPEC.md section 8.
"""

import colorsys
import math

from led_zone_notation.colors.types import HSBK, RGB, XY, ReadColor, RGBf

# Linear sRGB to XYZ (M) and back (M inverse), D65.
_M = (
    (0.4124564, 0.3575761, 0.1804375),
    (0.2126729, 0.7151522, 0.0721750),
    (0.0193339, 0.1191920, 0.9503041),
)
_M_INV = (
    (3.2404542, -1.5371385, -0.4985314),
    (-0.9692660, 1.8760108, 0.0415560),
    (0.0556434, -0.2040259, 1.0572252),
)

# Home Assistant's Wide RGB D65 matrices.
_HA_XYZ_TO_RGB = (
    (1.656492, -0.354851, -0.255038),
    (-0.707196, 1.655397, 0.036152),
    (0.051713, -0.121364, 1.011530),
)
_HA_RGB_TO_XYZ = (
    (0.664511, 0.154324, 0.162028),
    (0.283881, 0.668433, 0.047685),
    (0.000088, 0.072310, 0.986039),
)

_D65_X = 0.3127
_D65_Y = 0.3290
_WHITE_XN = 0.95047
_WHITE_YN = 1.0
_WHITE_ZN = 1.08883

_Vec = tuple[float, float, float]
_Matrix = tuple[_Vec, _Vec, _Vec]


def _encode(c: float) -> float:
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def _decode(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _apply(m: _Matrix, v: _Vec) -> _Vec:
    return (
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    )


def _planckian_xy(kelvin: float) -> tuple[float, float]:
    """Kim et al. (2002) cubic approximation of the Planckian locus."""
    t = kelvin
    if t < 4000:
        a1, a2, a3, a4 = -0.2661239e9, -0.2343589e6, 0.8776956e3, 0.179910
    else:
        a1, a2, a3, a4 = -3.0258469e9, 2.1070379e6, 0.2226347e3, 0.240390
    x = a1 / t**3 + a2 / t**2 + a3 / t + a4
    if t < 2222:
        b1, b2, b3, b4 = -1.1063814, -1.34811020, 2.18555832, -0.20219683
    elif t < 4000:
        b1, b2, b3, b4 = -0.9549476, -1.37418593, 2.09137015, -0.16748867
    else:
        b1, b2, b3, b4 = 3.0817580, -5.87338670, 3.75112997, -0.37001483
    y = b1 * x**3 + b2 * x**2 + b3 * x + b4
    return x, y


def _encoded_white(kelvin: float) -> _Vec:
    x, y = _planckian_xy(kelvin)
    xyz = (x / y, 1.0, (1 - x - y) / y)
    r, g, b = _apply(_M_INV, xyz)
    return _encode(max(r, 0.0)), _encode(max(g, 0.0)), _encode(max(b, 0.0))


def kelvin_white(kelvin: int, rgb_white_kelvin: int) -> tuple[float, float, float]:
    """Return the encoded sRGB white of `kelvin`, each channel 0-1.

    The largest channel is 1.0, and the result is exactly `(1.0, 1.0, 1.0)`
    when `kelvin` equals `rgb_white_kelvin`. `rgb_white_kelvin` must be at
    least 1904, or the blue channel of its white is zero.
    """
    e = _encoded_white(kelvin)
    ref = _encoded_white(rgb_white_kelvin)
    v = (e[0] / ref[0], e[1] / ref[1], e[2] / ref[2])
    top = max(v)
    return v[0] / top, v[1] / top, v[2] / top


def _hue_rgb(hue: float) -> _Vec:
    h6 = (hue / 60) % 6
    if h6 >= 6:  # a tiny negative hue rounds up to exactly 6.0
        h6 = 0.0
    i = math.floor(h6)
    f = h6 - i
    return (
        (1.0, f, 0.0),
        (1 - f, 1.0, 0.0),
        (0.0, 1.0, f),
        (0.0, 1 - f, 1.0),
        (f, 0.0, 1.0),
        (1.0, 0.0, 1 - f),
    )[i]


def hsbk_to_rgbf(c: HSBK, rgb_white_kelvin: int) -> RGBf:
    """Convert HSBK to real-valued RGB, with brightness on encoded values."""
    s = c.saturation / 100
    scale = 255 * c.brightness / 100
    white = kelvin_white(c.kelvin, rgb_white_kelvin)
    hue = _hue_rgb(c.hue)
    r, g, b = ((1 - s) * w + s * h for w, h in zip(white, hue, strict=True))
    return RGBf(scale * r, scale * g, scale * b)


def rgbf_to_hsbk(c: RGBf, rgb_white_kelvin: int) -> HSBK:
    """Convert real-valued RGB to HSBK at `rgb_white_kelvin`."""
    h, s, v = colorsys.rgb_to_hsv(c.red / 255, c.green / 255, c.blue / 255)
    return HSBK(h * 360, s * 100, v * 100, rgb_white_kelvin)


def rgbf_to_rgb(c: RGBf) -> RGB:
    """Round real-valued RGB to whole numbers, half to even."""
    return RGB(round(c.red), round(c.green), round(c.blue))


def xy_to_rgbf(x: float, y: float) -> RGBf:
    """Convert xy chromaticity to RGB at full brightness (Home Assistant's maths)."""
    # Home Assistant only guards y == 0. Clamp every tiny y to the same floor,
    # so 1 / y can't overflow to inf and turn the channels into NaN.
    y = max(y, 1e-11)
    ratio = 1.0 / y
    xyz = (ratio * x, 1.0, ratio * (1 - x - y))
    r, g, b = (max(0.0, _encode(c)) for c in _apply(_HA_XYZ_TO_RGB, xyz))
    top = max(1.0, r, g, b)  # divide by the largest channel only when it exceeds 1
    return RGBf(255 * r / top, 255 * g / top, 255 * b / top)


def rgbf_to_xy(c: RGBf) -> XY:
    """Convert real-valued RGB to xy chromaticity and a brightness percentage."""
    brightness = max(c.red, c.green, c.blue) / 255 * 100
    linear = (
        _decode(c.red / 255),
        _decode(c.green / 255),
        _decode(c.blue / 255),
    )
    x, y, z = _apply(_HA_RGB_TO_XYZ, linear)
    total = x + y + z
    if total == 0:
        return XY(_D65_X, _D65_Y, brightness)
    return XY(x / total, y / total, brightness)


def _lab_f(t: float) -> float:
    if t > (6 / 29) ** 3:
        return t ** (1 / 3)
    return t / (3 * (6 / 29) ** 2) + 4 / 29


def rgbf_to_lab(c: RGBf) -> tuple[float, float, float]:
    """Convert real-valued sRGB (D65) to CIELAB."""
    linear = (
        _decode(c.red / 255),
        _decode(c.green / 255),
        _decode(c.blue / 255),
    )
    x, y, z = _apply(_M, linear)
    fx = _lab_f(x / _WHITE_XN)
    fy = _lab_f(y / _WHITE_YN)
    fz = _lab_f(z / _WHITE_ZN)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def _hue_degrees(b: float, a_prime: float) -> float:
    if b == 0 and a_prime == 0:
        return 0.0
    return math.degrees(math.atan2(b, a_prime)) % 360


def delta_e_2000(
    lab1: tuple[float, float, float], lab2: tuple[float, float, float]
) -> float:
    """CIEDE2000 color difference (Sharma, Wu and Dalal 2005), kL=kC=kH=1."""
    l1, a1, b1 = lab1
    l2, a2, b2 = lab2
    c1 = math.hypot(a1, b1)
    c2 = math.hypot(a2, b2)
    c_bar7 = ((c1 + c2) / 2) ** 7
    g = 0.5 * (1 - math.sqrt(c_bar7 / (c_bar7 + 25**7)))
    a1p = (1 + g) * a1
    a2p = (1 + g) * a2
    c1p = math.hypot(a1p, b1)
    c2p = math.hypot(a2p, b2)
    h1p = _hue_degrees(b1, a1p)
    h2p = _hue_degrees(b2, a2p)

    dl = l2 - l1
    dc = c2p - c1p
    if c1p * c2p == 0:
        dh = 0.0
    else:
        dh = h2p - h1p
        if dh > 180:
            dh -= 360
        elif dh < -180:
            dh += 360
    d_h = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(dh / 2))

    l_bar = (l1 + l2) / 2
    c_bar = (c1p + c2p) / 2
    if c1p * c2p == 0:
        h_bar = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        h_bar = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        h_bar = (h1p + h2p + 360) / 2
    else:
        h_bar = (h1p + h2p - 360) / 2

    t = (
        1
        - 0.17 * math.cos(math.radians(h_bar - 30))
        + 0.24 * math.cos(math.radians(2 * h_bar))
        + 0.32 * math.cos(math.radians(3 * h_bar + 6))
        - 0.20 * math.cos(math.radians(4 * h_bar - 63))
    )
    d_theta = 30 * math.exp(-(((h_bar - 275) / 25) ** 2))
    rc = 2 * math.sqrt(c_bar**7 / (c_bar**7 + 25**7))
    sl = 1 + 0.015 * (l_bar - 50) ** 2 / math.sqrt(20 + (l_bar - 50) ** 2)
    sc = 1 + 0.045 * c_bar
    sh = 1 + 0.015 * c_bar * t
    rt = -math.sin(math.radians(2 * d_theta)) * rc

    tl = dl / sl
    tc = dc / sc
    th = d_h / sh
    return math.sqrt(tl**2 + tc**2 + th**2 + rt * tc * th)


def to_lab(c: ReadColor, rgb_white_kelvin: int) -> tuple[float, float, float]:
    """Convert a read color (HSBK or RGB) to CIELAB."""
    if isinstance(c, HSBK):
        c = hsbk_to_rgbf(c, rgb_white_kelvin)
    return rgbf_to_lab(c)
