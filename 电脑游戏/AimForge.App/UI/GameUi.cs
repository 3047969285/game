using AimForge.Core.Combat;
using AimForge.App.Rendering;
using AimForge.Core.Performance;
using AimForge.Core.Settings;
using AimForge.Core.Training;

namespace AimForge.App.UI;

public sealed class GameUi : IDisposable
{
    private readonly FontAtlas _fonts;
    private readonly OverlayRenderer _overlay;

    private UiRect _panelRect;
    private UiRect _headerRect;
    private UiRect _startButton;
    private UiRect _csgoButton;
    private UiRect _valorantButton;
    private readonly UiRect[] _modeButtons = new UiRect[5];
    private UiRect _dpiSlider;
    private UiRect _sensSlider;
    private UiRect _fovSlider;

    private string? _dragSlider;
    private double _avg = -1, _frame;
    private string _timing = string.Empty;
    private string _score = string.Empty;
    private (int, int) _counts = (-1, -1);
    private float _hoverMx;
    private float _hoverMy;

    public GameUi(OverlayRenderer overlay, FontAtlas fonts)
    {
        _overlay = overlay;
        _fonts = fonts;
    }

    public AppScreen Screen { get; set; } = AppScreen.MainMenu;
    public TrainingModeKind SelectedMode { get; set; } = TrainingModeKind.Flick;

    public void HandleMenuInput(int screenW, int screenH, float mx, float my, bool clicked, bool down, AimSettings settings)
    {
        if (Screen != AppScreen.MainMenu)
        {
            return;
        }

        _hoverMx = mx;
        _hoverMy = my;
        Layout(screenW, screenH);

        if (clicked)
        {
            if (_startButton.Contains(mx, my))
            {
                Screen = AppScreen.Training;
                return;
            }

            if (_csgoButton.Contains(mx, my))
            {
                settings.ApplyProfileDefaults(GameProfile.Csgo);
            }
            else if (_valorantButton.Contains(mx, my))
            {
                settings.ApplyProfileDefaults(GameProfile.Valorant);
            }

            for (var i = 0; i < _modeButtons.Length; i++)
            {
                if (_modeButtons[i].Contains(mx, my))
                {
                    SelectedMode = (TrainingModeKind)i;
                }
            }

            if (_dpiSlider.Contains(mx, my))
            {
                _dragSlider = "dpi";
            }
            else if (_sensSlider.Contains(mx, my))
            {
                _dragSlider = "sens";
            }
            else if (_fovSlider.Contains(mx, my))
            {
                _dragSlider = "fov";
            }
        }

        if (!down)
        {
            _dragSlider = null;
            return;
        }

        if (_dragSlider == "dpi")
        {
            settings.MouseDpi = SliderValue(mx, _dpiSlider, 400, 3200);
        }
        else if (_dragSlider == "sens")
        {
            settings.InGameSensitivity = MathF.Round(SliderValue(mx, _sensSlider, 0.001f, 5f), 3);
        }
        else if (_dragSlider == "fov")
        {
            settings.HorizontalFov = SliderValue(mx, _fovSlider, 70f, 110f);
        }
    }

