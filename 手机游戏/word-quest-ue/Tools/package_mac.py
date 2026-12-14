"""Build and archive a standalone Apple Silicon release under the project UE lock."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from textbook_scene_contract import level_path, read_unit
from ue_character_common import ROOT, default_engine_root, run_locked_command


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path, help='尚未存在的 Mac 发布目录')
    args = parser.parse_args()
    archive = args.archive.expanduser().resolve()
    if archive.exists():
        parser.error(f'发布目录已存在：{archive}')

    maps = ['/Game/Maps/L_Opening2090']
    for unit in range(1, 7):
        book = read_unit(unit)
        maps.extend(level_path(book, article) for article in book['articles'])
    for package in maps:
        source = ROOT / 'Content' / (package.removeprefix('/Game/') + '.umap')
        if not source.is_file():
            raise SystemExit(f'无法打包：缺少地图 {package}')

    logs = ROOT / 'Saved/Release'
    batch = default_engine_root() / 'Engine/Build/BatchFiles'
    project = '-project=' + str(ROOT / 'WordQuestUE.uproject')
    result = run_locked_command([
        str(batch / 'Mac/Build.sh'), 'WordQuestUE', 'Mac', 'Development', project,
        '-architecture=arm64', '-NoPCH', '-MaxParallelActions=2', '-NoHotReloadFromIDE',
    ], {}, logs / 'game-build-final.log', total_timeout=1200)
    if result.returncode:
        raise SystemExit(result.returncode)

    # On Mac, UE's ONNX optimizer passes its intermediate path as ANSI.
    # Only the temporary directory needs ASCII; keep project output on its disk.
    with TemporaryDirectory(prefix='wordquest-cook-', dir='/private/tmp') as work:
        work_path = Path(work)
        (work_path / 'Intermediate').mkdir()
        (work_path / 'Saved').symlink_to(ROOT / 'Saved', target_is_directory=True)
        result = run_locked_command([
            str(batch / 'RunUAT.sh'), 'BuildCookRun', project, '-target=WordQuestUE',
            '-targetplatform=Mac', '-clientarchitecture=arm64', '-clientconfig=Development',
            '-skipbuild', '-cook', f'-additionalcookeroptions=-SkipZenStore -UserDir={work}',
            '-stage', '-pak', '-iostore', '-package', '-archive',
            '-archivedirectory=' + str(archive), '-map=' + '+'.join(maps),
            '-nop4', '-unattended', '-utf8output', '-nocodesign',
        ], {}, logs / 'mac-package.log', total_timeout=3300)
    if result.returncode:
        raise SystemExit(result.returncode)

    cooked = ROOT / 'Saved/Cooked/Mac/WordQuestUE/Content'
    for package in maps:
        if not (cooked / (package.removeprefix('/Game/') + '.umap')).is_file():
            raise SystemExit(f'发行归档缺少已 Cook 地图：{package}')
    apps = sorted(archive.rglob('WordQuestUE.app'))
    if len(apps) != 1:
        raise SystemExit(f'发布目录应包含一个 WordQuestUE.app，实际找到 {len(apps)} 个')
    print(apps[0])


if __name__ == '__main__':
    main()
