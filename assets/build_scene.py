"""Optional seasonal study in real 3D. Run in a fresh Blender process after init --demo."""
import json
from math import sin, cos, sqrt, pi
from pathlib import Path
import random

import bpy
from mathutils import Vector as V, Matrix

ROOT = Path(__file__).resolve().parent
film = json.loads((ROOT / "film.json").read_text(encoding="utf-8"))
target = ROOT / film["scene"]
if target.exists():
    raise FileExistsError(f"保留已有工程，请先更改 film.json 的 scene 文件名 {target}")
shots, first = film["shots"], film["first_frame"]
total, fps = shots[-1]["end"], film["fps"]
rng = random.Random(1309)
rand = rng.uniform
tau = 2*pi
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 12
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 4
sc.cycles.diffuse_bounces = 1
sc.cycles.transmission_bounces = 3
sc.render.resolution_x = film["width"]
sc.render.resolution_y = film["height"]
sc.render.resolution_percentage = 100
sc.render.fps, sc.render.fps_base = fps, 1
sc.frame_start, sc.frame_end = first, first + total - 1
sc.unit_settings.system = "METRIC"
sc.view_settings.view_transform = "AgX"
try:
    sc.view_settings.look = "AgX - Medium High Contrast"
except TypeError:
    pass


def collection(name):
    group = bpy.data.collections.new(name)
    sc.collection.children.link(group)
    return group


def obj(name, data, loc=(0, 0, 0), parent=None):
    item = bpy.data.objects.new(name, data)
    group.objects.link(item)
    item.parent, item.location = parent, loc
    if data is None:
        item.empty_display_size = .04
    return item


def at(o, field, i, value):
    setattr(o, field, value)
    o.keyframe_insert(data_path=field, frame=first+i)


def intervals():
    parts = {}
    for s in shots:
        key = s["beat"]
        left = parts.get(key, (s["start"],))[0]
        parts[key] = (left, s["end"])
    return parts


parts = intervals()


def moment(phase, u, fallback):
    if phase not in parts:
        return round(fallback*(total-1))
    start, end = parts[phase]
    return round(start+(end-start-1)*u)


def ease(t):
    u = min(1, max(0, t))
    return u*u*(3-2*u)


def visibility(item, phase):
    # The check is baked into object keys so the saved file needs no external driver.
    a, b = parts.get(phase, (total+2, total+3))
    for i, hide in ((a-1, True), (a, False), (b, True)):
        for field in ("hide_viewport", "hide_render"):
            at(item, field, i, hide)


def material(name, rgb, rough=.56, glow=0, trans=0, texture=None, glass=False):
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    m.diffuse_color = (*rgb, 1)
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    shader = nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*rgb, 1)
    shader.inputs["Roughness"].default_value = rough
    if glow:
        shader.inputs["Emission Color"].default_value = (*rgb, 1)
        shader.inputs["Emission Strength"].default_value = glow
    if glass:
        shader.inputs["Transmission Weight"].default_value = .91
        shader.inputs["IOR"].default_value = 1.333
    if trans:
        leaf = nodes.new("ShaderNodeBsdfTranslucent")
        leaf.inputs[0].default_value = (*rgb, 1)
        mix = nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = trans
        link(shader.outputs[0], mix.inputs[1])
        link(leaf.outputs[0], mix.inputs[2])
        link(mix.outputs[0], nodes.get("Material Output").inputs[0])
    if texture:
        scale, depth = texture
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 4
        link(nodes.new("ShaderNodeTexCoord").outputs["Object"], noise.inputs["Vector"])
        ramp = nodes.new("ShaderNodeValToRGB")
        for k, gain in ((0, .18), (1, 1.68)):
            ramp.color_ramp.elements[k].position = (.23, .75)[k]
            if name == "Gold":
                gain = (.68, 1.16)[k]
            ramp.color_ramp.elements[k].color = (*[c*gain for c in rgb], 1)
        link(noise.outputs[0], ramp.inputs[0])
        link(ramp.outputs[0], shader.inputs["Base Color"])
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Distance"].default_value = depth
        bump.inputs["Strength"].default_value = .49
        link(noise.outputs[0], bump.inputs["Height"])
        link(bump.outputs[0], shader.inputs["Normal"])
    return m


