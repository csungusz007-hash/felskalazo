"""
Egyszerű játék-felskálázó Windowsra (saját program, a Lossless Scaling / Magpie működési elvén).

Hogyan működik:
  1. Megkeresi a játék ablakát, és a képét rögzíti (DXGI Desktop Duplication, a dxcam könyvtárral).
  2. A GPU-n felnagyítja (Catmull-Rom bikubikus szűrő), majd adaptív élesítést tesz rá.
  3. Egy keret nélküli, teljes képernyős, kattintás-áteresztő ablakban megjeleníti.
     Ez az ablak ki van zárva a képernyőrögzítésből, így nem rögzíti saját magát.

Nem nyúl bele a játékba (nem injektál semmit), csak a képernyőt olvassa, ahogy az OBS is.

Telepítés:   pip install dxcam glfw moderngl numpy
Indítás:     python felskalazo.py --ablak Fortnite --elesites 0.5
Kilépés:     F10
"""

import argparse
import ctypes
import ctypes.wintypes as wt
import sys
import time

import numpy as np
import dxcam
import glfw
import moderngl

user32 = ctypes.windll.user32

# Valódi pixelméretek a Windows-nagyítás (DPI) ellenére
try:
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    pass

OWN_TITLE = "Felskalazo"
VK_F10 = 0x79
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
LWA_ALPHA = 0x2
WDA_EXCLUDEFROMCAPTURE = 0x11


# ---------------------------------------------------------------- ablakkeresés
def find_window(part):
    part = part.lower()
    found = []
    EnumProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n == 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        title = buf.value
        if part in title.lower() and OWN_TITLE not in title:
            found.append(hwnd)
            return False
        return True

    user32.EnumWindows(EnumProc(cb), 0)
    return found[0] if found else None


def client_rect(hwnd):
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    p = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(p))
    return (p.x, p.y, p.x + r.right, p.y + r.bottom)


# ---------------------------------------------------------------- shaderek
VERT = """
#version 330
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
"""

# 1. menet: bikubikus (Catmull-Rom) nagyítás
UPSCALE = """
#version 330
uniform sampler2D src;
uniform vec2 srcSize;
uniform vec2 outSize;
out vec4 color;

float k(float x) {
    x = abs(x);
    if (x < 1.0) return 1.5*x*x*x - 2.5*x*x + 1.0;
    if (x < 2.0) return -0.5*x*x*x + 2.5*x*x - 4.0*x + 2.0;
    return 0.0;
}

void main() {
    vec2 uv = gl_FragCoord.xy / outSize;
    uv.y = 1.0 - uv.y;                       // a rögzített kép fejjel lefelé érkezik
    vec2 p = uv * srcSize - 0.5;
    vec2 f = floor(p);
    vec2 t = p - f;
    ivec2 maxc = ivec2(srcSize) - 1;
    vec4 sum = vec4(0.0);
    float ws = 0.0;
    for (int j = -1; j <= 2; j++)
    for (int i = -1; i <= 2; i++) {
        ivec2 c = clamp(ivec2(f) + ivec2(i, j), ivec2(0), maxc);
        float w = k(float(i) - t.x) * k(float(j) - t.y);
        sum += texelFetch(src, c, 0) * w;
        ws += w;
    }
    color = clamp(sum / ws, 0.0, 1.0);
}
"""

# 2. menet: adaptív élesítés (a már élesebb részeket kevésbé élesíti, így kevesebb a fényudvar)
SHARPEN = """
#version 330
uniform sampler2D img;
uniform vec2 offset;
uniform float sharp;
out vec4 color;

void main() {
    ivec2 c = ivec2(gl_FragCoord.xy - offset);
    ivec2 m = textureSize(img, 0) - 1;
    vec3 e = texelFetch(img, c, 0).rgb;
    vec3 b = texelFetch(img, clamp(c + ivec2( 0, 1), ivec2(0), m), 0).rgb;
    vec3 d = texelFetch(img, clamp(c + ivec2(-1, 0), ivec2(0), m), 0).rgb;
    vec3 f = texelFetch(img, clamp(c + ivec2( 1, 0), ivec2(0), m), 0).rgb;
    vec3 h = texelFetch(img, clamp(c + ivec2( 0,-1), ivec2(0), m), 0).rgb;
    vec3 mn = min(e, min(min(b, d), min(f, h)));
    vec3 mx = max(e, max(max(b, d), max(f, h)));
    vec3 amp = sqrt(clamp(min(mn, 1.0 - mx) / max(mx, vec3(1e-4)), 0.0, 1.0));
    vec3 w = -amp * mix(0.125, 0.2, sharp);
    vec3 r = (e + (b + d + f + h) * w) / (1.0 + 4.0 * w);
    color = vec4(clamp(r, 0.0, 1.0), 1.0);
}
"""


