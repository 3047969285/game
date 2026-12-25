using System.Numerics;
using AimForge.App.UI;
using AimForge.Core.Combat;
using AimForge.Core.Input;
using AimForge.Core.Settings;
using AimForge.Core.Training;
using UiVector4 = AimForge.App.UI.Vector4;

namespace AimForge.App.Rendering;

/// <summary>
/// Draws the training scene with CPU projection + 2D overlay (same path as HUD/crosshair).
/// Avoids broken OpenGL MVP on some GPU drivers.
/// </summary>
public static class ProjectedSceneRenderer
{
    private static readonly Vector3 Eye = new(0f, 1.65f, 0f);

    private static readonly UiVector4 Sky = new(0.14f, 0.16f, 0.21f, 1f);
    private static readonly UiVector4 Floor = new(0.105f, 0.13f, 0.17f, 1f);
    private static readonly UiVector4 Wall = new(0.19f, 0.235f, 0.29f, 1f);
    private static readonly UiVector4 WallEdge = new(0.52f, 0.55f, 0.60f, 1f);
    private static readonly UiVector4 SideWall = new(0.22f, 0.24f, 0.28f, 1f);
    public static UiVector4 GroupColor(int shot) => shot switch
    {
        <= 10 => new(0.34f, 0.86f, 1f, 1f),
        <= 20 => UiVector4.Yellow,
        _ => new(1f, 0.44f, 0.38f, 1f)
    };

    public static void Draw(
        OverlayRenderer overlay,
        TrainingSceneState scene,
        CameraController camera,
        AimSettings settings,
        int screenW,
        int screenH)
    {
        overlay.DrawRect(0, 0, screenW, screenH, Sky);

        var aspect = (float)screenW / screenH;
        var hFov = settings.ViewFov(aspect);

        if (scene.SceneKind == SceneKind.SprayWall)
        {
            DrawSprayWall(overlay, scene, camera, hFov, aspect, screenW, screenH);
        }
        else
        {
            DrawTrainingRoom(overlay, scene, camera, hFov, aspect, screenW, screenH);
        }
    }

    private static void DrawTrainingRoom(
        OverlayRenderer overlay,
        TrainingSceneState scene,
        CameraController camera,
        float hFov,
        float aspect,
        int screenW,
        int screenH)
    {
        var yaw = camera.Yaw;
        var pitch = camera.Pitch;

        var view = new Projection(yaw, pitch, hFov, aspect, screenW, screenH);
        overlay.DrawRect(0, screenH * 0.5f, screenW, screenH * 0.5f, Floor);
        if (TryProjectQuad(view,
            new(-12, 4, 18), new(12, 4, 18), new(12, 0, 18), new(-12, 0, 18),
            out var tl, out var tr, out var br, out var bl))
        {
            overlay.DrawScreenQuad(tl, tr, br, bl, Wall);
            for (int i = 1; i < 12; i++)
            {
                var t = i / 12f;
                var a = Vector2.Lerp(tl, tr, t);
                var b = Vector2.Lerp(bl, br, t);
                overlay.DrawScreenQuad(a, a + Vector2.UnitX, b + Vector2.UnitX, b, Floor);
            }
            var rail = new Vector2(0, 3);
            overlay.DrawScreenQuad(tl, tr, tr + rail, tl + rail, UiVector4.Accent);
        }

        foreach (var target in scene.Targets)
        {
            if (!target.Active)
            {
                continue;
            }

            DrawBox(overlay, target.Center, target.HalfExtents,
                new UiVector4(target.Color.X, target.Color.Y, target.Color.Z, 1f),
                view);
        }
    }

    private static void DrawSprayWall(
        OverlayRenderer overlay,
        TrainingSceneState scene,
        CameraController camera,
        float hFov,
        float aspect,
        int screenW,
        int screenH)
    {
        var yaw = camera.Yaw + scene.TraceOffset.X;
        var pitch = Math.Clamp(camera.Pitch + scene.TraceOffset.Y, -89f, 89f);
        var view = new Projection(yaw, pitch, hFov, aspect, screenW, screenH);
        overlay.DrawRect(0, screenH * 0.5f, screenW, screenH * 0.5f, Floor);
        if (TryProjectQuad(view,
            new(-7, 3.5f, 8), new(7, 3.5f, 8), new(7, 0, 8), new(-7, 0, 8),
            out var tl, out var tr, out var br, out var bl))
        {
            overlay.DrawScreenQuad(tl, tr, br, bl, Wall);
            for (int i = 1; i < 7; i++)
            {
                var a = Vector2.Lerp(tl, bl, i / 7f);
                var b = Vector2.Lerp(tr, br, i / 7f);
                overlay.DrawScreenQuad(a, b, b + Vector2.UnitY, a + Vector2.UnitY, SideWall);
            }
            var edge = new Vector2(0, 3);
            overlay.DrawScreenQuad(tl, tr, tr + edge, tl + edge, WallEdge);
            overlay.DrawScreenQuad(bl, br, br + edge, bl + edge, Floor);
            for (int i = 1; i < 28; i++)
            {
                var a = Vector2.Lerp(tl, tr, i / 28f);
                var b = Vector2.Lerp(bl, br, i / 28f);
                overlay.DrawScreenQuad(a, a + Vector2.UnitX, b + Vector2.UnitX, b, SideWall);
            }
        }
        if (scene.SprayOrigin.Z > 0 && TryProject(view,
            Eye + scene.SprayOrigin * 8, out var cx, out var cy, out var depth))
        {
            var radius = screenW * 0.5f * AimForge.Core.Training.Modes.RecoilTrainingMode.Radius /
                (depth * MathF.Tan(hFov * MathF.PI / 360));
            DrawRing(overlay, new(cx, cy), radius);
        }
        DrawGuideTicks(overlay, scene, view);
        foreach (var mark in scene.BulletMarks)
        {
            if (!TryProject(view, mark.Position,
                out var x, out var y, out _)) continue;
            overlay.DrawRect(x - 4, y - 4, 8, 8, Floor);
            overlay.DrawRect(x - 2, y - 2, 4, 4, GroupColor(mark.Shot));
        }
    }

