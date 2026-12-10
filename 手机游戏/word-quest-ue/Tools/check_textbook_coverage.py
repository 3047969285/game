"""Inventory the authored scene inputs and on-disk article maps for all six units."""
import argparse
import json
from pathlib import Path

from textbook_character_staging import resolve_cast
from textbook_reference_audit import reference_audit
from textbook_scene_contract import ROOT, asset_spec, level_path, props_for, read_asset_map, read_unit


def package_file(root, package, suffix):
    if not package or not package.startswith('/Game/'):
        return None
    relative = package.removeprefix('/Game/').split('.', 1)[0]
    path = root / 'Content' / (relative + suffix)
    return path if path.is_file() else None


def inventory(root=ROOT):
    mapping = read_asset_map(root / 'Content/Data/memory/kit_assets.json')
    units = []
    for number in range(1, 7):
        data = read_unit(number, root / f'Content/Data/memory/textbook_scenes/unit{number:02d}.json')
        refs = reference_audit(data, root)
        articles = []
        for article in data['articles']:
            map_name = level_path(data, article)
            scenes = []
            for scene in article['scenes']:
                sid = scene['id']
                replaced = set(scene.get('room', {}).get('replaces', ()))
                missing_kits = set()
                for prop in props_for(scene):
                    kit = prop['kit']
                    if kit in replaced:
                        continue
                    spec = asset_spec(mapping, kit)
                    if not package_file(root, spec.get('asset') or spec.get('path'), '.uasset'):
                        missing_kits.add(kit)
                missing_cast = []
                for person in scene.get('people', ()):
                    try:
                        resolve_cast(person, sid)
                    except ValueError:
                        missing_cast.append(person['role'])
                scenes.append({'id': sid, 'title': scene['title'], 'missing_kits': sorted(missing_kits),
                               'unassigned_cast': sorted(missing_cast)})
            articles.append({'section': article['section'], 'map': map_name,
                             'map_on_disk': package_file(root, map_name, '.umap') is not None,
                             'scenes': scenes})
        units.append({'unit': number, 'references': refs['status'],
                      'reference_errors': refs['errors'], 'articles': articles})
    return units


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'Saved/QA/textbook-coverage.json')
    args = parser.parse_args()
    report = inventory()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    for unit in report:
        articles = unit['articles']
        scenes = [scene for article in articles for scene in article['scenes']]
        maps = sum(article['map_on_disk'] for article in articles)
        kits = {kit for scene in scenes for kit in scene['missing_kits']}
        roles = sum(len(scene['unassigned_cast']) for scene in scenes)
        print(f"第 {unit['unit']} 单元：{len(scenes)} 幕，地图 {maps}/{len(articles)}，"
              f"待接入道具类型 {len(kits)}，待分配角色实例 {roles}，教材引用 {unit['references']}")
    if any(unit['reference_errors'] for unit in report):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
