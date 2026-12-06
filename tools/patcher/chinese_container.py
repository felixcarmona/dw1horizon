"""Rebuild the selected-language container from independently checked components.

Virtual components are absent from the ISO layout. Resources are derive holes;
program overlays keep the same binary-delta and regional table checks as other
languages. Container coordinates and checksum are regenerated after replay.
"""
from pathlib import Path
import struct
import sys


def _resources(tool_root=None):
    if tool_root is None:
        folder = Path(__file__).resolve().parent
        tool_root = folder / 'bundle' if (folder / 'bundle/tools').is_dir() else folder.parents[1]
    if str(tool_root) not in sys.path:
        sys.path.insert(0, str(tool_root))
    from tools import chinese_resources
    return chinese_resources


# Each Chinese variant: (language, the derive plan's key prefix, its virtual disc paths, its container). The same
# table is tools/chinese.py VARIANTS (tools/test_chinese.py checks they agree); the player's patcher carries only this.
VARIANTS = (('zh-hans', 'CHINESE', '@zh/', 'LANGZH.BIN'), ('zh-hant', 'CHINESE_HANT', '@zt/', 'LANGZT.BIN'))
PIECES = ('module', 'font', 'names', 'writes', 'compact-font', 'english-names')


def variant(language):
    for row in VARIANTS:
        if row[0] == language:
            return dict(language=row[0], plan=row[1], virtual=row[2], container=row[3])
    raise ValueError(f'unknown Chinese variant {language!r}')


def present(plan):
    """The variants whose resources the derive plan carries, in the registry's order."""
    return [row[0] for row in VARIANTS if plan.get(row[1] + '_RESOURCES')]


def metadata(plan, languages=None):
    """The plan with each variant's overlays among the language ones and its virtual pieces authored."""
    result = dict(plan)
    result['LANG_OVL'] = list(plan.get('LANG_OVL', []))
    result['authored'] = list(plan.get('authored', []))
    for language, key, virtual, _ in VARIANTS:
        if languages is not None and language not in languages:
            continue
        result['LANG_OVL'] += [language + ':' + spec for spec in plan.get(key + '_OVL', [])]
        if plan.get(key + '_RESOURCES'):
            result['authored'] += [virtual + piece for piece in PIECES]
            result['authored'] += ['SCN/' + spec.split(':')[1] for spec in plan[key + '_OVL']]
    return result


def components(data, plan, build_dir, language='zh-hans'):
    """The descriptor and the independently checked pieces of LANGUAGE's container DATA."""
    zh = _resources()
    v = variant(language)
    at = v['virtual']
    zh.validate(data)
    _, _, _, module_size, font_size, _, patch_size, _ = zh.HEADER.unpack_from(data)
    pieces = {
        at + 'module': data[zh.MODULE_OFFSET:zh.MODULE_OFFSET+module_size],
        at + 'font': data[zh.FONT_OFFSET:zh.FONT_OFFSET+font_size],
        at + 'names': data[zh.NAMES_OFFSET:zh.NAMES_OFFSET+zh.NAME_COUNT*zh.NAME_SIZE],
        at + 'writes': data[zh.PATCH_OFFSET:zh.PATCH_OFFSET+patch_size],
        at + 'english-names': data[zh.EN_NAMES_OFFSET:zh.EN_NAMES_OFFSET+zh.NAME_COUNT*zh.NAME_SIZE],
        at + 'compact-font': data[zh.UI_OFFSET:zh.UI_OFFSET+32+struct.unpack_from('<I',data,zh.UI_OFFSET+8)[0]*18]}
    overlays = {target for spec in plan[v['plan'] + '_OVL'] for _, target in [spec.split(':')]}
    rows = []
    for row in plan[v['plan'] + '_RESOURCES']:
        source = row['source']
        dest = 'SCN/' + Path(source).name if Path(source).name in overlays else at + source
        current = (Path(build_dir) / source).read_bytes()
        if dest in pieces and pieces[dest] != current:
            raise ValueError('Chinese resource alias has different bytes')
        pieces[dest] = current
        rows.append(dict(name=row['name'], story=row['story'], signs=row['signs'], source=source, file=dest))
    descriptor = dict(format=1, module=at + 'module', font=at + 'font', names=at + 'names',
                      patch=at + 'writes', compact=at + 'compact-font', english_names=at + 'english-names', resources=rows)
    if rebuild(descriptor, pieces) != data:
        raise ValueError('Chinese component replay differs from the build')
    return descriptor, pieces


def rebuild(descriptor, files, tool_root=None):
    """Read only the container's components, including lazy browser file sources."""
    zh = _resources(tool_root)
    if descriptor.get('format') != 1:
        raise ValueError('unsupported Chinese component recipe')
    loaded = {}
    def data(path):
        if path not in loaded:
            value = files[path]
            loaded[path] = value.read() if hasattr(value, 'read') else value
        return loaded[path]
    rows = [{**r, 'data': data(r['file'])} for r in descriptor['resources']]
    return zh.build(data(descriptor['module']), data(descriptor['font']), data(descriptor['patch']),
                    rows, data(descriptor['names']),
                    data(descriptor['compact']) if descriptor.get('compact') else None,
                    data(descriptor['english_names']) if descriptor.get('english_names') else None)
