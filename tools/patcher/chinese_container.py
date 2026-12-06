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


def metadata(plan, chinese='zh-hans'):
    result = dict(plan)
    result['LANG_OVL'] = list(plan.get('LANG_OVL', [])) + [
        chinese + ':' + spec for spec in plan.get('CHINESE_OVL', [])]
    result['authored'] = list(plan.get('authored', []))
    if plan.get('CHINESE_RESOURCES'):
        result['authored'] += ['@zh/module', '@zh/font', '@zh/names', '@zh/writes', '@zh/compact-font', '@zh/english-names']
        result['authored'] += ['SCN/' + spec.split(':')[1] for spec in plan['CHINESE_OVL']]
    return result


def components(data, plan, build_dir):
    zh = _resources()
    zh.validate(data)
    _, _, _, module_size, font_size, _, patch_size, _ = zh.HEADER.unpack_from(data)
    pieces = {
        '@zh/module': data[zh.MODULE_OFFSET:zh.MODULE_OFFSET+module_size],
        '@zh/font': data[zh.FONT_OFFSET:zh.FONT_OFFSET+font_size],
        '@zh/names': data[zh.NAMES_OFFSET:zh.NAMES_OFFSET+zh.NAME_COUNT*zh.NAME_SIZE],
        '@zh/writes': data[zh.PATCH_OFFSET:zh.PATCH_OFFSET+patch_size],
        '@zh/english-names': data[zh.EN_NAMES_OFFSET:zh.EN_NAMES_OFFSET+zh.NAME_COUNT*zh.NAME_SIZE],
        '@zh/compact-font': data[zh.UI_OFFSET:zh.UI_OFFSET+32+struct.unpack_from('<I',data,zh.UI_OFFSET+8)[0]*18]}
    overlays = {target for spec in plan['CHINESE_OVL'] for _, target in [spec.split(':')]}
    rows = []
    for row in plan['CHINESE_RESOURCES']:
        source = row['source']
        dest = 'SCN/' + Path(source).name if Path(source).name in overlays else '@zh/' + source
        current = (Path(build_dir) / source).read_bytes()
        if dest in pieces and pieces[dest] != current:
            raise ValueError('Chinese resource alias has different bytes')
        pieces[dest] = current
        rows.append(dict(name=row['name'], story=row['story'], signs=row['signs'], source=source, file=dest))
    descriptor = dict(format=1, module='@zh/module', font='@zh/font', names='@zh/names',
                      patch='@zh/writes', compact='@zh/compact-font', english_names='@zh/english-names', resources=rows)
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
