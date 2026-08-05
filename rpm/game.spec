%define _app_orgname ru.sashikknox
%define _app_appname stk
%define _app_launcher_name Super Tux Kart

Name:       %{_app_orgname}.%{_app_appname}
Summary:    Super Tux Kart for Aurora OS
Release:    1
Version:    1.5.0
Group:      Amusements/Games
License:    GPLv3
Source0:    %{name}.tar.gz

%define __requires_exclude ^libSDL2.*\\.so.*|libopenal.*\\.so.*|libfreetype.*\\.so.*|libharfbuzz.*\\.so.*|libjpeg.*\\.so.*|libgraphite2.*\\.so.*|libresolv.*\\.so.*$
%define __provides_exclude_from ^%{_datadir}/%{name}/lib/.*\\.so.*$

BuildRequires: rsync
BuildRequires: patchelf
BuildRequires: ninja
BuildRequires: cmake
BuildRequires: extra-cmake-modules
BuildRequires: gcc-c++
BuildRequires: pkgconfig(wayland-client)
BuildRequires: pkgconfig(wayland-cursor)
BuildRequires: pkgconfig(wayland-egl)
BuildRequires: pkgconfig(wayland-protocols)
BuildRequires: pkgconfig(wayland-scanner)
BuildRequires: pkgconfig(glesv2)
BuildRequires: pkgconfig(xkbcommon)
BuildRequires: pkgconfig(vulkan)
BuildRequires: pkgconfig(egl)
BuildRequires: pkgconfig(sdl2)
BuildRequires: pkgconfig(libpulse)
BuildRequires: pkgconfig(openal)
BuildRequires: pkgconfig(freetype2)
BuildRequires: pkgconfig(harfbuzz)
BuildRequires: pkgconfig(libcurl)
BuildRequires: pkgconfig(libpng)
BuildRequires: pkgconfig(libjpeg)
BuildRequires: pkgconfig(zlib)
BuildRequires: pkgconfig(ogg)
BuildRequires: pkgconfig(vorbis)
BuildRequires: pkgconfig(vorbisfile)
BuildRequires: pkgconfig(openssl)
BuildRequires: pkgconfig(sqlite3)
BuildRequires: pkgconfig(glib-2.0)
BuildRequires: pkgconfig(gio-2.0)
BuildRequires: pkgconfig(gio-unix-2.0)

%description
"Game ported by AGENTS.md"

%prep
%setup -q -n %{name}-%{version}

%build
# Step 1: build the Aurora SDL2 fork
cmake \
    -G Ninja \
    -DCMAKE_MAKE_PROGRAM=/usr/bin/ninja \
    -Bbuild/%{_arch}/libsdl \
    -DCMAKE_BUILD_TYPE=Release \
    -DSDL_PULSEAUDIO=ON \
    -DSDL_RPATH=OFF \
    -DSDL_AUDIO=ON \
    -DSDL_STATIC=OFF \
    -DSDL_WAYLAND=ON \
    -DSDL_X11=OFF \
    -DSDL_WAYLAND_LIBDECOR=OFF \
    libsdl
