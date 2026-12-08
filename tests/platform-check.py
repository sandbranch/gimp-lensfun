# Runs inside an installed GIMP without a window (gimp-console, see
# .github/workflows/platforms.yml) after a release build has been put in
# the user's folders, exactly where a user would put it. Checks that the
# plug-in registers and corrects, and that lensfun:correct loads and finds
# the database it came with. Works the same on Linux, Windows and macOS:
# no shell, no subprocess, only GIMP and GEGL.
#
# Prints PASS or FAIL per check and "PLATFORM-CHECK OK" or
# "PLATFORM-CHECK FAILED" at the end.
import array
import traceback

import gi
gi.require_version('Gimp', '3.0')
gi.require_version('Gegl', '0.4')
from gi.repository import Gimp, Gegl, GLib

LENS = 'Nikkor AF-S 18-105mm f/3.5-5.6G DX ED VR'
W, H = 300, 200
results = []

print('user data dir:', GLib.get_user_data_dir())
print('GIMP directory:', Gimp.directory())


def check(name, fn):
    try:
        fn()
        results.append(True)
        print('PASS', name)
    except Exception:
        results.append(False)
        print('FAIL', name)
        for line in traceback.format_exc().strip().splitlines():
            print('   ', line)


def grid():
    px = array.array('f')
    for y in range(H):
        for x in range(W):
            v = 0.1 if (x % 10 < 2 or y % 10 < 2) else 0.8
            px.extend([v, v * 0.9, v * 0.7, 1.0])
    return px


def changed(a, b):
    return sum(1 for p, q in zip(a, b) if abs(p - q) > 0.05)


def plugin():
    proc = Gimp.get_pdb().lookup_procedure('plug-in-lensfun')
    assert proc is not None, 'plug-in-lensfun is not registered'
    image = Gimp.Image.new_with_precision(W, H, Gimp.ImageBaseType.RGB,
                                          Gimp.Precision.FLOAT_LINEAR)
    layer = Gimp.Layer.new(image, 'photo', W, H, Gimp.ImageType.RGBA_IMAGE,
                           100, Gimp.LayerMode.NORMAL)
    image.insert_layer(layer, None, 0)
    rect = Gegl.Rectangle.new(0, 0, W, H)
    before = grid()
    buf = layer.get_buffer()
    buf.set(rect, 'RGBA float', before.tobytes())
    buf.flush()
    config = proc.create_config()
    config.set_property('run-mode', Gimp.RunMode.NONINTERACTIVE)
    config.set_property('image', image)
    config.set_core_object_array('drawables', [layer])
    config.set_property('camera-maker', 'Nikon')
    config.set_property('camera-model', 'D90')
    config.set_property('lens-model', LENS)
    config.set_property('focal-length', 18.0)
    status = proc.run(config).index(0)
    assert status == Gimp.PDBStatusType.SUCCESS, status.value_nick
    after = array.array('f', bytes(layer.get_buffer().get(
        rect, 1.0, 'RGBA float', Gegl.AbyssPolicy.NONE)))
    n = changed(before, after)
    print('    plug-in changed %d values' % n)
    assert n > 1000, 'the plug-in did not correct the image'


def new_image():
    image = Gimp.Image.new_with_precision(W, H, Gimp.ImageBaseType.RGB,
                                          Gimp.Precision.FLOAT_LINEAR)
    layer = Gimp.Layer.new(image, 'photo', W, H, Gimp.ImageType.RGBA_IMAGE,
                           100, Gimp.LayerMode.NORMAL)
    image.insert_layer(layer, None, 0)
    before = grid()
    buf = layer.get_buffer()
    buf.set(Gegl.Rectangle.new(0, 0, W, H), 'RGBA float', before.tobytes())
    buf.flush()
    return image, layer, before


def read(layer):
    return array.array('f', bytes(layer.get_buffer().get(
        Gegl.Rectangle.new(0, 0, W, H), 1.0, 'RGBA float',
        Gegl.AbyssPolicy.NONE)))


def operation():
    # the way a user gets it: GIMP itself applies lensfun:correct to a
    # layer (GIMP loads the GEGL operations, not this script's process)
    image, layer, before = new_image()
    flt = Gimp.DrawableFilter.new(layer, 'lensfun:correct', 'lensfun')
    assert flt is not None, 'GIMP does not know lensfun:correct'
    config = flt.get_config()
    for key, value in dict(camera_maker='Nikon', camera_model='D90',
                           lens_model=LENS, focal_length=18.0).items():
        config.set_property(key.replace('_', '-'), value)
    flt.update()
    layer.merge_filter(flt)
    n = changed(before, read(layer))
    print('    lensfun:correct changed %d values' % n)
    # without its database it passes the image through unchanged
    assert n > 1000, 'lensfun:correct did not find its database'


check('plug-in-lensfun registers and corrects', plugin)
check('lensfun:correct loads and corrects with its database', operation)
print('PLATFORM-CHECK', 'OK' if results and all(results) else 'FAILED')