earth = material("Earth", (.083, .032, .011), .92, texture=(104, .014))
pebble = [material("Loam", (.065*v, .034*v, .017*v), .88) for v in (.32, .61, 1, 1.8, 3.7)]
stem = material("Stem", (.125, .288, .028), trans=.13)
greens = [material("Blade", (.063*v, .189*v, .012*v), trans=.30, texture=(36, .0018)) for v in (.60, 1, 1.57)]
rib = material("Leaf vein", (.265, .447, .054), trans=.21)
sepals = material("Sepal", (.103, .22, .013), trans=.14)
yellows = [material("Gold", (1.08, g, .002), trans=.26, texture=(47, .0012)) for g in (.31, .44, .61)]
gold = material("Pollen", (1.05, .42, .011), trans=.11)
brown = material("Seeds", (.099, .027, .006), .86, texture=(690, .0007))
florets = [material("Floret", rgb, .71) for rgb in ((.058, .014, .004), (.23, .058, .008), (.59, .144, .009))]
water = material("Dew", (.93, .98, 1), .087, glass=True)
horizon = [material("Ridge", rgb) for rgb in ((.092, .161, .074), (.15, .225, .163), (.28, .355, .307))]
hedge = [material("Tree", (.063*v, .117*v, .053*v), .89, texture=(6, .61)) for v in (.51, .8, 1.01, 1.43)]


class Surface:
    """Small indexed mesh builder. Assemble far plants once and link them as instances."""
    def __init__(self):
        self.vertices, self.faces, self.slots, self.shaders = [], [], [], []

    def face(self, indices, mat):
        if mat not in self.shaders:
            self.shaders.append(mat)
        self.faces.append(indices)
        self.slots.append(self.shaders.index(mat))

    def patch(self, rows, mat, closed=False):
        base, width = len(self.vertices), len(rows[0])
        for row in rows:
            self.vertices.extend(row)
        for i in range(len(rows)-1):
            a = base + width*i
            for j in range(width if closed else width-1):
                k = (j+1) % width
                self.face((a+j, a+k, a+width+k, a+width+j), mat)

    def ball(self, center, radii, mat, n=12, m=7):
        x, y, z = center
        a, b, c = radii
        rows = []
        for i in range(m+1):
            phi = (i/m-.5)*pi
            rows.append([(x+a*cos(phi)*cos(j*tau/n), y+b*cos(phi)*sin(j*tau/n), z+c*sin(phi)) for j in range(n)])
        self.patch(rows, mat, True)

    def tube(self, points, radii, mat, sides=8):
        rows = []
        for i, p in enumerate(points):
            direction = V(points[min(i+1, len(points)-1)])-V(points[max(0, i-1)])
            up = V((1, 0, 0)) if abs(direction.normalized().x) < .8 else V((0, 1, 0))
            a = direction.cross(up).normalized()
            b = direction.normalized().cross(a)
            rows.append([V(p) + radii[i]*(cos(j*tau/sides)*a+sin(j*tau/sides)*b) for j in range(sides)])
        self.patch(rows, mat, True)

    def mesh(self, name, smooth=True):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices, [], self.faces)
        for m in self.shaders:
            mesh.materials.append(m)
        for f, slot in zip(mesh.polygons, self.slots):
            f.material_index = slot
            f.use_smooth = smooth
        mesh.update()
        return mesh


def surface(z, x, y):
    return z + .042*sin(1.25*x) + .027*sin(1.2*y) + .023*sin(8.4*x)


group = collection("01 • Valley")
soil = Surface()
soil.patch([[(x*.135, y*.32, surface(-.006, x*.135, y*.32)) for x in range(-109, 110)] for y in range(-31, 86)], earth)
obj("Soil bed", soil.mesh("Furrows"))
clods = Surface()
for i in range(2420):
    density = .21 if i<540 else (1.29 if i<1510 else 3.9)
    x, y = rand(-1, 1)*density, rand(-1, 1)*density
    r = rand(.001, .012) * (.53 if i < 540 else 1)
    z = surface(-.004, x, y) - (.022 if x*x+y*y < .00085 else 0)
    clods.ball((x, y, z), (r, rand(.57, 1.34)*r, rand(.44, .91)*r), rng.choice(pebble), 6, 4)