# ---------------------------------------------------------------- főprogram
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ablak", default="Fortnite", help="a játékablak címének egy része")
    ap.add_argument("--elesites", type=float, default=0.5, help="0.0 - 1.0")
    args = ap.parse_args()

    game = find_window(args.ablak)
    if not game:
        sys.exit(f"Nem találom a(z) '{args.ablak}' ablakot. Fut a játék ablakos módban?")
    region = client_rect(game)
    print("Játékablak:", region)

    cam = dxcam.create(output_color="RGBA")  # elsődleges monitor

    # --- teljes képernyős, keret nélküli, kattintás-áteresztő ablak
    if not glfw.init():
        sys.exit("A glfw nem indult el.")
    mon = glfw.get_primary_monitor()
    mode = glfw.get_video_mode(mon)
    W, H = mode.size.width, mode.size.height
    for hint, val in [
        (glfw.CONTEXT_VERSION_MAJOR, 3), (glfw.CONTEXT_VERSION_MINOR, 3),
        (glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE), (glfw.OPENGL_FORWARD_COMPAT, True),
        (glfw.DECORATED, False), (glfw.FLOATING, True), (glfw.FOCUS_ON_SHOW, False),
    ]:
        glfw.window_hint(hint, val)
    try:
        glfw.window_hint(glfw.MOUSE_PASSTHROUGH, True)
    except Exception:
        pass
    win = glfw.create_window(W, H, OWN_TITLE, None, None)
    glfw.set_window_pos(win, 0, 0)
    glfw.make_context_current(win)
    glfw.swap_interval(0)

    hwnd = glfw.get_win32_window(win)
    ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE,
                          ex | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)
    user32.SetLayeredWindowAttributes(hwnd, 0, 255, LWA_ALPHA)
    if not user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE):
        print("Figyelem: a rögzítésből kizárás nem sikerült (Windows 10 2004 vagy újabb kell).")
    user32.SetForegroundWindow(game)  # a fókusz maradjon a játékon

    ctx = moderngl.create_context()
    up_prog = ctx.program(vertex_shader=VERT, fragment_shader=UPSCALE)
    sh_prog = ctx.program(vertex_shader=VERT, fragment_shader=SHARPEN)
    up_vao = ctx.vertex_array(up_prog, [])
    sh_vao = ctx.vertex_array(sh_prog, [])
    sh_prog["sharp"].value = max(0.0, min(1.0, args.elesites))

    src_tex = mid_tex = fbo = None
    view = None

    def rebuild(rgn):
        nonlocal src_tex, mid_tex, fbo, view
        for o in (src_tex, mid_tex, fbo):
            if o is not None:
                o.release()
        sw, sh = rgn[2] - rgn[0], rgn[3] - rgn[1]
        s = min(W / sw, H / sh)                       # képarány megtartása
        vw, vh = int(sw * s), int(sh * s)
        ox, oy = (W - vw) // 2, (H - vh) // 2
        view = (ox, oy, vw, vh)
        src_tex = ctx.texture((sw, sh), 4)
        src_tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
        mid_tex = ctx.texture((vw, vh), 4)
        mid_tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
        fbo = ctx.framebuffer(color_attachments=[mid_tex])
        up_prog["srcSize"].value = (sw, sh)
        up_prog["outSize"].value = (vw, vh)
        sh_prog["offset"].value = (ox, oy)
        print(f"{sw}x{sh}  ->  {vw}x{vh}  ({s:.2f}x)")

    rebuild(region)
    frames, last_check, last_fps = 0, time.time(), time.time()

    while not glfw.window_should_close(win):
        if user32.GetAsyncKeyState(VK_F10) & 0x8000:
            break

        now = time.time()
        if now - last_check > 1.0:                    # ablak elmozdult / átméreteződött?
            last_check = now
            if not user32.IsWindow(game):
                break
            r = client_rect(game)
            if r != region:
                region = r
                rebuild(region)

        frame = cam.grab(region=region)
        if frame is None:                             # nincs új képkocka
            glfw.poll_events()
            time.sleep(0.0005)
            continue

        src_tex.write(np.ascontiguousarray(frame).tobytes())

        fbo.use()
        ctx.viewport = (0, 0, view[2], view[3])
        src_tex.use(0)
        up_vao.render(moderngl.TRIANGLES, vertices=3)

        ctx.screen.use()
        ctx.viewport = (0, 0, W, H)
        ctx.clear(0, 0, 0)
        ctx.viewport = view
        mid_tex.use(0)
        sh_vao.render(moderngl.TRIANGLES, vertices=3)

        glfw.swap_buffers(win)
        glfw.poll_events()

        frames += 1
        if now - last_fps >= 2.0:
            print(f"Felskálázott FPS: {frames / (now - last_fps):.0f}")
            frames, last_fps = 0, now

    glfw.terminate()
    del cam


if __name__ == "__main__":
    main()
