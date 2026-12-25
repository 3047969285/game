using System.Numerics;
using AimForge.App.Diagnostics;
using AimForge.App.Rendering;
using AimForge.App.UI;
using AimForge.Core.Abstractions;
using AimForge.Core.Combat;
using AimForge.Core.Input;
using AimForge.Core.Performance;
using AimForge.Core.Settings;
using AimForge.Core.Training;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Silk.NET.Input;
using Silk.NET.Maths;
using Silk.NET.Windowing;

namespace AimForge.App;

public sealed class GameHost : IDisposable
{
    private readonly AppOptions _options;
    private readonly ITrainingSessionService _training;
    private readonly GlSceneRenderer _renderer;
    private readonly ILogger<GameHost> _logger;

    private readonly AimSettings _settings = new();
    private readonly CameraController _camera = new();
    private readonly FpsTracker _fps = new();
    private readonly WeaponKind[] _weapons = RecoilPatternLibrary.SupportedWeapons.ToArray();

    private IWindow? _window;
    private IInputContext? _input;
    private IMouse? _mouse;
    private GameUi? _ui;
    private TrainingSceneState _scene = new();

    private Vector2 _lastMousePos;
    private bool _mouseInitialized;
    private bool _prevFireDown;
    private bool _queuedClick;
    private bool _waitRelease;
    private bool _focused = true;
    private bool _keysReady;
    private readonly Action _paintHud;
    private readonly HashSet<Key> _held = new();
    private readonly RangeAudio _audio = new();
    private int _lastShots;
    private int _lastHits;
    private float _flash;
    private bool _reloading, _reloadQueued;
    private bool _horizontalGuide = true;
    private bool _hit;
    private int _weaponIndex;
    private float _lastDelta;

    private string? _loadError;

    public GameHost(
        IOptions<AppOptions> options,
        ITrainingSessionService training,
        GlSceneRenderer renderer,
        ILogger<GameHost> logger)
    {
        _paintHud = PaintHud;
        _options = options.Value;
        _training = training;
        _renderer = renderer;
        _logger = logger;
        _settings.MouseDpi = _options.DefaultDpi;
    }

    public void Run()
    {
        var options = WindowOptions.Default with
        {
            API = OperatingSystem.IsMacOS()
                ? new GraphicsAPI(ContextAPI.OpenGL, ContextProfile.Core, ContextFlags.ForwardCompatible, new APIVersion(4, 1))
                : WindowOptions.Default.API,
            Title = "AimForge — CS:GO / 无畏契约练枪",
            Size = new Vector2D<int>(_options.WindowWidth, _options.WindowHeight),
            VSync = _options.VSync,
            FramesPerSecond = OperatingSystem.IsMacOS() ? 240 : 0,
            UpdatesPerSecond = OperatingSystem.IsMacOS() ? 480 : 0,
            PreferredDepthBufferBits = 24,
            ShouldSwapAutomatically = true,
            IsVisible = true,
            WindowState = WindowState.Normal
        };

        _window = Window.Create(options);
        _window.FocusChanged += focused =>
        {
            _focused = focused;
            _mouseInitialized = false;
            _waitRelease = true;
            _queuedClick = false;
            _held.Clear();
            if (!focused && _ui?.Screen == AppScreen.Training) ReturnToMenu();
        };
        _window.Load += OnLoad;
        _window.Update += OnUpdate;
        _window.Render += OnRender;
        _window.Closing += OnClosing;
        _window.Run();
        if (_loadError != null) throw new InvalidOperationException(_loadError);
    }