obj("Pebbles", clods.mesh("Pebbles"))
stubble = Surface()
for i in range(4150):
    x, y = rand(-9, 9), rand(-4.6, 11)
    if x*x+y*y < .055:
        continue
    z = surface(-.017, x, y)
    for blade_index in range(4):
        h, dx, dy = rand(.028, .099), rand(-.035, .035), rand(-.044, .044)
        stubble.patch([[(x-.004, y, z), (x+.004, y+.001, z)],
                       [(x+dx*.32-.005, y+dy*.32, z+.66*h), (x+dx*.32+.005, y+dy*.32, z+.66*h)],
                       [(x+dx, y+dy, z+h), (x+dx+.0004, y+dy, z+h)]], rng.choice((rib, greens[0], greens[1], pebble[3])))
obj("Meadow grass", stubble.mesh("Grass"))

for k in range(3):
    m = Surface()
    rows = []
    for z in (-4, .16, 1, 1.4):
        rim = []
        for i in range(128):
            t = tau*i/128
            d = 17 + k*5.9 + z*1.25
            h = (1.25+1.01*k+.57*cos(t*5+k)+.48*sin(t*8+k*7)+.219*sin(23*t+k))*z
            rim.append((d*cos(t), d*sin(t), h))
        rows.append(rim)
    m.patch(rows, horizon[k], True)
    obj("Distant hills", m.mesh("Ridge"))
woods = Surface()
for i in range(193):
    x, y = rand(-18, 18), rand(12.7, 17.8)
    h = rand(.58, 2.2)
    for k in range(10):
        r = rand(.09, .49)
        woods.ball((x+rand(-.66, .66), y+rand(-.4, .4), h*rand(.26, .91)), (r, r, r*1.12), rng.choice(hedge), 8, 5)
obj("Hedgerow", woods.mesh("Thicket"))

group = collection("02 • Leaves")
hero = obj("Hero plant", None)
H = 1.72
HEAD = V((0, -.067, H))
angle = 1.21
RX = Matrix.Rotation(angle, 3, "X")


def axis(z):
    return V((.019*sin(z*pi/H), -.067*(z/H)**6, z))


def blade(t, u, z, direction, length):
    d = V((cos(direction), sin(direction), 0))
    cross = V((-d.y, d.x, 0))
    width = (.34*length*(.035 + sin(pi*t)**.7)*(1.32-.70*t))*(1+.044*sin(43*t))
    height = length*(.21*sin(t*pi) - .096*t + .092*u*u*sin(pi*t) + .023*cos(13*t)*abs(u) + .13*t*sin(direction*2.2))
    return axis(z) + d*length*(.09+t) + cross*width*u + V((0, 0, height))


def plant_body(near):
    m = Surface()
    k = 32 if near else 10
    m.tube([axis(i*H/k) for i in range(k+1)], [.0165-.009*i/k for i in range(k+1)], stem, 12 if near else 6)
    for j in range(12 if near else 9):
        z = .15 + j*(.124 if near else .164)
        direction, length = j*2.40+.3, .28+.20*sin(j*.34+.32)
        if near and j == 6:
            z, direction, length = .913, -.85, .499
        n, w = (24, 10) if near else (7, 4)
        def site(t, u):
            return blade(t, u, z, direction, length)
        m.tube([axis(z), site(.018, 0)], [.0065, .0043], stem, 5)
        m.patch([[site(t/n, 2*r/w-1) for r in range(w+1)] for t in range(n+1)], greens[j % len(greens)])
        if near:
            m.tube([site(i/15, 0) + V((0, 0, .0008)) for i in range(16)],
                   [.0033-.003*j/15 for j in range(16)], rib, 5)
            for t in (.12, .25, .39, .54, .69):
                for sign in (-1, 1):
                    m.tube([site(t+i*.031, sign*.151*i) + V((0, 0, .0005)) for i in range(6)],
                           [.0011-i*.000164 for i in range(6)], rib, 4)
    return m


trunk = obj("Stem and leaves", plant_body(True).mesh("Leaf structure"), parent=hero)
head = obj("Flower head", None, HEAD, hero)
head.rotation_euler.x = angle