    public void DrawMainMenu(AimSettings settings, int screenW, int screenH)
    {
        Layout(screenW, screenH);

        _overlay.DrawRect(0, 0, screenW, screenH, Vector4.MenuBg);

        // Decorative accent bars — always visible even if text fails
        _overlay.DrawRect(0, 0, screenW, 4, Vector4.Accent);
        _overlay.DrawRect(0, screenH - 4, screenW, 4, Vector4.Accent);

        _overlay.DrawRect(_panelRect.X, _panelRect.Y, _panelRect.W, _panelRect.H, Vector4.Panel);
        _overlay.DrawRectOutline(_panelRect.X, _panelRect.Y, _panelRect.W, _panelRect.H, 3f, Vector4.PanelBorder);
        _overlay.DrawRect(_headerRect.X, _headerRect.Y, _headerRect.W, _headerRect.H, Vector4.PanelHeader);

        var x = _panelRect.X + 24;
        var y = _panelRect.Y;
        _fonts.DrawText(_overlay, "AIMFORGE", x, y + 9, Vector4.Green, title: true);
        _fonts.DrawText(_overlay, "CS:GO  /  无畏契约", x + 225, y + 18, Vector4.White);
        var cs = settings.Profile.Kind == GameProfileKind.Csgo;
        DrawProfileButton(_csgoButton, "1   CS:GO", cs);
        DrawProfileButton(_valorantButton, "2   无畏契约", !cs);
        for (var i = 0; i < 5; i++)
        {
            var label = i == 2 && !cs ? "F3   压枪   /   PC 随机换向参考" : Modes[i];
            DrawModeRow(_modeButtons[i], label, SelectedMode == (TrainingModeKind)i, x, _modeButtons[i].Y);
        }
        DrawSlider(_dpiSlider, "DPI", settings.MouseDpi.ToString(), settings.MouseDpi, 400, 3200, x, _dpiSlider.Y);
        DrawSlider(_sensSlider, "灵敏度", settings.InGameSensitivity.ToString("0.000"),
            settings.InGameSensitivity, 0.001f, 5f, x, _sensSlider.Y);
        DrawSlider(_fovSlider, cs ? "4:3 FOV" : "水平 FOV", settings.HorizontalFov.ToString("0"),
            settings.HorizontalFov, 70f, 110f, x, _fovSlider.Y);
        _fonts.DrawText(_overlay, $"eDPI {settings.Edpi:0}    {settings.CmPer360:0.00} cm/360°    ← → 微调",
            x, _fovSlider.Y + 34, Vector4.Dim);
        DrawStartButton(_startButton, _startButton.Contains(_hoverMx, _hoverMy));
        _fonts.DrawText(_overlay, "开始训练   /   Enter", _startButton.X + _startButton.W / 2 - 85, _startButton.Y + 9, Vector4.Panel);
    }

    private static readonly string[] Modes =
        ["F1   甩枪   /   Flick", "F2   跟枪   /   Tracking", "F3   压枪   /   64 tick 参考模型",
         "F4   预瞄   /   Pre-aim", "F5   反应   /   Reaction"];

    public bool HorizontalGuide { get; set; }

    public void DrawFeedback(TrainingSceneState scene, float flash, int w, int h, WeaponKind weapon, bool hit)
    {
        if (scene.SceneKind == SceneKind.SprayWall)
        {
            var pattern = RecoilPatternLibrary.Get(weapon);
            var capacity = pattern.Capacity;
            if (pattern.HasTrace)
            {
                _fonts.DrawText(_overlay, "01–10", w / 2f - 148, h - 100, ProjectedSceneRenderer.GroupColor(1));
                _fonts.DrawText(_overlay, "11–20", w / 2f - 42, h - 100, ProjectedSceneRenderer.GroupColor(11));
                _fonts.DrawText(_overlay, "21–30", w / 2f + 66, h - 100, ProjectedSceneRenderer.GroupColor(21));
            }
            var left = w * 0.5f - capacity * 5;
            if (scene.ReloadProgress > 0)
                _overlay.DrawRect(left, h - 73, capacity * 10 * scene.ReloadProgress, 4, Vector4.Yellow);
            for (int i = 0; i < capacity; i++)
            {
                var live = pattern.HasTrace ? ProjectedSceneRenderer.GroupColor(i + 1) : Vector4.Accent;
                _overlay.DrawRect(left + 10 * i, h - 64, 7, 13, i < scene.Shots ? Vector4.Button : live);
            }
        }
        if (flash <= 0) return;
        var gap = 9 + 70 * flash;
        var color = hit ? new Vector4(0.32f, 1, 0.71f, flash / 0.065f)
            : new Vector4(1f, 0.91f, 0.53f, flash / 0.065f);
        if (hit)
        {
            _overlay.DrawRect(w / 2f - 1, h / 2f - gap - 5, 2, 5, color);
            _overlay.DrawRect(w / 2f - 1, h / 2f + gap, 2, 5, color);
        }
        _overlay.DrawRect(w / 2f - gap - 5, h / 2f - 1, 5, 2, color);
        _overlay.DrawRect(w / 2f + gap, h / 2f - 1, 5, 2, color);
    }

