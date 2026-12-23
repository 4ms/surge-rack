"""Write the element groups, names, and order of each module in plugin-mm.json.

  python3 element_layout.py SIMULATOR [SLUG ...]

Run it from the simulator run directory (see ../test/README.md). It reads each module's
elements with the simulator's --dump-elements, then sets the module's entry in plugin-mm.json:
  - "groups": the groups in GROUPS, then a "Mod N" group for each modulation input, with its
    "Show Mod N" button first, then the "ModN to X" params in the order of their knobs (with the
    moves in MOD_MOVES), then the "Mod N In" jack
  - "names": the names in GROUPS, "X" for each "ModN to X" param, "Mod N In" for each modulation input jack,
    "X Mod Display" for the display behind the X knob (which draws its mod depth arcs),
    "LCD Display" for the one other display (or the names in LCD_NAMES), shorter names for some long jack names, and the
    names in NAMES (which a knob's mod params and mod display also take)
  - "order": the panel's knobs and sliders, then its switches, then the params on the LCD,
    each in reading order, then the groups, then the jacks in reading order, then the
    LCD displays, with the moves in MOVES. Everything else follows, in the module's own order.
Elements are given by name, or by index ("param:N", "in:N", "out:N") if another element
has the same name. Other entries in plugin-mm.json are kept.
"""
import json, os, re, subprocess, sys
from collections import namedtuple

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_MM_JSON = os.path.join(HERE, '..', 'plugin-mm.json')

MOD_PARAM = re.compile(r'^Mod ?(\d+) to (.+)$')
SHOW_MOD = re.compile(r'^Show Mod (\d+)$')
# The modules name their modulation inputs differently (and QuadAD and QuadLFO count from 0)
MOD_JACK = re.compile(r'^(Modulation Signal|Modulator|Mod Input|Mod) \d+( In)?$')

SHORT_NAMES = [
    (re.compile(r'^Left \(or Mono merged\) Out$'), 'Left/Mono Out'),
]

# Names for elements whose own names are unclear, by module slug, then by element index
# ("param:N", "in:N", "out:N")
NAMES = {
    'SurgeXTFXBonsai': {
        'param:5': 'Saturation',
        'param:8': 'Dull',
        'param:1': 'Bass Boost Amount',
        'param:2': 'Bass Boost Dist.',
        'param:6': 'Noise Sens.',
        'param:7': 'Noise Gain',
        'param:0': 'Input Gain',
        'param:9': 'Output Gain',
        'param:10': 'Mix',
        'param:3': 'Bias Filter',
        'param:4': 'Type',
    },
    'SurgeXTFXDistortion': {
        'param:0': 'Pre Gain',
        'param:1': 'Pre Frequency',
        'param:2': 'Pre Bandwidth',
        'param:3': 'Pre High Cut',
        'param:6': 'Post Gain',
        'param:7': 'Post Frequency',
        'param:8': 'Post Bandwidth',
        'param:9': 'Post High Cut',
    },
    'SurgeXTFXFlanger': {
        'param:7': 'Feedback Depth',
        'param:8': 'Feedback Damping',
    },
    'SurgeXTDigitalRingMod': {
        'param:2': 'Link 2A to Out 1',
    },
    'SurgeXTQuadLFO': {
        'param:48': 'Mode',  # LFO Inter-operation Mode
    },
    'SurgeXTFXResonator': {
        'param:10': 'Output Gain',
    },
}

# Names for the LCD displays of modules with more than one, by module slug, in the order of their ids
LCD_NAMES = {
    'SurgeXTOSCWavetable': ['Plot Display', 'Wavetable Name Display'],
    'SurgeXTOSCWindow': ['Plot Display', 'Wavetable Name Display'],
    'SurgeXTVCF': ['Plot Display', 'Filter Model Display'],
    'SurgeXTWaveshaper': ['Plot Display', 'Waveshaper Type Display'],
}