# Closed and open forms share topology. The stem, disk and camera are independent of petal motion.
def rosette(near, openness):
    m = Surface()
    for layer, count in enumerate((29, 22, 18) if near else (16, 11, 10)):
        is_leaf = layer == 2
        for j in range(count):
            a = (j+.43*layer)*tau/count + .027*sin(j*13.5)
            fraction = ease((openness - (.04*layer + .088*sin(j*3.16)))*1.19)
            if is_leaf:
                fraction = ease(openness*2.3)
            radius = (.107, .101, .115)[layer] if near else .099
            length = (.158+.013*cos(j*.9))*(1-.13*layer)
            lift = (1-fraction)*(2.34 if is_leaf else 2.13) + fraction*((-.29, .074, -1.0)[layer]+.217*sin(j*2.74))
            n, w = (11, 6) if near else (4, 2)
            curve = []
            for i in range(n+1):
                t = i/n
                yaw = a + .08*t*sin(j*9)
                row = []
                for k in range(w+1):
                    q = k*2/w-1
                    x = length*(t + .022*q*q*sin(t*pi))
                    y = (.017+.005*layer)*q*(sin(t*pi)**.67+.035)*(1+.23*fraction)
                    z = .017*sin(t*pi)-.009*cos(2*t*pi)*t+.012*q*q*sin(pi*t) + .0027*cos(q*3*pi)*sin(pi*t)
                    if is_leaf and not fraction:
                        z *= 1.5
                    radial = radius + x*cos(lift) - z*sin(lift)
                    height = -.021*layer + x*sin(lift)+z*cos(lift) - .003
                    if is_leaf:
                        seal = (1-fraction)
                        radial = radial*fraction + (.149*sin(.86+2.24*t))*seal
                        height = height*fraction + (.047-.127*cos(.86+2.24*t))*seal
                        y += .015*q*seal
                    row.append((radial*cos(yaw)-y*sin(yaw), radial*sin(yaw)+y*cos(yaw), height))
                curve.append(row)
            m.patch(curve, sepals if is_leaf else yellows[(j+2*layer) % 3])
    return m


def disk(m, near):
    m.ball((0, 0, -.011), (.116, .116, .038), brown, 54 if near else 12, 12 if near else 5)
    m.ball((0, 0, -.025), (.108, .108, .037), sepals, 24 if near else 9, 5)
    if near:
        for j in range(976):
            a = j*2.39996323
            r = .113*sqrt((j+.5)/976)
            z = -.010 + .038*sqrt(1-(r/.117)**2)
            x, y = r*cos(a), r*sin(a)
            shade = florets[min(2, int(r*24.3))]
            m.ball((x, y, z), (.00357, .00357, .00465), shade, 6, 4)
            if r > .081:
                m.ball((x, y, z+.004), (.0017, .0017, .0024), gold, 5, 3)


def flower_control(item, shape, delay):
    item.shape_key_add(name="Bud")
    opened = item.shape_key_add(name="Bloom")
    for target_point, p in zip(opened.data, shape):
        target_point.co = p
    start, stop = moment("finish", .04, .46), moment("finish", .85, .73)
    for i, value in ((start+delay, 0), (stop+delay, 1)):
        at(opened, "value", i, value)


center = Surface()
disk(center, True)
core = obj("Spiral florets", center.mesh("Fibonacci phyllotaxis"), parent=head)
petals = obj("Opening petals", rosette(True, 0).mesh("Corolla"), parent=head)
flower_control(petals, rosette(True, 1).vertices, 0)
# Cotyledons have their own proportions. The edit jumps to the later, leafy plant.
seedling = obj("Seedling", None)
shoot = Surface()
shoot.tube([(0, 0, -.015), (-.003, 0, .028), (0, 0, .051)], [.003, .0026, .002], rib, 12)
shoot.ball((0, 0, .052), (.0036, .0027, .0046), greens[1])
sprout = obj("Hypocotyl", shoot.mesh("Shoot"), parent=seedling)
visibility(sprout, "touch")
end_touch = parts["touch"][1]
for frame, height in ((0, -.078), (end_touch*.45, -.017), (end_touch-1, 0)):
    at(seedling, "location", frame, (0, 0, height))