    public void DrawTrainingHud(
        TrainingHudState hud,
        FpsTracker fps,
        int targetFps,
        AimSettings settings,
        WeaponKind weapon,
        int screenW,
        int screenH)
    {
        const float pad = 16f;
        const float panelW = 370f;
        const float panelH = 185f;

        _overlay.DrawRect(pad, pad, panelW, panelH, Vector4.Panel);
        _overlay.DrawRectOutline(pad, pad, panelW, panelH, 2f, Vector4.PanelBorder);

        var x = pad + 16;
        var y = pad + 14;
        if ((_avg, _frame) != (fps.AverageFps, fps.FrameMs))
        {
            (_avg, _frame) = (fps.AverageFps, fps.FrameMs);
            _timing = $"{_avg:0} FPS    峰值帧时 {_frame:0.0} ms";
        }
        _fonts.DrawText(_overlay, _avg > 0 ? _timing : "帧时间采样中", x, y, Vector4.Green);
        y += 30;
        _fonts.DrawText(_overlay, hud.ModeName, x, y, Vector4.White);
        y += 26;
        _fonts.DrawText(_overlay, hud.StatusLine, x, y, Vector4.White);
        y += 26;
        var rhythm = SelectedMode == TrainingModeKind.Recoil && !RecoilPatternLibrary.Get(weapon).HasTrace;
        if (_counts != (hud.Hits, hud.Misses))
        {
            _counts = (hud.Hits, hud.Misses);
            _score = $"命中  {hud.Hits}/{hud.Hits + hud.Misses}  准确率 {hud.AccuracyPercent:0}%";
        }
        var hint = HorizontalGuide ? "随机换向近似 · H 仅垂直" : "仅垂直 · H 随机换向";
        var line = rhythm ? hint : _score;
        _fonts.DrawText(_overlay, line, x, y, Vector4.White);
        y += 26;
        if (hud.LastMetricMs > 0f)
        {
            _fonts.DrawText(_overlay, $"指标  {hud.LastMetricMs:0.0} ms", x, y, Vector4.Dim);
            y += 26;
        }

        if (!string.IsNullOrEmpty(hud.DetailLine))
        {
            _fonts.DrawText(_overlay, hud.DetailLine, x, y, Vector4.Dim);
        }

        const float barH = 36f;
        _overlay.DrawRect(0, screenH - barH, screenW, barH, Vector4.Panel);
        _overlay.DrawRect(0, screenH - barH, screenW, 2, Vector4.Accent);
        const string sprayHelp = "左键  /  E 换弹  /  R 重练  /  Tab 切枪  /  Esc 菜单";
        const string normalHelp = "左键射击  /  R 重置  /  Esc 菜单";
        const string extras = "  /  M 静音  /  V 持枪";
        var help = SelectedMode == TrainingModeKind.Recoil
            ? (screenW >= 1100 ? sprayHelp + extras : sprayHelp)
            : (screenW >= 1100 ? normalHelp + extras : normalHelp);
        _fonts.DrawText(_overlay, help, pad, screenH - barH + 7, Vector4.Dim);
        _fonts.DrawText(_overlay, SelectedMode == TrainingModeKind.Recoil ? WeaponLabel(weapon) : settings.Profile.DisplayName, screenW - 300, screenH - barH + 10, Vector4.Dim);
    }

    private static string WeaponLabel(WeaponKind weapon) => weapon switch
    {
        WeaponKind.Ak47 => "CS:GO   /   AK-47",
        WeaponKind.M4A4 => "CS:GO   /   M4A4",
        WeaponKind.Vandal => "狂徒   /   9.75 发每秒",
        _ => "幻影   /   11 发每秒"
    };