# Elements to move in the order, by module slug: (element, the element or group it goes after),
# by index or group name
MOVES = {
    'SurgeXTFXChow': [('param:60', 'param:0')],  # Flip It Good after Threshold
    # Type after Unipolar, then Rotate Steps Left and Right after Last Loop Point
    'SurgeXTLFO': [('param:97', 'param:11'), ('param:98', 'param:91'), ('param:99', 'param:98')],
    'SurgeXTQuadLFO': [('param:48', 'Mod 4')],  # Mode after the Mod groups
}

# Mod params to move in the Mod groups, by module slug: (the name of the knob it modulates, the
# name of the knob whose mod param it goes after), with the names from NAMES
MOD_MOVES = {
    'SurgeXTFXResonator': [('Output Gain', 'Gain 3')],  # Output Gain just before Mix
}

# More groups, by module slug: the group name => its elements, by index, or (index, name) to give
# the element a name (which, unlike in NAMES, its mod params and mod display don't take). They
# come before the Mod groups.
# The firmware leaves out of a member's name any word that's also in its group's name, so a
# member keeps such a word only with a no-break space (NBSP) joining it to the next word.
NBSP = '\u00a0'
GROUPS = {
    # Each AD's Attack, Decay, Link EOC, Sum ENV (there's no 4th, param 31), AD vs AR, Attack
    # Curve, Mode, Decay Curve, and its jacks. The ADs' knobs and jacks are named from 0, but their
    # mod params from 1.
    'SurgeXTQuadAD': {
        f'AD {n + 1}': [(f'param:{n}', 'Attack'), (f'param:{4 + n}', 'Decay')]
                       + [f'param:{i}' for i in (24 + n, 28 + n) if i != 31]
                       + [(f'param:{20 + n}', f'AD{NBSP}vs AR')]
                       + [f'param:{i}' for i in (12 + n, 8 + n, 16 + n)]
                       + [(f'in:{n}', 'Trigger/Gate In'), (f'out:{n}', 'ENV Out')]
        for n in range(4)
    },
    # Each LFO's Rate, Deform, Shape, Bipolar, and jacks. The firmware shows "Rate 1" in "LFO 1" as
    # "Rate", but "LFO 1 Out" would be just "Out".
    'SurgeXTQuadLFO': {
        f'LFO {n + 1}': [f'param:{i}' for i in (n, 4 + n, 8 + n, 12 + n)]
                        + [f'in:{n}', (f'out:{n}', f'LFO{NBSP}Out')]
        for n in range(4)
    },
    # Each band's Frequency, Resonance, Gain, and Extend Frequency
    'SurgeXTFXResonator': {
        f'Band {n + 1}': [f'param:{i}' for i in (3 * n, 3 * n + 1, 3 * n + 2, 60 + n)]
        for n in range(3)
    },
    'SurgeXTLFO': {
        'Steps': [f'param:{i}' for i in range(58, 74)],
        'Step Triggers': [f'param:{i}' for i in range(74, 90)],
    },
}

ELEMENT = re.compile(r'^\[\s*\d+\] (\S+)\s+x=\s*(\S+) y=\s*(\S+) w=\s*(\S+) h=\s*(\S+) "([^"]*)"'
                     r'(?: (param|input|output|light)=(\d+))?')

DISPLAY = 'DynamicGraphicDisplay'
KNOBS = {'Knob', 'KnobSnapped', 'Slider'}
SWITCHES = {'FlipSwitch', 'SlideSwitch'}
JACKS = {'JackInput', 'JackOutput'}
REF_PREFIX = {'param': 'param', 'input': 'in', 'output': 'out', 'light': 'light'}

# Elements whose centers are closer than this vertically are in the same row
ROW_MM = 5


class Element(namedtuple('Element', 'kind x y w h name id_kind id')):
    @property
    def center(self):
        return self.x + self.w / 2, self.y + self.h / 2

    def inside(self, other):
        cx, cy = self.center
        return other.x <= cx <= other.x + other.w and other.y <= cy <= other.y + other.h


