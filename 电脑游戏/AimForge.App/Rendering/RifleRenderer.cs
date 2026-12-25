using Silk.NET.OpenGL;

namespace AimForge.App.Rendering;

public sealed partial class GlSceneRenderer
{
    private const int Vertices = 1476;
    private const int Stride = 7 * sizeof(float);
    private uint _rifle, _mesh, _poses;
    private int _aspect, _blend;
    public bool ShowRifle { get; set; } = true;
    public float FirePhase { get; set; } = 1;

    private unsafe void LoadRifle()
    {
        var gl = Gl;
        using var data = typeof(GlSceneRenderer).Assembly.GetManifestResourceStream("AimForge.App.Assets.Rifle.bin")!;
        var bytes = new byte[Vertices * Stride * 7];
        data.ReadExactly(bytes);
        _rifle = CompileProgram(gl, Vertex, Fragment);
        _aspect = gl.GetUniformLocation(_rifle, "aspect");
        _blend = gl.GetUniformLocation(_rifle, "phase");
        _mesh = gl.GenVertexArray();
        _poses = gl.GenBuffer();
        gl.BindVertexArray(_mesh);
        gl.BindBuffer(BufferTargetARB.ArrayBuffer, _poses);
        fixed (byte* ptr = bytes)
            gl.BufferData(BufferTargetARB.ArrayBuffer, (nuint)bytes.Length, ptr, BufferUsageARB.StaticDraw);
        for (uint i = 0; i < 5; i++) gl.EnableVertexAttribArray(i);
        gl.BindVertexArray(0);
    }

    private unsafe void DrawRifle(float aspect)
    {
        var gl = Gl;
        var frame = FirePhase * 6;
        var left = Math.Min(5, (int)frame);
        var offset = left * Vertices * Stride;
        gl.Clear(ClearBufferMask.DepthBufferBit);
        gl.Enable(EnableCap.DepthTest);
        gl.Disable(EnableCap.CullFace);
        gl.UseProgram(_rifle);
        gl.Uniform1(_aspect, aspect);
        gl.Uniform1(_blend, frame - left);
        gl.BindVertexArray(_mesh);
        gl.BindBuffer(BufferTargetARB.ArrayBuffer, _poses);
        Attribute(0, offset);
        Attribute(1, offset + 12);
        Attribute(2, offset + 24, 1);
        Attribute(3, offset + Vertices * Stride);
        Attribute(4, offset + Vertices * Stride + 12);
        gl.DrawArrays(PrimitiveType.Triangles, 0, Vertices);
        gl.BindVertexArray(0);
        gl.Enable(EnableCap.CullFace);

        void Attribute(uint id, int start, int size = 3) =>
            gl.VertexAttribPointer(id, size, VertexAttribPointerType.Float, false, Stride, (void*)start);
    }

    private const string Vertex = """
        #version 330 core
        layout(location=0) in vec3 p0;
        layout(location=1) in vec3 n0;
        layout(location=2) in float material;
        layout(location=3) in vec3 p1;
        layout(location=4) in vec3 n1;
        uniform float phase, aspect;
        out vec3 color;
        void main() {
            vec3 p = mix(p0,p1,phase) + vec3(3.25,5.3,-3.6);
            gl_Position = vec4(vec2(p.x/aspect,p.z)*(780.0/450.0),p.y-2.0,p.y);
            vec3 n = normalize(mix(n0,n1,phase));
            vec3 base = material > 2.5 ? vec3(52,69,76) :
                        material > 1.5 ? vec3(175,93,49) : vec3(74,94,115);
            float light = max(dot(n,vec3(-0.45,-0.5,0.74)),0.0);
            color = base * ((0.62 + 0.55*light + 0.16*max(n.z,0.0))/255.0);
        }
        """;

    private const string Fragment = """
        #version 330 core
        in vec3 color;
        out vec4 result;
        void main() { result = vec4(color,1.0); }
        """;
}
