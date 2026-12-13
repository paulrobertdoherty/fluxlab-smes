"""Redraw the project figure from milestones.csv with Python and Pycairo."""
import csv
import math
from datetime import datetime, timedelta
from pathlib import Path

import cairo

folder = Path(__file__).resolve().parent
with (folder / 'milestones.csv').open() as data:
    records = list(csv.DictReader(data))
dates = [datetime.fromisoformat(r['recorded_pacific']) for r in records]
assert len(records) == 8 and dates == sorted(dates)
latest = records[4:]
assert all(r['mesh'] == '10' and abs(float(r['energy_kwh']) - 36678) < 5 for r in latest)
best = max(latest, key=lambda r: float(r['wh_kg']))

W, H = 1240, 922
surface = cairo.ImageSurface(cairo.FORMAT_RGB24, 2 * W, 2 * H)
ctx = cairo.Context(surface)
ctx.scale(2, 2)
white, ink, sub, grid = 'ffffff', '152D41', '486176', 'D9E3E9'
blue, teal, dark, warm = '50759F', '12877C', '005C57', '9C5111'
mass_colors = ['284F78', 'AACDE8', '0B7A71', 'F3BC6A']


def color(code):
    ctx.set_source_rgb(*(v / 255 for v in bytes.fromhex(code)))


def rect(x, y, width, height, code):
    color(code)
    ctx.rectangle(x, y, width, height)
    ctx.fill()


def rule(x, y, x2, y2, code=grid, width=1, dash=()):
    color(code)
    ctx.set_line_width(width)
    ctx.set_dash(dash)
    ctx.move_to(x, y)
    ctx.line_to(x2, y2)
    ctx.stroke()
    ctx.set_dash(())


def label(x, y, string, size, code=ink, weight='normal', align='left', limit=None):
    faces = {'normal': 'Lato', 'medium': 'Lato Semibold', 'bold': 'Lato', 'heavy': 'Lato Black'}
    ctx.select_font_face(faces[weight], cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if weight == 'bold' else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    text = str(string)
    ext = ctx.text_extents(text)
    x -= {'right': 1, 'center': .5, 'left': 0}[align] * ext.x_advance
    assert x >= 0 and x + ext.width <= W and ext.height < y < H, text
    assert limit is None or ext.x_advance <= limit, text
    color(code)
    ctx.move_to(x, y)
    ctx.show_text(text)
    ctx.new_path()


def center(x, y, text, size, shade=ink, weight='medium', limit=138):
    label(x, y, text, size, shade, weight, 'center', limit)


rect(0, 0, W, H, white)
label(44, 36, 'FLUXLAB    /    SUPERCONDUCTING MAGNETIC ENERGY STORAGE', 14, dark, 'heavy')
label(1196, 36, 'DECEMBER 4–11, 2026', 14, sub, 'heavy', 'right')
label(42, 84, 'Stored energy per kilogram of toroidal magnet', 40, ink, 'heavy')
label(44, 116, 'Selected simulations in time order. Each step is one milestone. Times are Pacific, rounded to the nearest minute.', 18, sub)
left, right = 73, 1196
dx = (right - left) / len(records)
middle = left + 4 * dx
base, scale = 466, 13.25
center((left + middle) / 2, 162, 'Early designs at different capacities', 20, blue, 'bold', 501)
center((right + middle) / 2, 162, 'Nb₃Sn at about 36.68 MWh  ·  Mesh level 10', 20, dark, 'bold', 532)
label(18, 179, 'Wh/kg', 15, sub, 'bold')
rule(middle, 143, middle, 562, grid)
for value in (0, 5, 10, 15, 20):
    yy = base - scale * value
    label(56, yy + 5, value, 16, sub, 'medium', 'right')
    if value == 20:
        rule(left, yy, right, yy, warm, 1.4, (6, 5))
        label(left + 5, yy - 8, '20 Wh/kg goal', 16, warm, 'bold')
    else:
        rule(left, yy, right, yy, 'A6B7C3' if not value else grid)

descriptions = [('REBCO', '2.25 MWh'), ('NbTi', '14.96 MWh'),
                ('NbTi · lower fill', '≈10.81 MWh'), ('Nb₃Sn', '14.96 MWh'),
                ('216 supports', '6 turns'), ('360 supports', '10 turns'),
                ('480 supports', '10 turns'), ('512 supports', '10 turns')]
for i, (r, date, names) in enumerate(zip(records, dates, descriptions)):
    x = left + (i + .5) * dx
    value = float(r['wh_kg'])
    y = base - scale * value
    shade = blue if i < 4 else dark if r == best else teal
    rect(x - 35, y, 70, base - y, shade)
    center(x, y - 6.5, f'{value:.2f}', 24, shade, 'heavy')
    date += timedelta(seconds=30)
    display = date.strftime('Dec %-d') if i < 2 else date.strftime('Dec %-d · %H:%M')
    center(x, 493, display, 15.5, ink, 'bold')
    center(x, 518, names[0], 16.5, ink)
    center(x, 539, names[1], 16, sub)
    if i >= 4:
        center(x, 559, str(r['bundles']) + ' bundles', 15.5, sub)

rule(44, 584, 1196, 584)
label(44, 623, 'Mass at matched energy', 27, ink, 'heavy')
for x, name, shade in zip((443, 633, 819, 1034),
                           ('Nb₃Sn conductor', 'Winding matrix', 'Carbon beams & ties', 'Titanium struts'),
                           mass_colors):
    rect(x, 609, 14, 14, shade)
    label(x + 22, 622, name, 16, ink, 'medium')
label(44, 660, 'Supports', 16, sub, 'bold')
label(160, 660, 'Component mass in tonnes', 16, sub, 'bold')
label(995, 660, 'Total (t)', 16, sub, 'bold', 'right')
label(1099, 660, 'Peak field', 16, sub, 'bold', 'right')
label(1196, 660, 'Wh/kg', 16, sub, 'bold', 'right')
for i, r in enumerate(latest):
    y = 689 + 40 * i
    best_row = r == best
    shade = dark if best_row else ink
    if best_row:
        rect(33, y - 20, 1174, 40, 'E6F5F1')
    label(44, y + 6, r['stations'], 18, shade, 'heavy' if best_row else 'bold')
    x, total_kg = 160, 0.
    for col, code, textcolor in zip(('conductor_kg', 'matrix_kg', 'carbon_kg', 'titanium_kg'),
                                    mass_colors, (white, ink, white, ink)):
        mass = float(r[col])
        width = mass * .000276
        rect(x, y - 14, width, 28, code)
        center(x + width / 2, y + 5.5, f'{mass/1000:,.0f}', 16, textcolor, 'bold')
        x += width
        total_kg += mass
    assert math.isclose(total_kg, float(r['mass_kg']))
    weight = 'heavy' if best_row else 'medium'
    label(995, y + 6, f'{total_kg/1000:,.1f}', 17, shade, weight, 'right')
    label(1099, y + 6, f"{float(r['peak_t']):.2f} T", 17, shade, weight, 'right')
    label(1196, y + 6, f"{float(r['wh_kg']):.2f}", 18, shade, 'heavy', 'right')
rule(44, 847, 1196, 847)
label(44, 875, 'Turns count poloidal revolutions per circuit. The final two designs use an experimental support model. Mass values round independently.', 15.5, sub, limit=1152)
label(44, 900, 'Sources include FluxLab campaign records, the headroom note and saved runs. Magnet mass excludes refrigeration, shielding and power conversion.', 15.5, sub, limit=1152)
surface.write_to_png(str(folder / 'progress.png'))