for k in range(2):
    leaf = Surface()
    length = .042-.007*k
    def lsite(t, u):
        return (t*length, u*.0137*sqrt(max(0, sin(pi*t))),
                .009*sin(pi*t) + .0031*u*u*sin(pi*t) - .004*t)
    leaf.patch([[lsite(i/20, j/5-1) for j in range(11)] for i in range(21)], greens[2-k])
    leaf.tube([lsite(i/12, 0) for i in range(13)], [.0007-i*.000045 for i in range(13)], rib, 6)
    cotyledon = obj("Cotyledon", leaf.mesh("Seed leaf"), (0, 0, .051), seedling)
    visibility(cotyledon, "touch")
    for frame, tilt in ((0, -1.05), (end_touch*.42, -.81), (end_touch-1, -.28-.22*k)):
        at(cotyledon, "rotation_euler", frame, (.21 - k*.33, tilt, .11 + pi*k))
for item in (trunk, core, petals):
    for frame, hide in ((0, True), (end_touch, False)):
        for flag in ("hide_render", "hide_viewport"):
            at(item, flag, frame, hide)
growth = [(0, .014), (moment("touch", 1, .17), .066), (moment("place", 1, .24), .16),
          (moment("build", 1, .47), .64), (moment("turn", 1, .51), .64),
          (moment("return", 1, .58), .94), (moment("inside", .92, .65), 1)]
growth = sorted(dict(growth).items())
for i, size in growth:
    at(hero, "scale", i, (size,)*3)
for i, size in ((0, .018), (moment("turn", .94, .45), .146), (moment("return", .95, .52), .49),
                (moment("inside", 1, .59), .77), (moment("finish", .43, .69), 1)):
    at(head, "scale", i, (size,)*3)
for i, bend in ((0, .22), (moment("inside", .51, .49), .63), (moment("finish", .71, .67), angle)):
    at(head, "rotation_euler", i, (bend, 0, 0))


# Linked field meshes use the same botanical construction with fewer faces and staggered keys.
group = collection("03 • Field")
young, mature = plant_body(False), plant_body(False)


def append_head(m, full):
    bloom = rosette(False, full)
    disk(bloom, False)
    base = len(m.vertices)
    m.vertices.extend(HEAD + RX @ V(p) * (1 if full else .24) for p in bloom.vertices)
    for f, i in zip(bloom.faces, bloom.slots):
        m.face([v+base for v in f], bloom.shaders[i])


append_head(young, False)
append_head(mature, True)
types = []
for row in range(17):
    for col in range(-12, 13):
        x = col*.765 + rand(-.102, .102)
        y = row*.786 + rand(-.151, .151)
        if (row == 0 and abs(col) < 2) or (row == 1 and col == 0):
            continue
        kind = (row*11+col*7) % 5
        data = young.mesh("Field variety") if len(types) < 5 else types[kind]
        plant = obj("Sunflower", data, (x, y, surface(-.008, x, y)))
        if len(types) < 5:
            flower_control(plant, mature.vertices, round((len(types)-2.4)*.037*total))
            types.append(data)
        factor = rand(.71, 1.19)
        plant.rotation_euler = (rand(-.061, .061), rand(-.076, .076), rand(-.56, .56))
        offset = round(rand(-.039, .049)*total)
        if row < 11:
            home = tuple(plant.rotation_euler)
            for j in range(14):
                sway = .053*sin(j*2.1+.73*x+y)
                at(plant, "rotation_euler", j*(total-1)/13, (home[0], home[1]+sway, home[2]+sway*.59))
        for i, size in growth:
            at(plant, "scale", i+offset, (size*factor,)*3)


# Rain lines and a moving droplet are photographed with a short focus distance.
group = collection("04 • A shower")
rain = Surface()
for j in range(590):
    x, y, z = rand(-1.1, 1.1), rand(-.54, 1.2), rand(-.41, 4.2)
    length = rand(.014, .088)
    rain.tube([(x, y, z), (x+.18*length, y, z-length)], [.00037, .00019], water, 3)
streaks = obj("Falling rain", rain.mesh("Streaks"))
visibility(streaks, "turn")
if "turn" in parts:
    a, b = parts["turn"]
    at(streaks, "location", a, (0, 0, 0))
    at(streaks, "location", b, (.558, 0, -3.1))
