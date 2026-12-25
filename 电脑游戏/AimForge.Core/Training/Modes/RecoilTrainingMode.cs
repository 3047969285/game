using AimForge.Core.Combat;
using System.Numerics;

namespace AimForge.Core.Training.Modes;

public sealed class RecoilTrainingMode : TrainingModeBase
{
    public const float WallZ = 8f;
    public const float Radius = 0.2f;
    private RecoilPattern? _pattern;
    private int _shot;
    private double _elapsed;
    private double _reload;
    private double _nextRound;
    private int _magazine;
    private float _originPitch, _returnPitch;
    private double _releasedAt;
    private bool _held;
    private double _sum;
    private bool _finished;
    private Vector2 _previous;
    private double _horizontal, _vertical;

    public RecoilTrainingMode() : base(TrainingModeKind.Recoil, "连射训练") => Reset();

    public override void Reset()
    {
        Hits = Misses = _shot = 0;
        _sum = _elapsed = _reload = _nextRound = 0;
        _magazine = 0;
        _returnPitch = 0;
        _horizontal = _vertical = 0;
        _held = false;
        _pattern = null;
        _finished = false;
        Scene.ResetSprayWall();
        Scene.BulletMarks.Clear();
        StatusLine = "对准靶心，按住左键";
        DetailLine = string.Empty;
    }

    public override TrainingFrameResult Update(in TrainingFrameInput input)
    {
        var pattern = RecoilPatternLibrary.Get(input.SelectedWeapon);
        if (_pattern != pattern)
        {
            Reset();
            _pattern = pattern;
            if (!pattern.HasTrace) StatusLine = "按住连射 · 松开停火";
            DetailLine = pattern.HasTrace ? "CS:GO 64 tick 模型 · 单次连射" : "垂直参考 · Ctrl 蹲姿";
        }
        if (!pattern.HasTrace) return UpdateGuide(input, pattern);
        if (_finished) return CreateResult();

        var aim = new Vector2(input.CameraYaw, input.CameraPitch);
        if (!input.PrimaryFireDown && !input.PrimaryFirePressed)
        {
            if (_shot > 0) Finish();
            return CreateResult();
        }

        if (_shot == 0)
        {
            _previous = aim;
            var origin = AimMath.ForwardFromAngles(aim.X, aim.Y);
            if (!OnWall(origin))
            {
                StatusLine = "请对准靶墙";
                return CreateResult();
            }
            Scene.SprayOrigin = origin;
        }
        var before = _elapsed;
        if (_shot > 0) _elapsed += Math.Max(0, input.DeltaSeconds);
        while (_shot < pattern.Capacity && Deadline(pattern, _shot) <= _elapsed + 1e-7)
        {
            var at = Deadline(pattern, _shot);
            var t = _elapsed <= before ? 1f : (float)Math.Clamp((at - before) / (_elapsed - before), 0, 1);
            var sample = Vector2.Lerp(_previous, aim, t);
            Record(sample, pattern.Steps[_shot]);
            _shot++;
            Scene.Shots = _shot;
            StatusLine = $"{_shot} / {pattern.Capacity} 发";
        }
        UpdateTrace(pattern);
        _previous = aim;
        if (_shot == pattern.Capacity) Finish();
        return CreateResult();
    }

    private TrainingFrameResult UpdateGuide(in TrainingFrameInput input, RecoilPattern pattern)
    {
        var dt = Math.Max(0, input.DeltaSeconds);
        var curve = ValorantCurve.For(pattern.Weapon);
        _elapsed += dt;
        if (_reload > 0)
        {
            _reload = Math.Max(0, _reload - dt);
            Scene.ReloadProgress = (float)(1 - _reload / 2.5);
            ReturnGuide(curve);
            if (_reload > 1e-7) return CreateResult();
            _reload = 0;
            _magazine = Scene.Shots = 0;
            Scene.ReloadProgress = 0;
            StatusLine = "已装填";
            _shot = 0;
            _held = false;
        }
        if (!input.PrimaryFireDown && !input.PrimaryFirePressed)
        {
            if (_held)
            {
                _releasedAt = _elapsed;
                _returnPitch = Scene.TraceOffset.Y;
                StatusLine = $"{_shot} 发 · 垂直均偏 {_sum / Math.Max(1, _shot):0.00}°";
            }
            _held = false;
            ReturnGuide(curve);
            return CreateResult();
        }
        var aim = new Vector2(input.CameraYaw, input.CameraPitch);
        if (!_held)
        {
            _nextRound = Math.Max(_elapsed, _nextRound);
            _previous = aim;
            _shot = 0;
            _sum = 0;
        }
        _held = true;
        while (_nextRound <= _elapsed + 1e-7)
        {
            var t = dt <= 0 ? 1f : (float)Math.Clamp(1 - (_elapsed - _nextRound) / dt, 0, 1);
            RecordGuide(Vector2.Lerp(_previous, aim, t), curve.Sample(_shot, input.Crouched));
            Scene.Shots = ++_magazine;
            _nextRound += pattern.SecondsPerShot;
            var stage = _shot <= curve.ProtectedShots ? "换向保护" : "可换向";
            StatusLine = $"{_magazine}/{pattern.Capacity} · {(input.Crouched ? "蹲姿" : "站姿")} · {stage}";
            if (_magazine == pattern.Capacity) return BeginReload(pattern, curve, input.Crouched);
        }
        _previous = aim;
        if (_shot > 0)
        {
            var index = _shot - (float)((_nextRound - _elapsed) / pattern.SecondsPerShot);
            Scene.TraceOffset = new(0, curve.Sample(index, input.Crouched).Pitch);
        }
        return CreateResult();
    }