    private void OnLoad()
    {
        try
        {
            var window = _window ?? throw new InvalidOperationException("窗口尚未创建");
            _renderer.Initialize(window, _logger);
            var fonts = new FontAtlas(_renderer.Gl);
            _ui = new GameUi(_renderer.Overlay, fonts);
            _ui.PrewarmMenuStrings();
            _input = window.CreateInput();
            _mouse = _input.Mice.FirstOrDefault();
            if (_mouse != null) _mouse.MouseDown += (_, button) =>
            {
                if (_focused && button == MouseButton.Left) _queuedClick = true;
            };
            foreach (var keyboard in _input.Keyboards)
            {
                keyboard.KeyDown += HandleKey;
                keyboard.KeyUp += (_, key, _) => _held.Remove(key);
            }
            _keysReady = true;
            UpdateCursorMode();
            AppLog.Info($"窗口 {window.Size.X}x{window.Size.Y}  framebuffer {window.FramebufferSize.X}x{window.FramebufferSize.Y}");
            _logger.LogInformation("AimForge 已启动");
        }
        catch (Exception ex)
        {
            _loadError = ex.Message;
            AppLog.Error("OnLoad 失败", ex);
            _logger.LogError(ex, "初始化失败");
            _window?.Close();
        }
    }

    private void OnUpdate(double deltaSeconds)
    {
        if (Storage.SmokeTest || !_focused || _ui is null || !_keysReady) return;
        _lastDelta = (float)deltaSeconds;
        _flash = Math.Max(0, _flash - _lastDelta);
        var down = _mouse?.IsButtonPressed(MouseButton.Left) ?? false;
        var pressed = _queuedClick || (down && !_prevFireDown);
        _queuedClick = false;
        _prevFireDown = down;
        if (!down) _waitRelease = false;
        if (_ui.Screen == AppScreen.MainMenu)
        {
            var (x, y) = GetMousePosition();
            var size = _window!.FramebufferSize;
            _ui.HandleMenuInput(size.X, size.Y, x, y, pressed, down, _settings);
            if (_ui.Screen == AppScreen.Training) StartTraining();
            return;
        }

        PollMouse();
        var input = new TrainingFrameInput
        {
            DeltaSeconds = _lastDelta,
            CameraYaw = _camera.Yaw,
            CameraPitch = _camera.Pitch,
            PrimaryFireDown = down && !_waitRelease,
            PrimaryFirePressed = pressed && !_waitRelease,
            ReloadPressed = _reloadQueued,
            HorizontalGuide = _horizontalGuide,
            Crouched = _held.Contains(Key.ControlLeft) || _held.Contains(Key.ControlRight),
            Settings = _settings,
            SelectedWeapon = _weapons[_weaponIndex]
        };
        _reloadQueued = false;
        var result = _training.Tick(input);
        _scene = result.Scene;
        var spray = _scene.SceneKind == SceneKind.SprayWall;
        var period = spray ? RecoilPatternLibrary.Get(input.SelectedWeapon).SecondsPerShot : .25f;
        _renderer.FirePhase = Math.Min(1, _renderer.FirePhase + _lastDelta / period);
        var refilled = _reloading && _scene.ReloadProgress == 0;
        var firing = spray ? _scene.Shots > 0 && (_scene.Shots != _lastShots || refilled) : input.PrimaryFirePressed;
        if (!_reloading && _scene.ReloadProgress > 0) _audio.Reload();
        _reloading = _scene.ReloadProgress > 0;
        if (firing)
        {
            _hit = result.Hud.Hits > _lastHits;
            _audio.Play(input.SelectedWeapon, _hit);
            _renderer.FirePhase = 0;
            _flash = 0.065f;
        }
        _lastShots = _scene.Shots;
        _lastHits = result.Hud.Hits;
    }

    private void StartTraining()
    {
        _ui!.Screen = AppScreen.Training;
        _training.SelectMode(_ui.SelectedMode);
        _weaponIndex = _settings.Profile.Kind == GameProfileKind.Valorant ? 2 : 0;
        Restart();
        UpdateCursorMode();
    }

    private void Restart()
    {
        _camera.Reset();
        _training.ResetActiveMode();
        _lastShots = _lastHits = 0;
        _flash = 0;
        _audio.Stop();
        _audio.Select(_weapons[_weaponIndex]);
        _renderer.SelectRifle(_weapons[_weaponIndex]);
        _reloadQueued = _reloading = false;
        _renderer.FirePhase = 1;
        _scene = new TrainingSceneState();
        _queuedClick = false;
        _mouseInitialized = false;
        _waitRelease = true;
    }

    private void ReturnToMenu()
    {
        _audio.Stop();
        _ui!.Screen = AppScreen.MainMenu;
        UpdateCursorMode();
        _training.FlushStatsAsync().GetAwaiter().GetResult();
    }