bead = Surface()
bead.ball((0, 0, 0), (.011, .011, .009), water, 22, 12)
drop = obj("Sliding droplet", bead.mesh("Drop"), parent=hero)
visibility(drop, "turn")
for j in range(18):
    u, v = rand(.36, .96), rand(-.78, .78)
    if abs(v) < .17:
        continue
    size = rand(.072, .32)
    point = blade(u, v, .913, -.85, .499) + V((0, 0, .0078*size))
    small = obj("Dew", drop.data, point, hero)
    small.scale = (size,)*3
    visibility(small, "turn")


def dew(u):
    return blade(.475+.416*u, .102*sin(u*pi), .913, -.85, .499) + V((0, 0, .009))


if "turn" in parts:
    a, b = parts["turn"]
    for i in range(a, b):
        at(drop, "location", i, dew(ease((i-a)/(b-a))))


group = collection("05 • Pollinator")
black = material("Velvet", (.022, .011, .005), .67)
eye = material("Eyes", (.008, .006, .005), .17)
wing = material("Wings", (.69, .79, .74), .15, glass=True)
bee = obj("Visitor", None, parent=head)
body = Surface()
body.ball((-.009, 0, .008), (.012, .0075, .0072), black, 24, 14)
body.ball((.005, 0, .0086), (.009, .0082, .0084), gold, 24, 12)
body.ball((.006, 0, .0094), (.0045, .00821, .00821), black, 20, 12)
body.ball((.0152, 0, .008), (.006, .0067, .0064), black)
for k in range(2):
    x = -.005-.008*k
    body.ball((x, 0, .008), (.0036, .00748, .00734), gold, 24, 10)
for side in (-1, 1):
    body.ball((.0173, side*.005, .0092), (.0031, .0026, .0038), eye)
    body.tube([(.018, side*.003, .012), (.022, side*.0051, .017),
               (.027, side*.007, .0151)], [.00058, .00047, .00031], black, 6)
    for index in range(3):
        p = .011 - index*.0097
        body.tube([(p, side*.002, .008), (p, side*.01, .0086),
                   (p-.003, side*.014, .0004), (p+.0003, side*.015, 0)], [.0009, .0011, .00065, .00034], black, 6)
    for k in range(2):
        fan = Surface()
        width, span = (.005, .018) if not k else (.003, .012)
        fan.ball((0, span*side, 0), (width, span, .0003), wing, 18, 5)
        for x in (-1, 0, 1):
            fan.tube([(0, 0, 0), (x*width, side*span, .00029), (0, side*span*2, 0)],
                     [.00018, .00012, .00006], brown, 5)
        leaf = obj("Wing", fan.mesh("Venation"), (.006-.006*k, .003*side, .015), bee)
        visibility(leaf, "payoff")
        if "payoff" in parts:
            a, b = parts["payoff"]
            for i in range(a, b):
                u = (i-a)/(b-a)
                flap = .47+.39*sin(i*2.31)*(1-ease(u*2.1))
                at(leaf, "rotation_euler", i, (side*flap, 0, side*(.74+.33*k)))
bug = obj("Bumblebee", body.mesh("Body and legs"), parent=bee)
visibility(bug, "payoff")


def landing(u):
    distance = 1-ease(u/.52)
    return V((.055-.065*distance+.013*u, .019+.026*distance, .029+.052*distance+.001*sin(8*u)))


if "payoff" in parts:
    a, b = parts["payoff"]
    for i in range(a, b):
        u = (i-a)/(b-a)
        at(bee, "location", i, landing(u))
        at(bee, "rotation_euler", i, (.071*cos(12*u), .16, -.32+.51*u))

group = collection("06 • Sky and lenses")
world = bpy.data.worlds.new("Open sky")
sc.world = world
if not world.node_tree:
    world.use_nodes = True
sky = world.node_tree.nodes.new("ShaderNodeTexSky")
sky.sky_type = "MULTIPLE_SCATTERING" if bpy.app.version >= (5, 0, 0) else "NISHITA"
sky.sun_disc = False
sky.sun_rotation = 2.8
background = world.node_tree.nodes.get("Background")
world.node_tree.links.new(sky.outputs[0], background.inputs[0])
sun = obj("Sun", bpy.data.lights.new("Key", "SUN"), (-5, -4, 7))
sun.data.angle = .079
sun.rotation_euler = V((.74, .77, -.96)).to_track_quat("-Z", "Y").to_euler()


