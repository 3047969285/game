using System.Runtime.InteropServices;
using Silk.NET.OpenGL;

namespace AimForge.App.UI;

public sealed unsafe class FontAtlas(GL gl) : IDisposable
{
    private readonly Dictionary<(string, bool), Glyph> _cache = new();
    private readonly Queue<(string, bool)> _order = new();
    private readonly record struct Glyph(uint Id, int Width, int Height);

    public void DrawText(OverlayRenderer overlay, string text, float x, float y, Vector4 color, bool title = false)
    {
        if (string.IsNullOrEmpty(text)) return;
        var glyph = Get(text, title);
        overlay.DrawTexturedRect(x, y, glyph.Width, glyph.Height, glyph.Id, color);
    }

    public void Prewarm(IEnumerable<string> labels)
    {
        foreach (var label in labels) Get(label, false);
    }

    private Glyph Get(string text, bool title)
    {
        var key = (text, title);
        if (_cache.TryGetValue(key, out var glyph)) return glyph;
        if (_order.Count >= 384 && _cache.Remove(_order.Dequeue(), out var old)) gl.DeleteTexture(old.Id);
        var pixels = af_label(text, title ? 1 : 0, out int w, out int h);
        try
        {
            var id = gl.GenTexture();
            gl.BindTexture(TextureTarget.Texture2D, id);
            gl.TexParameter(TextureTarget.Texture2D, TextureParameterName.TextureMinFilter, (int)GLEnum.Linear);
            gl.TexParameter(TextureTarget.Texture2D, TextureParameterName.TextureMagFilter, (int)GLEnum.Linear);
            gl.TexImage2D(TextureTarget.Texture2D, 0, (int)InternalFormat.Rgba, (uint)w, (uint)h, 0,
                PixelFormat.Rgba, PixelType.UnsignedByte, pixels);
            _order.Enqueue(key);
            return _cache[key] = new(id, w, h);
        }
        finally { af_release_label(pixels); }
    }

    public void Dispose()
    {
        foreach (var glyph in _cache.Values) gl.DeleteTexture(glyph.Id);
        _cache.Clear();
    }

    [DllImport("AimMac")] private static extern void* af_label(string text, int title, out int w, out int h);
    [DllImport("AimMac")] private static extern void af_release_label(void* pixels);
}
