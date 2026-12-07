#!/bin/bash
set -euo pipefail
project_dir="$(cd "$(dirname "$0")/.." && pwd)"
engine_root="${WQ_ENGINE:-/Volumes/Games/Game-Engine/UE_5.9}"
editor="$engine_root/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"

if [[ ! -x "$editor" ]]; then
  echo "找不到虚幻引擎 5.9，请检查外置盘是否已挂载。" >&2
  exit 1
fi
if [[ ! -f "$project_dir/Binaries/Mac/libUnrealEditor-WordQuestUE.dylib" ]]; then
  echo "游戏模块尚未编译，请先按 README 的 Mac 编译命令构建。" >&2
  exit 1
fi

exec env UE_LOCK_WHO="${UE_LOCK_WHO:-local}" "$project_dir/Tools/run_ue_serial.sh" \
  "$editor" "$project_dir/WordQuestUE.uproject" -game -windowed -ResX=1600 -ResY=900 -noraytracing -nosplash -NoEpicPortal \
  '-ExecCmds=r.MegaLights.Allowed 0,sg.AntiAliasingQuality 2,sg.ShadowQuality 2,sg.GlobalIlluminationQuality 1,sg.ReflectionQuality 1,sg.PostProcessQuality 2,sg.EffectsQuality 2,r.ScreenPercentage 67,r.Shadow.Virtual.SMRT.RayCountLocal 2,r.Shadow.Virtual.SMRT.SamplesPerRayLocal 2,t.MaxFPS 60' "$@"