def light(frame, phase, u):
    elevation, strength, energy, tint = .56, .218, 4.8, (1, .833, .60)
    if phase == "touch":
        elevation, strength, energy = .34, .246, 5.55
    if phase == "build":
        elevation, energy = .43+.29*sin(pi*u), 5.6
    if phase == "turn":
        elevation, strength, energy = .44, .175, .36
        tint = (.58, .76, 1)
    if phase in ("inside", "return"):
        elevation, strength, energy = .28+.065*u, .239, 4.55
    if phase in ("wide", "title"):
        elevation, strength, energy = .36-.205*u, .234, 4.4-.72*u
        tint = (1, .818-.239*u, .567-.302*u)
    at(sky, "sun_elevation", frame, elevation)
    at(background.inputs[1], "default_value", frame, strength)
    at(sun.data, "energy", frame, energy)
    at(sun.data, "color", frame, tint)


def framing(beat, u):
    plant = hero.matrix_world
    bloom = head.matrix_world
    scale = hero.scale.x
    top = bloom.translation
    subject = top
    mm, aperture = 51, 6.3
    if beat == "touch":
        subject = seedling.matrix_world @ V((0, 0, .081-.025*ease(u)))
        delta = V((-.061+.117*u, -.136-.086*u, .022+.045*u))
        mm, aperture = 57, 15
    elif beat == "place":
        subject = V((0, .12*u, scale*1.11))
        delta = V((.081+.34*u, -.354-.904*u, .133+.293*u))
        mm, aperture = 45, 4.6
    elif beat == "build":
        subject = V((0, .23, scale))
        delta = V((1.32-2.19*u, -2.91-.32*u, 1.31-1.04*u))
        mm, aperture = 42, 5.6
    elif beat == "turn":
        subject = plant @ dew(ease(u))
        delta = V((.136, -.181-.021*u, .066))
        mm, aperture = 66, 15
    elif beat == "return":
        subject = top - V((0, 0, .22))
        delta = V((-.858+.53*u, -2.38+.806*u, .317-.58*u))
        mm, aperture = 44, 5.6
    elif beat == "inside":
        subject = plant @ axis(.77+.93*ease(u))
        delta = V((-.48+.815*u, -.49-.27*u, -.17-.23*u))
        mm, aperture = 34, 4.6
    elif beat == "finish":
        subject = top
        delta = V((-.56+.94*u, -.87-.76*u, .56-.121*u))
        mm, aperture = 47, 8.0
    elif beat == "payoff":
        subject = bloom @ (landing(u)+V((0, 0, .009)))
        delta = V((.092-.112*u, -.214, .107+.011*u))
        mm, aperture = 67, 16
    else:
        u = ease(u)
        subject = V((0, -.06+3.2*u, 1.59+.35*u))
        delta = V((.62+2.7*u, -2.18-8.26*u, .29+2.56*u))
        mm, aperture = 41-10*u, 6.3
    # The sensor covers the long edge. Keep close-ups wide enough in both orientations.
    aspect = film["width"]/film["height"]
    return subject, delta*max(1, aspect/(16/9)), mm, aperture


for shot in shots:
    phase = shot["beat"]
    a, b = parts[phase]
    cam = obj(shot["id"] + " " + phase, bpy.data.cameras.new(phase))
    cam.data.sensor_fit, cam.data.sensor_width = "HORIZONTAL", 36
    cam.data.clip_start = .001
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_blades = 8
    cam.data.dof.aperture_ratio = 1.055
    marker = sc.timeline_markers.new(shot.get("chapter") or shot["id"], frame=first+shot["start"])
    marker.camera = cam
    if shot["start"] == 0:
        sc.camera = cam
    for frame in range(shot["start"], shot["end"]):
        u = 1 if phase == "title" else (frame-a)/max(1, b-a-1)
        sc.frame_set(first+frame)
        subject, delta, mm, aperture = framing(phase, u)
        at(cam, "location", frame, subject+delta)
        at(cam, "rotation_euler", frame, (-delta).to_track_quat("-Z", "Y").to_euler())
        at(cam.data, "lens", frame, mm)
        at(cam.data.dof, "aperture_fstop", frame, aperture)
        at(cam.data.dof, "focus_distance", frame, delta.length)
        if frame in (shot["start"], shot["end"]-1, (shot["start"]+shot["end"]-1)//2):
            light(frame, phase, u)
sc.frame_set(first)
bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