    private void PollMouse()
    {
        if (_mouse is null)
        {
            return;
        }

        var pos = _mouse.Position;
        if (_mouseInitialized)
        {
            var delta = pos - _lastMousePos;
            if (delta.X != 0f || delta.Y != 0f)
            {
                _camera.ApplyMouseDelta(delta.X, delta.Y, _settings);
            }
        }
        else
        {
            _mouseInitialized = true;
        }

        _lastMousePos = pos;
    }

    private void HandleKey(IKeyboard keyboard, Key key, int scan)
    {
        if (!_focused || !_held.Add(key) || _ui is null) return;
        if (key == Key.Escape)
        {
            if (_ui.Screen == AppScreen.Training) ReturnToMenu();
            else _window!.Close();
            return;
        }
        if (_ui.Screen == AppScreen.MainMenu)
        {
            if (key is Key.Enter or Key.KeypadEnter) StartTraining();
            else if (key == Key.Number1) _settings.ApplyProfileDefaults(GameProfile.Csgo);
            else if (key == Key.Number2) _settings.ApplyProfileDefaults(GameProfile.Valorant);
            else if (key is >= Key.F1 and <= Key.F5)
                _ui.SelectedMode = (TrainingModeKind)(key - Key.F1);
            else if (key is Key.Left or Key.Right)
                _settings.InGameSensitivity = Math.Clamp(
                    _settings.InGameSensitivity + (key == Key.Left ? -0.001f : 0.001f), 0.001f, 5f);
            return;
        }
        if (key == Key.Tab && _ui.SelectedMode == TrainingModeKind.Recoil)
        {
            _weaponIndex ^= 1;
            Restart();
        }
        else if (key == Key.H && _ui.SelectedMode == TrainingModeKind.Recoil &&
                 _settings.Profile.Kind == GameProfileKind.Valorant)
        {
            _horizontalGuide = !_horizontalGuide;
            Restart();
        }
        else if (key == Key.E && _ui.SelectedMode == TrainingModeKind.Recoil) _reloadQueued = true;
        else if (key == Key.R) Restart();
        else if (key == Key.M) _audio.Toggle();
        else if (key == Key.V) _renderer.ShowRifle = !_renderer.ShowRifle;
    }

    private (float X, float Y) GetMousePosition()
    {
        if (_mouse is null || _window is null)
        {
            return (0f, 0f);
        }

        var framebuffer = _window.FramebufferSize;
        var windowSize = _window.Size;
        var pos = _mouse.Position;

        if (windowSize.X <= 0 || windowSize.Y <= 0)
        {
            return (pos.X, pos.Y);
        }

        return (
            pos.X * framebuffer.X / (float)windowSize.X,
            pos.Y * framebuffer.Y / (float)windowSize.Y);
    }

    private void UpdateCursorMode()
    {
        if (_mouse is null || _ui is null)
        {
            return;
        }

        _mouse.Cursor.CursorMode = _ui.Screen == AppScreen.Training
            ? (_mouse.Cursor.IsSupported(CursorMode.Raw) ? CursorMode.Raw : CursorMode.Disabled)
            : CursorMode.Normal;
    }

    private void OnRender(double deltaSeconds)
    {
        try
        {
            if (_loadError != null) return;
            if (_ui is null)
            {
                _renderer.RenderMenuBackdrop(_window!);
                return;
            }

            if (Storage.SmokeTest) _probe!.Begin();
            _fps.Tick();
            var training = _ui.Screen == AppScreen.Training;
            if (training)
            {
                _renderer.RenderClear(_window!);
                _renderer.RenderProjectedScene(_window!, _scene, _camera, _settings);
                _renderer.RenderCrosshair();
            }
            else
            {
                _renderer.RenderMenuBackdrop(_window!);
            }

            _renderer.RenderUi(_window!, _paintHud);
            if (Storage.SmokeTest)
            {
                SmokeFrame();
                if (_sampleTime >= .5) _probe!.End();
            }
        }
        catch (Exception ex)
        {
            AppLog.Error("OnRender 失败", ex);
            _logger.LogError(ex, "渲染失败");
            _loadError = ex.Message;
            _window?.Close();
        }
    }

