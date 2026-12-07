"""Author and import the Offline Day room's dry, mono foley assets."""
from array import array
import math
import random
import sys
import wave

from textbook_scene_contract import ROOT

SOURCE = ROOT / 'SourceArt/Audio/OfflineDay'
DEST = '/Game/Memory/Audio/OfflineDay'
SAMPLES = {
    'S_FloorWood_01': ('wood', 114, .029),
    'S_FloorWood_02': ('wood', 105, .035),
    'S_FloorWood_03': ('wood', 122, .024),
    'S_Rug_01': ('rug', 84, .041),
    'S_Rug_02': ('rug', 91, .046),
    'S_Rug_03': ('rug', 78, .039),
    'S_WoodContact': ('contact', 175, None),
    'S_LampSwitch': ('switch', 1620, .021),
}


def write_samples():
    rate = 48000
    SOURCE.mkdir(parents=True, exist_ok=True)
    for index, (name, (surface, tone, toe_delay)) in enumerate(SAMPLES.items()):
        rng = random.Random(7612 + index)
        samples = []
        low = 0.
        for i in range(int(.26 * rate)):
            t = i / rate
            noise = rng.uniform(-1., 1.)
            low += (noise - low) * (.13 if surface == 'rug' else .37)
            if surface == 'switch':
                delay = t - toe_delay
                value = (.65 * noise + .35 * math.sin(math.tau*tone*t)) * math.exp(-t/.0035)
                if delay > 0.:
                    value += (.42 * low + .26 * math.sin(math.tau*880.*delay)) * math.exp(-delay/.006)
            elif surface == 'rug':
                heel = .45 * math.sin(math.tau * tone * t) * math.exp(-t / .015)
                rub = .72 * low * math.exp(-t / .032)
                delay = t - toe_delay
                toe = .29 * low * min(1., max(0., delay * 500.)) * math.exp(-abs(delay) / .027)
                value = heel + rub + toe
            else:
                ring = sum(weight * math.sin(math.tau * tone * harmonic * t) * math.exp(-t / decay)
                           for harmonic, weight, decay in ((1., .52, .037), (2.71, .22, .024), (4.83, .11, .013)))
                value = ring + low * .32 * math.exp(-t / .011)
                if toe_delay is not None and t > toe_delay:
                    delay = t - toe_delay
                    value += (.22 * low + .32 * math.sin(math.tau * tone * .65 * delay)) * math.exp(-delay / .018)
            samples.append(value * min(1., t / .0015) * min(1., (.26 - t) / .04))
        gain = 20000 / max(map(abs, samples))
        pcm = array('h', (round(value * gain) for value in samples))
        if sys.byteorder != 'little':
            pcm.byteswap()
        with wave.open(str(SOURCE / (name + '.wav')), 'wb') as output:
            output.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
            output.writeframes(pcm.tobytes())


def import_room_audio(u):
    library = u.EditorAssetLibrary
    tasks = []
    for name in SAMPLES:
        if library.does_asset_exist(f'{DEST}/{name}'):
            continue
        source = SOURCE / (name + '.wav')
        if not source.is_file():
            raise FileNotFoundError(source)
        task = u.AssetImportTask()
        task.filename = str(source)
        task.destination_path = DEST
        task.destination_name = name
        task.automated = True
        task.save = True
        tasks.append(task)
    if tasks:
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for name in SAMPLES:
        sound = library.load_asset(f'{DEST}/{name}')
        if not isinstance(sound, u.SoundWave) or not .25 <= sound.get_editor_property('duration') <= .27:
            raise RuntimeError(f'客厅音效导入失败：{name}')


if __name__ == '__main__':
    write_samples()
