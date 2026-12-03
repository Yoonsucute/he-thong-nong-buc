"""Generate HeatWatch v2 3D-printable enclosure STL files (Than_hop_v2.stl & Nap_hop_v2.stl).

Designed for:
- ESP32 30-pin Type-C CP2102
- OLED 0.96" SSD1306 I2C (keeps exact 26.4mm window width from original Than_hop.stl)
- SHT31-D breakout (isolated thermal chamber on Left wall + rain visor)
- SIM 4G A7680C + Buck 12V->5V + DC Jack 5.5x2.1mm + 4G SMA antenna (Back wall)
- Sharp GP2Y1010AU0F dust sensor (Right wall airflow channel + rain visor + internal cradle)
- Rain sensor plate 54x40mm (15-degree sloped mount on Lid top-left + wire pass-through)
- ATGM336H ceramic GPS antenna 25x25mm (underside cradle on Lid right, clear of rain plate)
"""
import math
import os
import struct
import numpy as np

OUT_DIR = os.path.dirname(os.path.abspath(__file__))

# Box outer dimensions (mm)
W = 160.0   # X: -80 .. +80
D = 105.0   # Y: -52.5 .. +52.5
H = 68.0    # Z: 0 .. 68
T = 2.8     # Wall & floor thickness


def tri_normal(a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    mag = math.sqrt(nx * nx + ny * ny + nz * nz)
    if mag < 1e-12:
        return (0.0, 0.0, 0.0)
    return (nx / mag, ny / mag, nz / mag)


def add_quad(tris, a, b, c, d):
    tris.append((a, b, c))
    tris.append((a, c, d))


def add_box(tris, x0, x1, y0, y1, z0, z1):
    if x1 <= x0 + 1e-6 or y1 <= y0 + 1e-6 or z1 <= z0 + 1e-6:
        return
    p000 = (x0, y0, z0)
    p100 = (x1, y0, z0)
    p110 = (x1, y1, z0)
    p010 = (x0, y1, z0)
    p001 = (x0, y0, z1)
    p101 = (x1, y0, z1)
    p111 = (x1, y1, z1)
    p011 = (x0, y1, z1)
    # Bottom (-Z), Top (+Z)
    add_quad(tris, p000, p010, p110, p100)
    add_quad(tris, p001, p101, p111, p011)
    # Front (-Y), Back (+Y)
    add_quad(tris, p000, p100, p101, p001)
    add_quad(tris, p110, p010, p011, p111)
    # Left (-X), Right (+X)
    add_quad(tris, p010, p000, p001, p011)
    add_quad(tris, p100, p110, p111, p101)


def add_wall_with_holes_xz(tris, y0, y1, x_min, x_max, z_min, z_max, holes):
    """Subdivide an X-Z wall into exact solid rectangular strips around cutouts."""
    xs = sorted(set([x_min, x_max] + [v for h in holes for v in (h[0], h[1]) if x_min <= v <= x_max]))
    zs = sorted(set([z_min, z_max] + [v for h in holes for v in (h[2], h[3]) if z_min <= v <= z_max]))
    for i in range(len(xs) - 1):
        xa, xb = xs[i], xs[i + 1]
        xc = 0.5 * (xa + xb)
        for j in range(len(zs) - 1):
            za, zb = zs[j], zs[j + 1]
            zc = 0.5 * (za + zb)
            if any(h[0] < xc < h[1] and h[2] < zc < h[3] for h in holes):
                continue
            add_box(tris, xa, xb, y0, y1, za, zb)


def add_wall_with_holes_yz(tris, x0, x1, y_min, y_max, z_min, z_max, holes):
    """Subdivide a Y-Z wall into exact solid rectangular strips around cutouts."""
    ys = sorted(set([y_min, y_max] + [v for h in holes for v in (h[0], h[1]) if y_min <= v <= y_max]))
    zs = sorted(set([z_min, z_max] + [v for h in holes for v in (h[2], h[3]) if z_min <= v <= z_max]))
    for i in range(len(ys) - 1):
        ya, yb = ys[i], ys[i + 1]
        yc = 0.5 * (ya + yb)
        for j in range(len(zs) - 1):
            za, zb = zs[j], zs[j + 1]
            zc = 0.5 * (za + zb)
            if any(h[0] < yc < h[1] and h[2] < zc < h[3] for h in holes):
                continue
            add_box(tris, x0, x1, ya, yb, za, zb)


def add_plate_with_holes_xy(tris, z0, z1, x_min, x_max, y_min, y_max, holes):
    """Subdivide an X-Y horizontal plate into exact solid rectangles around cutouts."""
    xs = sorted(set([x_min, x_max] + [v for h in holes for v in (h[0], h[1]) if x_min <= v <= x_max]))
    ys = sorted(set([y_min, y_max] + [v for h in holes for v in (h[2], h[3]) if y_min <= v <= y_max]))
    for i in range(len(xs) - 1):
        xa, xb = xs[i], xs[i + 1]
        xc = 0.5 * (xa + xb)
        for j in range(len(ys) - 1):
            ya, yb = ys[j], ys[j + 1]
            yc = 0.5 * (ya + yb)
            if any(h[0] < xc < h[1] and h[2] < yc < h[3] for h in holes):
                continue
            add_box(tris, xa, xb, ya, yb, z0, z1)


def add_sloped_visor_x(tris, x_wall, outward_sign, y0, y1, z_top, depth=8.0, drop=6.5, thick=2.2):
    """Add a 45-degree downward-sloping rain visor on an X-wall (Left=-1 or Right=+1)."""
    x_in = x_wall
    x_out = x_wall + outward_sign * depth
    z_out_top = z_top - drop
    # Top sloped slab (8 vertices prism)
    v00 = (x_in, y0, z_top)
    v01 = (x_in, y1, z_top)
    v10 = (x_out, y0, z_out_top)
    v11 = (x_out, y1, z_out_top)
    b00 = (x_in, y0, z_top - thick)
    b01 = (x_in, y1, z_top - thick)
    b10 = (x_out, y0, z_out_top - thick)
    b11 = (x_out, y1, z_out_top - thick)
    if outward_sign > 0:
        add_quad(tris, v00, v10, v11, v01)  # top
        add_quad(tris, b00, b01, b11, b10)  # bottom
        add_quad(tris, v10, b10, b11, v11)  # outer tip
        add_quad(tris, v00, v01, b01, b00)  # inner attachment
        add_quad(tris, v00, b00, b10, v10)  # -Y side
        add_quad(tris, v01, v11, b11, b01)  # +Y side
    else:
        add_quad(tris, v00, v01, v11, v10)
        add_quad(tris, b00, b10, b11, b01)
        add_quad(tris, v10, v11, b11, b10)
        add_quad(tris, v00, b00, b01, v01)
        add_quad(tris, v00, v10, b10, b00)
        add_quad(tris, v01, b01, b11, v11)


def add_wedge_y(tris, x0, x1, y0, y1, z_base, h_low, h_high):
    """Add a wedge sloping along Y (low at y0, high at y1) on top of z_base."""
    p000 = (x0, y0, z_base)
    p100 = (x1, y0, z_base)
    p110 = (x1, y1, z_base)
    p010 = (x0, y1, z_base)
    p001 = (x0, y0, z_base + h_low)
    p101 = (x1, y0, z_base + h_low)
    p111 = (x1, y1, z_base + h_high)
    p011 = (x0, y1, z_base + h_high)
    add_quad(tris, p000, p010, p110, p100)  # bottom
    add_quad(tris, p001, p101, p111, p011)  # sloped top
    add_quad(tris, p000, p100, p101, p001)  # front (-Y)
    add_quad(tris, p110, p010, p011, p111)  # back (+Y)
    add_quad(tris, p010, p000, p001, p011)  # left (-X)
    add_quad(tris, p100, p110, p111, p101)  # right (+X)


def build_body():
    tris = []
    hx, hy = W / 2.0, D / 2.0

    # 1. Floor (solid)
    add_box(tris, -hx, hx, -hy, hy, 0.0, T)

    # 2. Front wall (Y = -hy .. -hy+T): OLED 0.96" cutout (26.4mm wide x 15.0mm tall, centered)
    front_holes = [
        (-13.2, 13.2, 28.0, 43.0),
    ]
    add_wall_with_holes_xz(tris, -hy, -hy + T, -hx, hx, T, H, front_holes)
    # 4 OLED inner M2 mounting bosses (22mm x 22mm pattern around OLED window)
    for bx in (-11.0, 11.0):
        for bz in (24.5, 46.5):
            add_box(tris, bx - 2.2, bx + 2.2, -hy + T, -hy + T + 5.0, bz - 2.2, bz + 2.2)

    # 3. Back wall (Y = hy-T .. hy): ESP32 USB-C + DC Jack 5.5x2.1 + 4G SMA Antenna
    back_holes = [
        (-52.0, -38.0, 14.0, 22.0),  # ESP32 30pin Type-C (exact Z=14..22 like old box)
        (28.0, 40.0, 14.0, 26.0),    # DC Jack 2.1mm (12x12mm)
        (56.0, 64.0, 48.0, 56.0),    # 4G SMA bulkhead antenna (8x8mm)
    ]
    add_wall_with_holes_xz(tris, hy - T, hy, -hx, hx, T, H, back_holes)

    # 4. Left wall (X = -hx .. -hx+T): SHT31-D isolated chamber with 3 louver vents
    left_holes = [
        (-38.0, -14.0, 34.0, 38.0),
        (-38.0, -14.0, 42.0, 46.0),
        (-38.0, -14.0, 50.0, 54.0),
    ]
    add_wall_with_holes_yz(tris, -hx, -hx + T, -hy + T, hy - T, T, H, left_holes)
    # Rain visors over SHT31 vents
    add_sloped_visor_x(tris, -hx, -1.0, -40.0, -12.0, 57.0, depth=7.0, drop=5.5, thick=2.0)
    # Internal thermal isolation baffle separating SHT31 bay from ESP32 / A7680C heat
    add_box(tris, -56.0, -53.6, -hy + T, -4.0, T, H - 5.0)
    add_box(tris, -hx + T, -56.0, -4.0, -1.6, T, H - 5.0)
    # SHT31 shelf inside isolated bay
    add_box(tris, -hx + T, -56.0, -38.0, -14.0, 28.0, 30.5)

    # 5. Right wall (X = hx-T .. hx): Sharp GP2Y1010AU0F dust sensor airflow window + rain visor
    right_holes = [
        (-18.0, 18.0, 24.0, 44.0),   # 36x20mm airflow window aligned to dust optical hole
    ]
    add_wall_with_holes_yz(tris, hx - T, hx, -hy + T, hy - T, T, H, right_holes)
    add_sloped_visor_x(tris, hx, +1.0, -21.0, 21.0, 47.0, depth=9.0, drop=7.0, thick=2.2)
    # Internal Sharp GP2Y1010AU0F cradle (46x30x17.6mm sensor mounted vertically/horizontally)
    add_box(tris, hx - T - 22.0, hx - T, -25.0, -22.8, T, 48.0)  # front rail
    add_box(tris, hx - T - 22.0, hx - T, 22.8, 25.0, T, 48.0)    # back rail
    add_box(tris, hx - T - 22.0, hx - T, -25.0, 25.0, 18.0, 20.5)  # bottom shelf

    # 6. Four corner M3 screw posts (with 2.8mm square pilot holes for M3 self-tapping/insert)
    post = 8.4
    pilot = 2.8
    for sx in (-1, 1):
        for sy in (-1, 1):
            px0 = sx * (hx - T) - (post if sx > 0 else 0)
            px1 = px0 + post
            py0 = sy * (hy - T) - (post if sy > 0 else 0)
            py1 = py0 + post
            cx = 0.5 * (px0 + px1)
            cy = 0.5 * (py0 + py1)
            hole = [(cx - pilot / 2, cx + pilot / 2, cy - pilot / 2, cy + pilot / 2)]
            add_plate_with_holes_xy(tris, T, H - 0.2, px0, px1, py0, py1, hole)

    # 7. Internal mounting ribs for ESP32 (back-left) & A7680C + Buck (back-right)
    # ESP32 30pin (52 x 29mm) rail guide aligned to USB-C at X=-45
    add_box(tris, -61.5, -59.5, 4.0, hy - T, T, T + 8.0)
    add_box(tris, -30.5, -28.5, 4.0, hy - T, T, T + 8.0)
    add_box(tris, -61.5, -28.5, 2.0, 4.0, T, T + 6.0)
    # Divider between ESP32 and A7680C/Buck bay
    add_box(tris, -16.0, -13.6, 4.0, hy - T, T, T + 18.0)

    return tris


def build_lid():
    tris = []
    hx, hy = W / 2.0, D / 2.0
    lid_t = 3.6
    rim_h = 3.0
    rim_t = 2.2
    clear = 0.4  # print tolerance for snug fit inside body

    # 4 corner M3 clearance holes (3.4mm) matching body posts
    post = 8.4
    screw_holes = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            px0 = sx * (hx - T) - (post if sx > 0 else 0)
            py0 = sy * (hy - T) - (post if sy > 0 else 0)
            cx = px0 + post / 2.0
            cy = py0 + post / 2.0
            screw_holes.append((cx - 1.7, cx + 1.7, cy - 1.7, cy + 1.7))

    # Wire pass-through hole (6x6mm) at high end of rain sensor mount (X=-39, Y=+16)
    rain_wire_hole = (-42.0, -36.0, 14.0, 20.0)
    all_lid_holes = screw_holes + [rain_wire_hole]

    # 1. Main lid plate (Z = 0 .. lid_t)
    add_plate_with_holes_xy(tris, 0.0, lid_t, -hx, hx, -hy, hy, all_lid_holes)

    # 2. Inner alignment rim on underside (Z = -rim_h .. 0) stopping short of corner posts
    in_x = hx - T - clear
    in_y = hy - T - clear
    gap = post + 2.0
    add_box(tris, -in_x + gap, in_x - gap, -in_y, -in_y + rim_t, -rim_h, 0.0)  # front rim
    add_box(tris, -in_x + gap, in_x - gap, in_y - rim_t, in_y, -rim_h, 0.0)    # back rim
    add_box(tris, -in_x, -in_x + rim_t, -in_y + gap, in_y - gap, -rim_h, 0.0)  # left rim
    add_box(tris, in_x - rim_t, in_x, -in_y + gap, in_y - gap, -rim_h, 0.0)    # right rim

    # 3. Top-left 15-degree sloped Rain Sensor mount (54x40mm plate -> 58x44mm outer cradle)
    # Slopes down toward -Y so rainwater runs off cleanly; wire hole at high +Y edge
    rx0, rx1 = -68.0, -10.0   # 58mm wide
    ry0, ry1 = -24.0, 20.0    # 44mm deep
    slope_drop = (ry1 - ry0) * math.tan(math.radians(15.0))  # ~11.8mm rise
    # Split wedge around wire hole at X=-42..-36, Y=14..20 so wire passes right through!
    add_wedge_y(tris, rx0, rx1, ry0, 14.0, lid_t, 2.0, 2.0 + (14.0 - ry0) * math.tan(math.radians(15.0)))
    z_mid = 2.0 + (14.0 - ry0) * math.tan(math.radians(15.0))
    z_hi = 2.0 + slope_drop
    add_wedge_y(tris, rx0, -42.0, 14.0, ry1, lid_t, z_mid, z_hi)
    add_wedge_y(tris, -36.0, rx1, 14.0, ry1, lid_t, z_mid, z_hi)
    # Raised side retainer lips (2mm wide) to keep 54x40mm rain board aligned
    add_wedge_y(tris, rx0, rx0 + 2.0, ry0, ry1, lid_t + 2.0, 2.5, slope_drop + 2.5)
    add_wedge_y(tris, rx1 - 2.0, rx1, ry0, ry1, lid_t + 2.0, 2.5, slope_drop + 2.5)
    add_box(tris, rx0, rx1, ry1 - 2.0, ry1, lid_t + z_hi, lid_t + z_hi + 2.5)  # top lip

    # 4. Underside-right ATGM336H GPS Ceramic Antenna cradle (25x25x4mm -> 26x26mm inner pocket)
    # Centered at X=+36, Y=0, far away from copper rain plate for clear sky reception!
    gx, gy = 36.0, 0.0
    half_in = 13.2  # 26.4mm inner clearance for 25mm antenna
    wall_g = 2.2
    depth_g = 6.5
    add_box(tris, gx - half_in - wall_g, gx - half_in, gy - half_in - wall_g, gy + half_in + wall_g, -depth_g, 0.0)
    add_box(tris, gx + half_in, gx + half_in + wall_g, gy - half_in - wall_g, gy + half_in + wall_g, -depth_g, 0.0)
    add_box(tris, gx - half_in, gx + half_in, gy - half_in - wall_g, gy - half_in, -depth_g, 0.0)
    # Open slot on +Y edge for the IPEX antenna cable
    add_box(tris, gx - half_in, gx - 4.0, gy + half_in, gy + half_in + wall_g, -depth_g, 0.0)
    add_box(tris, gx + 4.0, gx + half_in, gy + half_in, gy + half_in + wall_g, -depth_g, 0.0)

    return tris


def write_stl(path, tris, header_text):
    header = header_text.encode("ascii", errors="ignore")[:80].ljust(80, b"\x00")
    with open(path, "wb") as f:
        f.write(header)
        f.write(struct.pack("<I", len(tris)))
        for a, b, c in tris:
            n = tri_normal(a, b, c)
            f.write(struct.pack("<12fH", *n, *a, *b, *c, 0))


def render_preview(body_tris, lid_tris, out_png):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    fig = plt.figure(figsize=(14, 6.2), facecolor="#0b1221")
    views = [
        ("Mặt trước & Hông phải (OLED + Cảm biến bụi Sharp)", 24, -55),
        ("Mặt sau & Hông trái (USB-C, DC, 4G SMA + SHT31)", 24, 125),
    ]
    lid_lifted = [((a[0], a[1], a[2] + H + 18.0), (b[0], b[1], b[2] + H + 18.0), (c[0], c[1], c[2] + H + 18.0)) for a, b, c in lid_tris]

    for idx, (title, elev, azim) in enumerate(views, start=1):
        ax = fig.add_subplot(1, 2, idx, projection="3d", facecolor="#0b1221")
        body_col = Poly3DCollection(body_tris, facecolor="#1d4ed8", edgecolor="#0f172a", linewidths=0.2, alpha=0.88)
        lid_col = Poly3DCollection(lid_lifted, facecolor="#0ea5a4", edgecolor="#0f172a", linewidths=0.2, alpha=0.92)
        ax.add_collection3d(body_col)
        ax.add_collection3d(lid_col)
        ax.set_xlim(-95, 95)
        ax.set_ylim(-75, 75)
        ax.set_zlim(0, 115)
        ax.set_box_aspect((190, 150, 115))
        ax.view_init(elev=elev, azim=azim)
        ax.set_title(title, color="#f3f7fd", fontsize=11, fontweight="bold", pad=10)
        ax.tick_params(colors="#93a8c3", labelsize=8)
        ax.set_xlabel("X (mm)", color="#93a8c3", fontsize=8)
        ax.set_ylabel("Y (mm)", color="#93a8c3", fontsize=8)
        ax.set_zlabel("Z (mm)", color="#93a8c3", fontsize=8)
        for pane in (ax.xaxis.pane, ax.yaxis.pane, ax.zaxis.pane):
            pane.set_facecolor((0.07, 0.11, 0.19, 0.6))
            pane.set_edgecolor((0.15, 0.22, 0.35, 0.5))

    plt.tight_layout()
    plt.savefig(out_png, dpi=150, facecolor="#0b1221")
    plt.close(fig)


if __name__ == "__main__":
    body = build_body()
    lid = build_lid()
    body_path = os.path.join(OUT_DIR, "Than_hop_v2.stl")
    lid_path = os.path.join(OUT_DIR, "Nap_hop_v2.stl")
    preview_path = os.path.join(OUT_DIR, "preview_enclosure_v2.png")
    write_stl(body_path, body, "HeatWatch v2 Body 160x105x68mm")
    write_stl(lid_path, lid, "HeatWatch v2 Lid 160x105mm Rain+GPS")
    render_preview(body, lid, preview_path)
    print(f"OK: {body_path} ({len(body)} tris)")
    print(f"OK: {lid_path} ({len(lid)} tris)")
    print(f"OK: {preview_path}")