cmake --build build/%{_arch}/libsdl -j`nproc`
pushd build/%{_arch}/libsdl
rsync -avP include-config-release/SDL2/* include/SDL2/
rsync -avP *.so* lib/
popd

# Step 2: build SuperTuxKart against the freshly built SDL2 fork
# (STK uses plain find_library(SDL2_LIBRARY)/find_path(SDL2_INCLUDEDIR), so we
# pass both explicitly: the dev symlink libSDL2.so only appears on `make
# install`, the build tree has just libSDL2-2.0.so.0; STK includes <SDL.h>
# directly, hence SDL2_INCLUDEDIR points at include/SDL2)
# EGL_NO_X11: target's eglplatform.h pulls X11 headers unless it is defined
# (pure Wayland build). STK_INSTALL_DATA_DIR_ABSOLUTE is used verbatim by
# stk-code/CMakeLists.txt for -DSUPERTUXKART_DATADIR (no realpath), so the
# on-device path /usr/share/<name> gets baked in instead of the sb2-mapped one.
env CMAKE_PREFIX_PATH=$PWD/build/%{_arch}/libsdl:$CMAKE_PREFIX_PATH \
cmake -G Ninja -DCMAKE_MAKE_PROGRAM=/usr/bin/ninja \
    -B build/%{_arch}/stk-code -S stk-code \
    -DCMAKE_BUILD_TYPE=Release \
    -DUSE_GLES2=ON \
    -DNO_SHADERC=on \
    -DCHECK_ASSETS=OFF \
    -DBUILD_RECORDER=off \
    -DUSE_WIIUSE=OFF \
    -DMOBILE_STK=ON \
    -DAURORA_FBO=ON \
    -DSDL2_LIBRARY=$PWD/build/%{_arch}/libsdl/lib/libSDL2-2.0.so.0 \
    -DSDL2_INCLUDEDIR=$PWD/build/%{_arch}/libsdl/include/SDL2 \
    -DCMAKE_C_FLAGS="-DEGL_NO_X11 -DAURORA_FBO" \
    -DCMAKE_CXX_FLAGS="-DEGL_NO_X11 -DAURORA_FBO" \
    -DCMAKE_INSTALL_PREFIX=/usr \
    -DSTK_INSTALL_DATA_DIR=share/%{name} \
    -DSTK_INSTALL_DATA_DIR_ABSOLUTE=%{_datadir}/%{name}
cmake --build build/%{_arch}/stk-code -j`nproc`

%install
# here all installs

# game binary
install -m 0755 -D build/%{_arch}/stk-code/bin/supertuxkart %{buildroot}%{_bindir}/%{name}
# bundled SDL2 fork
install -D -s build/%{_arch}/libsdl/libSDL2-2.0.so* -t %{buildroot}%{_datadir}/%{name}/lib
# openal from the build target (direct linking is forbidden by the validator)
install -D %{_libdir}/libopenal.so.1* -t %{buildroot}%{_datadir}/%{name}/lib/
# freetype/harfbuzz/jpeg/graphite2 from the build target (forbidden by the
# validator as direct link dependencies, bundled like openal; graphite2 is
# a harfbuzz dependency, in both targets it lives only in /usr/lib).
# libresolv is NOT bundled on purpose: it is a glibc component and drags
# libc.so.6(GLIBC_PRIVATE) when bundled; it is only excluded from requires
# (always present on the device, STK uses res_query for DNS SRV/TXT).
install -D %{_libdir}/libfreetype.so.6* -t %{buildroot}%{_datadir}/%{name}/lib/
install -D %{_libdir}/libharfbuzz.so.0* -t %{buildroot}%{_datadir}/%{name}/lib/
install -D %{_libdir}/libjpeg.so.62* -t %{buildroot}%{_datadir}/%{name}/lib/
install -D /usr/lib/libgraphite2.so.3* -t %{buildroot}%{_datadir}/%{name}/lib/

# then patch elf path for game binary
patchelf --force-rpath --set-rpath %{_datadir}/%{name}/lib %{buildroot}%{_bindir}/%{name}
# install icons files
install -m 655 -D icons/86.png  %{buildroot}%{_datadir}/icons/hicolor/86x86/apps/%{name}.png
install -m 655 -D icons/108.png %{buildroot}%{_datadir}/icons/hicolor/108x108/apps/%{name}.png
install -m 655 -D icons/128.png %{buildroot}%{_datadir}/icons/hicolor/128x128/apps/%{name}.png
install -m 655 -D icons/172.png %{buildroot}%{_datadir}/icons/hicolor/172x172/apps/%{name}.png

sed "s/__ORGNAME__/%{_app_orgname}/g" game.desktop.in>%{name}.desktop
sed -i "s/__APPNAME__/%{_app_appname}/g" %{name}.desktop
sed -i "s/__X_APPLICATION__/%{firejail_section}/g" %{name}.desktop
sed -i "s/__LAUNCHER_NAME__/%{_app_launcher_name}/g" %{name}.desktop

install -m 655 -D %{name}.desktop %{buildroot}%{_datadir}/applications/%{name}.desktop

# game data: data/ from sources + stk-assets (karts, tracks, textures,
# library, music, sfx, models). stk-assets is pre-compressed on the host,
# Android-style (android/generate_assets.sh: 256px textures, opaque png
# converted to jpg, pngquant; sounds kept original - no ogg tools on host).
# The full-quality set can be downloaded in-game via "Install full game
# assets" (Options -> General) into the writable sandbox dir.
# (--chmod normalizes permissions from svn/git checkouts for rpm-validator)
mkdir -p %{buildroot}%{_datadir}/%{name}/data
rsync -a --chmod=D755,F644 --exclude='.svn' --exclude='.git' stk-code/data/ %{buildroot}%{_datadir}/%{name}/data/
for d in karts tracks textures library music sfx models; do
  rsync -a --chmod=D755,F644 --exclude='.svn' stk-assets/$d %{buildroot}%{_datadir}/%{name}/data/
done

%files
%defattr(-,root,root,-)
%attr(755,root,root) %{_bindir}/%{name}
%{_datadir}/icons/hicolor/86x86/apps/%{name}.png
%{_datadir}/icons/hicolor/108x108/apps/%{name}.png
%{_datadir}/icons/hicolor/128x128/apps/%{name}.png
%{_datadir}/icons/hicolor/172x172/apps/%{name}.png
%{_datadir}/%{name}
%{_datadir}/applications/%{name}.desktop