    private static void DrawGuideTicks(OverlayRenderer overlay, TrainingSceneState scene,
        in Projection view)
    {
        foreach (var point in scene.GuideTicks)
        {
            if (TryProject(view, point, out var x, out var y, out _))
                overlay.DrawRect(x - 7, y - 1, 14, 2, UiVector4.Accent);
        }
    }

    private static readonly Vector2[] Circle = Enumerable.Range(1, 32)
        .Select(i => MathF.Tau * i / 32f)
        .Select(angle => new Vector2(MathF.Cos(angle), MathF.Sin(angle))).ToArray();

    private static void DrawRing(OverlayRenderer overlay, Vector2 center, float radius)
    {
        var prev = Vector2.UnitX;
        foreach (var unit in Circle)
        {
            overlay.DrawScreenQuad(center + prev * radius, center + unit * radius,
                center + unit * (radius + 2), center + prev * (radius + 2), UiVector4.Accent);
            prev = unit;
        }
        overlay.DrawRect(center.X - 2, center.Y - 2, 4, 4, UiVector4.White);
    }

    private static void DrawBox(OverlayRenderer overlay, Vector3 center, Vector3 halfExtents,
        UiVector4 color, in Projection view)
    {
        var x = Vector3.UnitX * halfExtents.X;
        var y = Vector3.UnitY * halfExtents.Y;
        if (!TryProjectQuad(view,
            center - x + y, center + x + y, center + x - y, center - x - y,
            out var tl, out var tr, out var br, out var bl)) return;
        overlay.DrawScreenQuad(tl, tr, br, bl, color);
        var mid = (tl + br) * 0.5f;
        overlay.DrawRect(mid.X - 2, mid.Y - 2, 4, 4, UiVector4.White);
    }

    private static bool TryProjectQuad(
        in Projection view,
        Vector3 a, Vector3 b, Vector3 c, Vector3 d,
        out Vector2 tl, out Vector2 tr, out Vector2 br, out Vector2 bl)
    {
        tl = tr = br = bl = default;
        if (!TryProject(view, a, out tl.X, out tl.Y, out _))
        {
            return false;
        }

        if (!TryProject(view, b, out tr.X, out tr.Y, out _))
        {
            return false;
        }

        if (!TryProject(view, c, out br.X, out br.Y, out _))
        {
            return false;
        }

        if (!TryProject(view, d, out bl.X, out bl.Y, out _))
        {
            return false;
        }

        return true;
    }

    private readonly struct Projection
    {
        public readonly Vector3 Forward, Right, Up;
        public readonly float TanHalfH, TanHalfV;
        public readonly int Width, Height;

        public Projection(float yaw, float pitch, float fov, float aspect, int width, int height)
        {
            Forward = AimMath.ForwardFromAngles(yaw, pitch);
            Right = Vector3.Normalize(Vector3.Cross(Forward, Vector3.UnitY));
            Up = Vector3.Cross(Right, Forward);
            TanHalfH = MathF.Tan(fov * MathF.PI / 360f);
            TanHalfV = TanHalfH / aspect;
            Width = width;
            Height = height;
        }
    }

    private static bool TryProject(
        in Projection view, Vector3 world,
        out float sx, out float sy, out float depth)
    {
        sx = sy = 0f;
        var screenW = view.Width;
        var screenH = view.Height;
        var delta = world - Eye;

        depth = Vector3.Dot(delta, view.Forward);
        if (depth < 0.05f)
        {
            return false;
        }

        var rx = Vector3.Dot(delta, view.Right);
        var uy = Vector3.Dot(delta, view.Up);
        var tanHalfH = view.TanHalfH;
        var tanHalfV = view.TanHalfV;

        var ndcX = rx / (depth * tanHalfH);
        var ndcY = uy / (depth * tanHalfV);

        sx = (ndcX * 0.5f + 0.5f) * screenW;
        sy = (0.5f - ndcY * 0.5f) * screenH;
        return sx >= -screenW && sx <= screenW * 2f && sy >= -screenH && sy <= screenH * 2f;
    }
}
