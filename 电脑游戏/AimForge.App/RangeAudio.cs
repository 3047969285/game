using System.Runtime.InteropServices;
using AimForge.Core.Combat;

namespace AimForge.App;

// Optional user-supplied PCM WAV. PlaySound has one channel, so prefer a mixed hit clip.
internal sealed class RangeAudio : IDisposable
{
    private readonly Dictionary<(WeaponKind, bool), GCHandle> _clips = new();

    private readonly RecordedClip[] _shots = [new("Shot1"), new("Shot2"), new("Shot3"),
        new("Shot1"), new("Shot2"), new("Shot3")];
    private readonly RecordedClip _reload = new("Reload");
    private int _next;
    private bool _muted;

    public void Toggle()
    {
        _muted = !_muted;
        if (_muted) Stop();
    }

    public void Stop()
    {
        PlaySoundW(IntPtr.Zero, IntPtr.Zero, 0);
        foreach (var clip in _shots) clip.Stop();
        _reload.Stop();
    }

    public void Reload()
    {
        if (!_muted) _reload.Play();
    }

    public RangeAudio()
    {
        foreach (var weapon in RecoilPatternLibrary.SupportedWeapons)
        {
            Load(weapon, false, $"{weapon}.wav");
            Load(weapon, true, $"{weapon}.hit.wav");
        }
    }

    private void Load(WeaponKind weapon, bool hit, string name)
    {
        var path = Path.Combine(AppContext.BaseDirectory, "audio", name);
        try
        {
            if (!File.Exists(path) || new FileInfo(path).Length is < 44 or > 4194304) return;
            var bytes = File.ReadAllBytes(path);
            if (!bytes.AsSpan(0, 4).SequenceEqual("RIFF"u8) ||
                !bytes.AsSpan(8, 4).SequenceEqual("WAVE"u8) ||
                BitConverter.ToUInt32(bytes, 4) != bytes.Length - 8) return;
            _clips[(weapon, hit)] = GCHandle.Alloc(bytes, GCHandleType.Pinned);
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            Diagnostics.AppLog.Error($"无法加载 {name}", error);
        }
    }

    public void Play(WeaponKind weapon, bool hit)
    {
        if (_muted) return;
        if (_clips.TryGetValue((weapon, hit), out var sample) ||
            _clips.TryGetValue((weapon, false), out sample))
            PlaySoundW(sample.AddrOfPinnedObject(), IntPtr.Zero, 0x0007);
        else
        {
            _shots[_next].Play();
            _next = (_next + 1) % _shots.Length;
        }
    }

    public void Dispose()
    {
        Stop();
        foreach (var clip in _shots) clip.Dispose();
        _reload.Dispose();
        PlaySoundW(IntPtr.Zero, IntPtr.Zero, 0);
        foreach (var sample in _clips.Values) sample.Free();
        _clips.Clear();
    }

    [DllImport("winmm.dll", ExactSpelling = true)]
    private static extern bool PlaySoundW(IntPtr sound, IntPtr module, uint flags);
}
