project('gimp-lensfun', 'cpp',
  version: '0.3.0',
  license: 'GPL-3.0-or-later',
  meson_version: '>= 0.60.0',
  default_options: ['cpp_std=c++17', 'warning_level=1', 'buildtype=debugoptimized'],
)

# M_PI and the other constants of <cmath> on Windows
if host_machine.system() == 'windows'
  add_project_arguments('-D_USE_MATH_DEFINES', language: 'cpp')
endif

gimp_dep = dependency('gimp-3.0', version: '>= 3.0')
gimpui_dep = dependency('gimpui-3.0', version: '>= 3.0')
gegl_dep = dependency('gegl-0.4')

# GIMP 3 loads each plug-in from a folder of the same name as its binary.
plugindir = get_option('plugindir')
if plugindir == ''
  plugindir = gimp_dep.get_variable(pkgconfig: 'gimplibdir') / 'plug-ins'
endif
plugindir = plugindir / meson.project_name()

# Lensfun 0.3: the system library, or built from source and linked in,
# which makes the plug-in independent of the system's lensfun.
if get_option('bundled_lensfun').enabled()
  lensfun_dep = dependency('', required: false)
else
  lensfun_dep = dependency('lensfun', version: ['>= 0.3.0', '< 0.3.90'],
                           required: get_option('bundled_lensfun').disabled())
endif
bundle = not lensfun_dep.found()
if bundle
  cmake = import('cmake')
  opts = cmake.subproject_options()
  opts.add_cmake_defines({
    'CMAKE_POLICY_VERSION_MINIMUM': '3.5',
    'CMAKE_BUILD_TYPE': 'Release',
    'BUILD_STATIC': true,
    'CMAKE_POSITION_INDEPENDENT_CODE': true,
    'BUILD_TESTS': false,
    'BUILD_LENSTOOL': false,
    'BUILD_DOC': false,
    'INSTALL_PYTHON_MODULE': false,
    'INSTALL_HELPER_SCRIPTS': false,
  })
  # on Windows lensfun's own regex (tre), linked in, rather than a
  # regex.h a build machine may have (MSYS2's libsystre), whose DLL GIMP
  # does not ship
  if host_machine.system() == 'windows'
    opts.add_cmake_defines({'HAVE_REGEX_H': false})
  endif
  opts.set_install(false)
  lensfun_sub = cmake.subproject('lensfun', options: opts)
  lensfun_dep = [lensfun_sub.dependency('lensfun'),
                 dependency('glib-2.0')]
  # where the system has no regex.h (Windows), lensfun brings its own,
  # which a static lensfun needs linked in too
  if 'tre_regex' in lensfun_sub.target_list()
    lensfun_dep += lensfun_sub.dependency('tre_regex')
  endif
endif

executable(meson.project_name(),
  'src/correct.cpp',
  'src/gimplensfun.cpp',
  'src/lensdb.cpp',
  'src/lensdb-exif.cpp',
  dependencies: [gimp_dep, gimpui_dep, gegl_dep, lensfun_dep],
  cpp_args: bundle ? ['-DCONF_LENSFUN_STATIC'] : [],
  install: true,
  install_dir: plugindir,
)

# The database goes next to the plug-in: the one of the given folder, or
# the one of the bundled lensfun. Newer updates by lensfun-update-data in
# the user's data folder are used when they are newer.
db_source = get_option('lensfun_db')
if db_source == '' and bundle
  db_source = meson.current_source_dir() / 'subprojects' / 'lensfun' / 'data' / 'db'
endif
if db_source != ''
  install_subdir(db_source, install_dir: plugindir / 'lensfun-db',
                 strip_directory: true)
endif

# lensfun:correct, the same correction as a GEGL operation. Its database
# goes next to (not into) the folder of GEGL operations, which GEGL scans
# for modules.
if not get_option('gegl_op').disabled()
  moduledir = get_option('moduledir')
  if moduledir == ''
    moduledir = gegl_dep.get_variable(pkgconfig: 'pluginsdir')
  endif
  op_db_dir = moduledir / '..' / 'lensfun-db'

  shared_module('lensfun-correct',
    'gegl/lensfun-correct.cc',
    'src/correct.cpp',
    'src/lensdb.cpp',
    name_prefix: '',
    # GEGL on macOS loads only .dylib files as operations
    name_suffix: host_machine.system() == 'darwin' ? 'dylib' : [],
    include_directories: include_directories('src', 'gegl'),
    dependencies: [gegl_dep, lensfun_dep],
    cpp_args: [
      '-DGETTEXT_PACKAGE="gimp-lensfun"',
      '-DLENSFUN_OP_DB_DIR="' + op_db_dir + '"',
    ] + (bundle ? ['-DCONF_LENSFUN_STATIC'] : []),
    install: true,
    install_dir: moduledir,
  )

  if db_source != ''
    install_subdir(db_source, install_dir: op_db_dir, strip_directory: true)
  endif
endif

# Unit tests of the database functions and the correction, without GIMP
# (meson test). They need a database: the one that is installed, if any.
test_lensfun = executable('test-lensfun',
  'tests/test-lensfun.cpp',
  'src/correct.cpp',
  'src/lensdb.cpp',
  include_directories: include_directories('src'),
  dependencies: [gegl_dep, lensfun_dep],
  cpp_args: bundle ? ['-DCONF_LENSFUN_STATIC'] : [],
  build_by_default: false,
)
test_env = environment()
# not the user's database updates and own lenses
test_env.set('XDG_DATA_HOME', meson.current_build_dir() / 'test-data')
# no GEGL operations are needed: none are loaded
test_env.set('GEGL_PATH', meson.current_build_dir() / 'test-data')
# for -Db_sanitize=address,undefined: reports about lensfun itself
test_env.set('UBSAN_OPTIONS', 'halt_on_error=1:print_stacktrace=1:suppressions='
             + meson.current_source_dir() / 'tests' / 'ubsan.supp')
test_env.set('LSAN_OPTIONS', 'suppressions='
             + meson.current_source_dir() / 'tests' / 'lsan.supp')
test('lensfun', test_lensfun, args: [db_source], env: test_env,
     timeout: 120)
# meson test --setup valgrind: reads of uninitialized memory
add_test_setup('valgrind',
  exe_wrapper: ['valgrind', '--error-exitcode=1', '--leak-check=no'],
  timeout_multiplier: 20)