def elements_of(sim, slug):
    r = subprocess.run([sim, '--dump-elements', f'SurgeXTRack:{slug}'], capture_output=True, text=True)
    elements = []
    for m in map(ELEMENT.match, r.stdout.splitlines()):
        if m:
            kind, x, y, w, h, name, id_kind, id = m.groups()
            elements.append(Element(kind, float(x), float(y), float(w), float(h), name, id_kind,
                                    None if id is None else int(id)))
    if r.returncode != 0 or not elements:
        sys.exit(f'{slug}: simulator --dump-elements failed ({r.returncode})\n{r.stderr[-2000:]}')
    return elements


def reading_order(elements):
    rows = []
    for el in sorted(elements, key=lambda el: el.center[1]):
        if rows and el.center[1] - rows[-1][0].center[1] < ROW_MM:
            rows[-1].append(el)
        else:
            rows.append([el])
    return [el for row in rows for el in sorted(row, key=lambda el: el.center[0])]


def layout(slug, elements):
    # Leave out the panel (the faceplate, see WithFaceplate): an unnamed display covering the module
    elements = [el for el in elements if not (el.kind == DISPLAY and not el.name and el.x == 0 and el.y == 0)]

    # The firmware matches names ignoring case
    count = {}
    for el in elements:
        count[el.name.lower()] = count.get(el.name.lower(), 0) + 1

    def index(el):
        return None if el.id is None else f'{REF_PREFIX[el.id_kind]}:{el.id}'

    def ref(el):
        if count[el.name.lower()] == 1 or el.id is None:
            return el.name
        return index(el)

    by_index = {index(el): el for el in elements if el.id is not None}
    overrides = NAMES.get(slug, {})
    moves = MOVES.get(slug, [])
    more_groups = {}
    group_names = {}
    for group, members in GROUPS.get(slug, {}).items():
        more_groups[group] = [m if isinstance(m, str) else m[0] for m in members]
        group_names |= {m[0]: m[1] for m in members if not isinstance(m, str)}
    used = overrides.keys() | {i for move in moves for i in move if ':' in i} | {
        i for members in more_groups.values() for i in members}
    if unknown := used - by_index.keys():
        sys.exit(f'{slug}: NAMES, MOVES, or GROUPS has elements it doesn\'t have: '
                 f'{", ".join(sorted(unknown))}')

    # The mod params of a knob are at its center, and so is the display behind it
    mod_targets = {}
    for el in elements:
        m = MOD_PARAM.match(el.name)
        if m and el.id_kind == 'param':
            mod_targets.setdefault(el.center, m.group(2))

    def mod_target_center(el):
        cx, cy = el.center
        return next((c for c in mod_targets if abs(c[0] - cx) < 0.05 and abs(c[1] - cy) < 0.05), None)

    def mod_target(el):
        center = mod_target_center(el)
        return None if center is None else mod_targets[center]

    # A knob's mod params and mod display take the knob's name from NAMES
    for i, name in overrides.items():
        el = by_index[i]
        if not MOD_PARAM.match(el.name) and (center := mod_target_center(el)):
            mod_targets[center] = name

    shows = {}
    mod_params = {}
    names = {}
    lcds = [el for el in elements if el.kind == DISPLAY and mod_target(el) is None]
    lcd_names = LCD_NAMES.get(slug, ['LCD Display'] if len(lcds) == 1 else [])
    if lcd_names and len(lcd_names) != len(lcds):
        sys.exit(f'{slug}: LCD_NAMES has {len(lcd_names)} names for {len(lcds)} displays')
    for el in elements:
        m = MOD_PARAM.match(el.name)
        show = SHOW_MOD.match(el.name)
        if m and el.id_kind == 'param':
            mod_params.setdefault(f'Mod {m.group(1)}', []).append(el)
            names[ref(el)] = mod_target(el)
        elif show and el.id_kind == 'param':
            shows[f'Mod {show.group(1)}'] = el
        elif el.kind == DISPLAY and (target := mod_target(el)):
            names[ref(el)] = f'{target} Mod Display'
        elif el in lcds and lcd_names:
            names[ref(el)] = lcd_names[lcds.index(el)]
        else:
            for pattern, short in SHORT_NAMES:
                if pattern.match(el.name):
                    names[ref(el)] = pattern.sub(short, el.name)

    # Mod N's input is the Nth one
    mod_jacks = sorted((el for el in elements if el.kind == 'JackInput' and MOD_JACK.match(el.name)),
                       key=lambda el: el.id)
    mod_jacks = {f'Mod {n}': el for n, el in enumerate(mod_jacks, 1)}

    groups = {group: [ref(by_index[i]) for i in members] for group, members in more_groups.items()}
    for group in sorted(shows.keys() | mod_params.keys()):
        members = [shows[group]] if group in shows else []
        knobs = reading_order(mod_params.get(group, []))
        for target, after in MOD_MOVES.get(slug, []):
            el = next(el for el in knobs if mod_target(el) == target)
            knobs.remove(el)
            knobs.insert(next(n for n, k in enumerate(knobs) if mod_target(k) == after) + 1, el)
        members += knobs
        if jack := mod_jacks.get(group):
            members.append(jack)
            names[ref(jack)] = f'{group} In'
        groups[group] = [ref(el) for el in members]

    grouped = {r for members in groups.values() for r in members}
    params = [el for el in elements if el.id_kind == 'param' and ref(el) not in grouped]
    on_lcd = [el for el in params if any(el.inside(lcd) for lcd in lcds)]
    on_panel = [el for el in params if el not in on_lcd]

    order = []
    order += [ref(el) for el in reading_order([el for el in on_panel if el.kind in KNOBS])]
    order += [ref(el) for el in reading_order([el for el in on_panel if el.kind not in KNOBS])]
    order += [ref(el) for el in reading_order(on_lcd)]
    order += list(more_groups) + sorted(groups.keys() - more_groups.keys())
    jacks = [el for el in elements if el.kind in JACKS and ref(el) not in grouped]
    order += [ref(el) for el in reading_order(jacks)]
    order += [ref(el) for el in lcds if lcd_names]

    if unknown := {after for _, after in moves if ':' not in after} - groups.keys():
        sys.exit(f'{slug}: MOVES has groups it doesn\'t have: {", ".join(sorted(unknown))}')
    for i, after in moves:
        order.remove(ref(by_index[i]))
        order.insert(order.index(after if after in groups else ref(by_index[after])) + 1, ref(by_index[i]))

    # NAMES and the names in GROUPS first (and instead of any made above)
    named = {ref(by_index[i]): name for i, name in (overrides | group_names).items()
             if name != by_index[i].name}
    names = named | {r: name for r, name in names.items() if r not in named}

    return groups, names, order


def dump(data):
    # One line per group, rather than one line per group member
    text = json.dumps(data, indent=4, ensure_ascii=False)
    # An NBSP looks like a space, so write it escaped
    text = text.replace(NBSP, '\\u00a0')
    return re.sub(r'\[\n\s+("[^\]]*?)\n\s+\]',
                  lambda m: '[' + ', '.join(s.strip() for s in m.group(1).split(',\n')) + ']', text) + '\n'


def main():
    sim = os.path.abspath(sys.argv[1])
    only = set(sys.argv[2:])

    with open(PLUGIN_MM_JSON) as f:
        data = json.load(f)

    for module in data['MetaModuleIncludedModules']:
        slug = module['slug']
        if only and slug not in only:
            continue
        groups, display, order = layout(slug, elements_of(sim, slug))
        for key, val in (('groups', groups), ('names', display), ('order', order)):
            if val:
                module[key] = val
            else:
                module.pop(key, None)
        print(f'{slug}: {len(groups)} groups, {sum(map(len, groups.values()))} grouped, {len(display)} names')

    with open(PLUGIN_MM_JSON, 'w') as f:
        f.write(dump(data))


if __name__ == '__main__':
    main()
