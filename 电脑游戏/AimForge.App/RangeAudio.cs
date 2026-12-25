using System.Runtime.InteropServices;
using AimForge.Core.Combat;

namespace AimForge.App;

// Optional user-supplied PCM WAV. PlaySound has one channel, so prefer a mixed hit clip.
internal sealed class RangeAudio : IDisposable
{
    private readonly Dictionary<(WeaponKind, bool), UserClip> _clips = new();

    private readonly Dictionary<WeaponKind, UserClip> _reloads = new();
    private RecordedClip[] _shots = [];
    private WeaponKind? _selected;
    private readonly RecordedClip _reload = new("Reload");
    private int _next;
    private bool _muted;

    // Prepare voices when entering the range, never during the trigger event.
    public void Select(WeaponKind weapon)
    {
        if (_selected == weapon) return;
        foreach (var clip in _shots) clip.Dispose();
        int variations = weapon switch
        {
            WeaponKind.Ak47 or WeaponKind.Vandal => 3,
            WeaponKind.M4A4 => 1,
            WeaponKind.Phantom => 2,
            _ => throw new ArgumentOutOfRangeException(nameof(weapon))
        };
#if MAC_APP
        int buffers = variations;
#else
        const int buffers = 6;
#endif
        _shots = Enumerable.Range(0, buffers)
            .Select(i => new RecordedClip($"{weapon}{i % variations}")).ToArray();
        _selected = weapon;
        _next = 0;
    }

    public void Toggle()
    {
        _muted = !_muted;
        if (_muted) Stop();
    }

    public void Stop()
    {
#if MAC_APP
        RecordedClip.Silence();
#endif
        UserClip.StopAll();
        foreach (var clip in _shots) clip.Stop();
        _reload.Stop();
    }

    public void Reload()
    {
        if (_muted) return;
        if (_selected is WeaponKind weapon && _reloads.TryGetValue(weapon, out var sample))
            sample.Play();
        else _reload.Play();
    }

    public RangeAudio()
    {
        foreach (var weapon in RecoilPatternLibrary.SupportedWeapons)
        {
            Load(weapon, false, $"{weapon}.wav");
            Load(weapon, true, $"{weapon}.hit.wav");
            Load(weapon, false, $"{weapon}.reload.wav", true);
        }
    }

    private void Load(WeaponKind weapon, bool hit, string name, bool reload = false)
    {
        var path = Path.Combine(Storage.Root, "audio", name);
        try
        {
            if (!File.Exists(path) || new FileInfo(path).Length is < 44 or > 4194304) return;
            var bytes = File.ReadAllBytes(path);
            if (!bytes.AsSpan(0, 4).SequenceEqual("RIFF"u8) ||
                !bytes.AsSpan(8, 4).SequenceEqual("WAVE"u8) ||
                BitConverter.ToUInt32(bytes, 4) != bytes.Length - 8) return;
            var sample = new UserClip(bytes);
            if (reload) _reloads[weapon] = sample;
            else _clips[(weapon, hit)] = sample;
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
            sample.Play();
        else if (_selected == weapon)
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
        foreach (var sample in _clips.Values) sample.Dispose();
        _clips.Clear();
        foreach (var sample in _reloads.Values) sample.Dispose();
        _reloads.Clear();
    }

    private sealed class UserClip(byte[] data) : IDisposable
    {
#if MAC_APP
        private readonly RecordedClip _clip = new(data);
        private static UserClip? _playing;
        public void Play()
        {
            StopAll();
            _playing = this;
            _clip.Play();
        }

        public static void StopAll()
        {
            _playing?._clip.Stop();
            _playing = null;
        }

        public void Dispose() => _clip.Dispose();
#else
        private GCHandle _sample = GCHandle.Alloc(data, GCHandleType.Pinned);
        public void Play() => PlaySoundW(_sample.AddrOfPinnedObject(), 0, 7);
        public static void StopAll() => PlaySoundW(0, 0, 0);
        public void Dispose() => _sample.Free();

        [DllImport("winmm.dll", ExactSpelling = true)]
        private static extern bool PlaySoundW(IntPtr sound, IntPtr module, uint flags);
#endif
    }
}