    private void ReturnGuide(ValorantCurve curve)
    {
        var fade = Math.Clamp(1 - (_elapsed - _releasedAt) / curve.Recovery, 0, 1);
        Scene.TraceOffset = new(0, (float)fade * _returnPitch);
    }

    private TrainingFrameResult BeginReload(RecoilPattern pattern, ValorantCurve curve, bool crouched)
    {
        _reload = Math.Max(double.Epsilon, 2.5 - (_elapsed - (_nextRound - pattern.SecondsPerShot)));
        _returnPitch = curve.Sample(_shot - 1, crouched).Pitch;
        _releasedAt = _nextRound - pattern.SecondsPerShot;
        ReturnGuide(curve);
        StatusLine = $"换弹 2.5 秒 · 均偏 {_sum / _shot:0.00}°";
        return CreateResult();
    }

    private void RecordGuide(Vector2 aim, SprayGuide guide)
    {
        if (_shot == 0)
        {
            Scene.GuideTicks.Clear();
            Scene.SprayOrigin = AimMath.ForwardFromAngles(aim.X, aim.Y);
            _originPitch = aim.Y;
        }
        _shot++;
        float error = aim.Y + guide.Pitch - _originPitch;
        _sum += Math.Abs(error);
        var ray = AimMath.ForwardFromAngles(aim.X, aim.Y + guide.Pitch);
        if (OnWall(ray)) Scene.GuideTicks.Add(EyePosition + ray * (WallZ / ray.Z));
        DetailLine = $"偏 {error:+0.00;-0.00;0}°  横 {guide.YawMagnitude:0.00}°  散 {guide.Spread:0.00}°";
    }

    // CS:GO reference is exported on the first 64 Hz tick at or after each deadline.
    public static double Deadline(RecoilPattern pattern, int index)
    {
        double time = index * (double)pattern.SecondsPerShot;
        return pattern.HasTrace ? Math.Ceiling(time * 64 - 1e-5) / 64 : time;
    }

    // Continuous training cursor between reference samples, not a game camera model.
    private void UpdateTrace(RecoilPattern pattern)
    {
        var last = pattern.Steps[_shot - 1];
        var start = new Vector2(last.YawDegrees, last.PitchDegrees);
        Scene.TraceOffset = start;
        if (_shot >= pattern.Capacity) return;
        var next = pattern.Steps[_shot];
        var previous = Deadline(pattern, _shot - 1);
        var t = (float)Math.Clamp((_elapsed - previous) / (Deadline(pattern, _shot) - previous), 0, 1);
        Scene.TraceOffset = Vector2.Lerp(start, new Vector2(next.YawDegrees, next.PitchDegrees), t);
    }

    private static bool OnWall(Vector3 ray)
    {
        if (ray.Z <= 0) return false;
        var hit = EyePosition + ray * (WallZ / ray.Z);
        return MathF.Abs(hit.X) <= 7 && hit.Y is >= 0 and <= 3.5f;
    }

    private void Record(Vector2 aim, RecoilStep step)
    {
        var ray = AimMath.ForwardFromAngles(aim.X + step.YawDegrees, aim.Y + step.PitchDegrees);
        var error = AimMath.AngularDistanceDegrees(Scene.SprayOrigin, ray);
        _sum += error;
        var right = Vector3.Normalize(Vector3.Cross(Scene.SprayOrigin, Vector3.UnitY));
        var up = Vector3.Cross(right, Scene.SprayOrigin);
        var forward = Vector3.Dot(ray, Scene.SprayOrigin);
        _horizontal += Math.Atan2(Vector3.Dot(right, ray), forward) * 180 / Math.PI;
        _vertical += Math.Atan2(Vector3.Dot(up, ray), forward) * 180 / Math.PI;
        if (error <= MathF.Atan(Radius / WallZ) * 180 / MathF.PI) Hits++;
        else Misses++;
        if (OnWall(ray))
            Scene.BulletMarks.Add(new BulletMarkSnapshot(EyePosition + ray * (WallZ / ray.Z), _shot + 1));
        DetailLine = $"64 tick 模型 · 平均偏差 {_sum / (_shot + 1):0.00}°";
    }

    private void Finish()
    {
        _finished = true;
        Scene.TraceOffset = default;
        StatusLine = $"{_shot} 发 · 均偏 {_sum / _shot:0.00}° · R 再练";
        DetailLine = $"水平 {_horizontal / _shot:+0.00;-0.00;0}°  垂直 {_vertical / _shot:+0.00;-0.00;0}°";
    }
}