    private void Layout(int screenW, int screenH)
    {
        var pw = Math.Clamp(screenW - 24f, 450, 560);
        var px = (screenW - pw) / 2;
        var py = Math.Max(0, (screenH - 590) / 2);
        _panelRect = new UiRect(px, py, pw, 590);
        _headerRect = new UiRect(px, py, pw, 56);
        var x = px + 24;
        var half = (pw - 60) / 2;
        _csgoButton = new UiRect(x, py + 70, half, 38);
        _valorantButton = new UiRect(x + half + 12, py + 70, half, 38);
        for (var i = 0; i < 5; i++)
            _modeButtons[i] = new UiRect(x, py + 122 + i * 43, pw - 48, 36);
        _dpiSlider = new UiRect(x + 105, py + 354, pw - 230, 20);
        _sensSlider = new UiRect(x + 105, py + 394, pw - 230, 20);
        _fovSlider = new UiRect(x + 105, py + 434, pw - 230, 20);
        _startButton = new UiRect(x, py + 522, pw - 48, 44);
    }

    private void DrawProfileButton(UiRect rect, string label, bool active)
    {
        var hover = rect.Contains(_hoverMx, _hoverMy);
        _overlay.DrawRect(rect.X, rect.Y, rect.W, rect.H, active ? Vector4.ButtonActive : hover ? Vector4.ButtonHover : Vector4.Button);
        _fonts.DrawText(_overlay, label, rect.X + 16, rect.Y + 9, Vector4.White);
    }

    private void DrawModeRow(UiRect rect, string label, bool active, float x, float y)
    {
        var hover = rect.Contains(_hoverMx, _hoverMy);
        _overlay.DrawRect(rect.X, rect.Y, rect.W, rect.H, active ? Vector4.ButtonActive : hover ? Vector4.ButtonHover : Vector4.Button);
        _fonts.DrawText(_overlay, label, x + 14, y + 8, active ? Vector4.White : Vector4.Dim);
    }

    private void DrawStartButton(UiRect rect, bool hover)
    {
        _overlay.DrawRect(rect.X, rect.Y, rect.W, rect.H, hover ? new Vector4(0.20f, 0.90f, 0.50f, 1f) : Vector4.Accent);
        _overlay.DrawRectOutline(rect.X, rect.Y, rect.W, rect.H, 2f, Vector4.White);
    }

    private void DrawSlider(UiRect track, string label, string value, float current, float min, float max, float x, float y)
    {
        _fonts.DrawText(_overlay, label, x, y, Vector4.White);
        _overlay.DrawRect(track.X, track.Y, track.W, track.H, new Vector4(0.12f, 0.14f, 0.18f, 1f));
        var t = (current - min) / (max - min);
        var fillW = Math.Max(6f, track.W * t);
        _overlay.DrawRect(track.X, track.Y, fillW, track.H, Vector4.Accent);
        _fonts.DrawText(_overlay, value, track.X + track.W + 14, track.Y - 2, Vector4.Yellow);
    }

    private static float SliderValue(float mx, UiRect track, float min, float max)
    {
        var t = Math.Clamp((mx - track.X) / track.W, 0f, 1f);
        return min + (max - min) * t;
    }

    private static int SliderValue(float mx, UiRect track, int min, int max)
    {
        var t = Math.Clamp((mx - track.X) / track.W, 0f, 1f);
        return (int)(min + (max - min) * t);
    }

    public void PrewarmMenuStrings()
    {
        _fonts.Prewarm(Modes);
    }

    public void BeginFrame(int screenW, int screenH) { }
    public void EndFrame() { }
    public void RenderMainMenu(AimSettings settings, int screenW, int screenH) => DrawMainMenu(settings, screenW, screenH);

    public void RenderTrainingHud(
        TrainingHudState hud, FpsTracker fps, int targetFps, AimSettings settings, WeaponKind weapon, int screenW, int screenH) =>
        DrawTrainingHud(hud, fps, targetFps, settings, weapon, screenW, screenH);

    public void Dispose()
    {
        _fonts.Dispose();
    }
}
