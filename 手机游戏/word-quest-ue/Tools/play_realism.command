#!/bin/bash
# The real-time edition has its own Content and Saved directories.
set -euo pipefail
entry="$0"
if [[ -L "$entry" ]]; then
  target="$(readlink "$entry")"
  if [[ "$target" == /* ]]; then entry="$target"; else entry="$(dirname "$entry")/$target"; fi
fi
root="$(cd "$(dirname "$entry")" && pwd -P)"
source="${WQ_SOURCE:-/Volumes/Games/Projects/game/手机游戏/word-quest-ue}"
project="${WQ_REALITY:-$root}"
engine="${WQ_ENGINE:-/Volumes/Games/Game-Engine/UE_5.9}"
editor="$engine/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
guard="$source/Tools/run_ue_serial.sh"
[[ -x "$editor" && -x "$guard" ]] || { echo '请检查 Games 盘上的 UE 5.9 和运行脚本'; exit 1; }
cd "$project"
[[ ! -L Content && -s WordQuestUE.uproject && -s Binaries/Mac/libUnrealEditor-WordQuestUE.dylib &&
   -s Content/Maps/L_Opening2090.umap && -s Echo/catalog.json && -f Saved/RW3Reality.local ]] ||
  { echo '请从写实版工程的目录启动'; exit 1; }
for hero in Lin Me2026; do
  for pose in "" _Seat; do
    mesh="Content/Memory/Portraits/$hero/SK_RW3_$hero$pose"
    [[ -s "$mesh.uasset" && -s "${mesh}_Anim.uasset" && -s "${mesh}_Skeleton.uasset" ]] ||
      { echo "缺少角色模型、动作或骨架 $hero$pose"; exit 1; }
  done
done
for unit in U01 U02 U03 U04 U05 U06; do
  for section in A B C; do
    level="L_${unit}_$section"
    [[ -s "Content/Memory/Scenes/$unit/$level.umap" && -s "Saved/Realism/$level.json" ]] ||
      { echo "未完成的篇章 $level"; exit 1; }
  done
done
map="/Game/Maps/L_Opening2090"
unset WQ_TEXTBOOK_ENGINE_QA RW3_PREVIEW_SCENE
if [[ "${1:-}" == --cafe ]]; then
  export WQ_TEXTBOOK_ENGINE_QA=1 WQ_MANUAL_READING=1 RW3_PREVIEW_SCENE=u01a_s6
  WQ_LEVEL=L_U01_A
  echo '双人预览 · 不写入阅读进度。按 Enter 继续，P 打开教材目录。'
  shift
fi
if [[ -n "${WQ_LEVEL:-}" ]]; then
  [[ "$WQ_LEVEL" =~ ^L_U0[1-6]_[ABC]$ ]] || { echo '篇章编号无效'; exit 2; }
  map="/Game/Memory/Scenes/${WQ_LEVEL:2:3}/$WQ_LEVEL"
fi
mode="${WQ_PROFILE:-detail}"
if [[ "${1:-}" == --smooth ]]; then mode=smooth; shift; fi
case "$mode" in
  detail) width=1920; height=1080; quality=2; percent=85 ;;
  smooth) width=1600; height=900; quality=1; percent=70 ;;
  *) echo '画质选项为 detail 或 smooth'; exit 2 ;;
esac
settings="r.DynamicRes.OperationMode 0,sg.AntiAliasingQuality 3,sg.TextureQuality 3,sg.ShadingQuality 3"
for group in Shadow GlobalIllumination Reflection PostProcess Effects; do
  settings+=",sg.${group}Quality $quality"
done
settings+=",r.ScreenPercentage $percent,r.MotionBlurQuality 0,t.MaxFPS 60"
options=(-game -windowed "-ResX=$width" "-ResY=$height" -noraytracing -NoShaderWorker -nosplash -NoEpicPortal -NoAnalytics -NoTrace)
case "${1:-}" in
  --check) echo "$map $width x $height $mode $settings"; exit 0 ;;
  --stats) settings+=',stat unit,stat fps' ;;
  --smoke)
    export WQ_TEXTBOOK_ENGINE_QA=1
    options+=(-RenderOffscreen -AudioMixer -AudioMixerRenderOffscreen -unattended -noini -seconds=28 -stdout -FullStdOutLogOutput) ;;
  '') ;;
  *) echo '可选参数 --cafe、--check、--smooth、--stats、--smoke'; exit 2 ;;
esac
export UE_LOCK_WHO=rw3-realism
exec "$guard" "$editor" "$project/WordQuestUE.uproject" "$map" "${options[@]}" "-ExecCmds=$settings"