    private readonly FrameProbe? _probe = Storage.SmokeTest ? new() : null;
    private int _smokeFrame;
    private readonly System.Diagnostics.Stopwatch _sampleClock = new();
    private double _sampleTime;

    private unsafe void SmokeFrame()
    {
        _smokeFrame++;
        if (_smokeFrame == 2 || _smokeFrame == 9 || _smokeFrame == 90)
        {
            var size = _window!.FramebufferSize;
            var bytes = new byte[size.X * size.Y * 4];
            fixed (byte* pixels = bytes)
                _renderer.Gl.ReadPixels(0, 0, (uint)size.X, (uint)size.Y, Silk.NET.OpenGL.PixelFormat.Rgba,
                    Silk.NET.OpenGL.PixelType.UnsignedByte, pixels);
            var file = Path.Combine(Storage.Root, $"{_smokeFrame}-{size.X}x{size.Y}.rgba");
            File.WriteAllBytes(file, bytes);
            Console.WriteLine(file);
        }
        if (_smokeFrame == 2)
        {
            _settings.ApplyProfileDefaults(GameProfile.Valorant);
            _ui!.SelectedMode = TrainingModeKind.Recoil;
            StartTraining();
        }
        if (_smokeFrame is 3 or 5 or 7 or 9)
        {
            _weaponIndex = (_smokeFrame - 3) / 2;
            Restart();
            _scene = _training.Tick(new TrainingFrameInput
            {
                CameraYaw = 90, CameraPitch = 0, PrimaryFireDown = true, PrimaryFirePressed = true,
                DeltaSeconds = 0, Settings = _settings, SelectedWeapon = _weapons[_weaponIndex],
                HorizontalGuide = true
            }).Scene;
            _renderer.FirePhase = .5f;
        }
        if (_smokeFrame == 12) _sampleClock.Start();
        if (_smokeFrame > 12) SampleRange();
    }

    private void SampleRange()
    {
        var time = _sampleClock.Elapsed.TotalSeconds;
        var shots = _scene.Shots;
        _scene = _training.Tick(new TrainingFrameInput
        {
            CameraYaw = 90, CameraPitch = 0, PrimaryFireDown = true, PrimaryFirePressed = false,
            DeltaSeconds = (float)(time - _sampleTime), Settings = _settings,
            SelectedWeapon = _weapons[_weaponIndex], HorizontalGuide = true
        }).Scene;
        if (_scene.Shots != shots)
        {
            _audio.Play(_weapons[_weaponIndex], false);
            _renderer.FirePhase = 0;
        }
        else _renderer.FirePhase = Math.Min(1, _renderer.FirePhase + (float)(time - _sampleTime) * 11);
        _sampleTime = time;
        if (time < 7.6) return;
        _probe!.Report();
        if (_scene.Shots < 20 || _scene.GuideTicks.Count == 0)
            throw new InvalidOperationException("连射自检未通过");
        Console.WriteLine($"Smoke: {_smokeFrame - 12} frames / {time:F3}s, {_scene.Shots} rounds");
        _window!.Close();
    }

    private void PaintHud()
    {
        var w = Math.Max(1, _window!.FramebufferSize.X);
        var h = Math.Max(1, _window.FramebufferSize.Y);
        if (_ui!.Screen != AppScreen.Training)
        {
            _ui.RenderMainMenu(_settings, w, h);
            return;
        }
        _ui.HorizontalGuide = _horizontalGuide;
        _ui.DrawFeedback(_scene, _flash, w, h, _weapons[_weaponIndex], _hit);
        _ui.RenderTrainingHud(_training.Hud, _fps, _options.TargetFpsMinimum,
            _settings, _weapons[_weaponIndex], w, h);
    }

    private void OnClosing()
    {
        _training.FlushStatsAsync().GetAwaiter().GetResult();
        _ui?.Dispose();
        _renderer.Dispose();
    }

    public void Dispose()
    {
        _audio.Dispose();
        _input?.Dispose();
        _window?.Close();
    }
}
