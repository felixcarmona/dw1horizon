# Horizon Play, the host program (docs/player.md). SDL2 is fetched at a pinned release and linked statically, so
# the bundle is the program, the core library and the BIOS. The core is built by build.py from its own source.
cmake_minimum_required(VERSION 3.16)
project(horizon_play C)

option(HORIZON_GLES "Use OpenGL ES 3 (Android)" OFF)

include(FetchContent)
if(ANDROID)
  # Android: SDL's Java side loads libSDL2.so and libmain.so (this program as a library)
  set(SDL_SHARED ON CACHE BOOL "" FORCE)
  set(SDL_STATIC OFF CACHE BOOL "" FORCE)
  set(HORIZON_GLES ON CACHE BOOL "" FORCE)
else()
  set(SDL_SHARED OFF CACHE BOOL "" FORCE)
  set(SDL_STATIC ON CACHE BOOL "" FORCE)
endif()
set(SDL_TEST OFF CACHE BOOL "" FORCE)
set(SDL2_DISABLE_INSTALL ON CACHE BOOL "" FORCE)
FetchContent_Declare(SDL2
  URL https://github.com/libsdl-org/SDL/releases/download/release-2.32.10/SDL2-2.32.10.tar.gz
  URL_HASH SHA256=5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165)
FetchContent_MakeAvailable(SDL2)

# zstd (BSD licence): the decoder, for the updater's patches made with `zstd --patch-from` (update.c), and the encoder,
# for the quick saves. Its own CMake project is not used; lib/common, lib/decompress and lib/compress are compiled here. ZSTD_DISABLE_ASM keeps it plain C.
FetchContent_Declare(zstd
  URL https://github.com/facebook/zstd/releases/download/v1.5.7/zstd-1.5.7.tar.gz
  URL_HASH SHA256=eb33e51f49a15e023950cd7825ca74a4a2b43db8354825ac24fc1b7ee09e6fa3)
FetchContent_MakeAvailable(zstd)
set(ZSTD_LIB ${zstd_SOURCE_DIR}/lib)
add_library(horizon_zstd STATIC
  ${ZSTD_LIB}/common/entropy_common.c ${ZSTD_LIB}/common/error_private.c ${ZSTD_LIB}/common/fse_decompress.c
  ${ZSTD_LIB}/common/xxhash.c ${ZSTD_LIB}/common/zstd_common.c ${ZSTD_LIB}/common/debug.c
  ${ZSTD_LIB}/decompress/huf_decompress.c ${ZSTD_LIB}/decompress/zstd_ddict.c
  ${ZSTD_LIB}/decompress/zstd_decompress.c ${ZSTD_LIB}/decompress/zstd_decompress_block.c
  # and its encoder, for the quick saves (quicksave.c); single thread
  ${ZSTD_LIB}/common/pool.c ${ZSTD_LIB}/common/threading.c
  ${ZSTD_LIB}/compress/fse_compress.c ${ZSTD_LIB}/compress/hist.c ${ZSTD_LIB}/compress/huf_compress.c
  ${ZSTD_LIB}/compress/zstd_compress.c ${ZSTD_LIB}/compress/zstd_compress_literals.c
  ${ZSTD_LIB}/compress/zstd_compress_sequences.c ${ZSTD_LIB}/compress/zstd_compress_superblock.c
  ${ZSTD_LIB}/compress/zstd_double_fast.c ${ZSTD_LIB}/compress/zstd_fast.c ${ZSTD_LIB}/compress/zstd_lazy.c
  ${ZSTD_LIB}/compress/zstd_ldm.c ${ZSTD_LIB}/compress/zstd_opt.c ${ZSTD_LIB}/compress/zstd_preSplit.c)
target_include_directories(horizon_zstd PUBLIC ${ZSTD_LIB})
target_compile_definitions(horizon_zstd PRIVATE ZSTD_DISABLE_ASM=1)
set_target_properties(horizon_zstd PROPERTIES POSITION_INDEPENDENT_CODE ON)

if(ANDROID)
  add_library(horizon-play SHARED horizon_play.c overlay.c controls.c menu.c quicksave.c zipw.c diag.c lang.c lang_glyphs.c update.c)
  set_target_properties(horizon-play PROPERTIES OUTPUT_NAME main)
  target_link_libraries(horizon-play PRIVATE SDL2::SDL2main SDL2::SDL2 horizon_zstd GLESv3 log)
  # 16 KB pages (Android 15+ devices)
  target_link_options(horizon-play PRIVATE "-Wl,-z,max-page-size=16384")
  # the in-place update's native part (update_android.c): the app's main process loads it for Updater.java, the game
  # (libmain.so) runs in another process and does not link it
  add_library(horizonupd SHARED update.c update_android.c)
  target_link_libraries(horizonupd PRIVATE horizon_zstd)
  target_link_options(horizonupd PRIVATE "-Wl,-z,max-page-size=16384")
else()
  add_executable(horizon-play WIN32 MACOSX_BUNDLE horizon_play.c overlay.c controls.c menu.c quicksave.c zipw.c diag.c lang.c lang_glyphs.c update.c update_desktop.c)
  target_link_libraries(horizon-play PRIVATE SDL2::SDL2main SDL2::SDL2-static horizon_zstd)
  target_compile_definitions(horizon-play PRIVATE HORIZON_UPDATER)   # the in-program update (Android does its own)
endif()
if(HORIZON_GLES)
  target_compile_definitions(horizon-play PRIVATE HORIZON_GLES)
endif()
set(HORIZON_VERSION "" CACHE STRING "The version shown in the menu (tools/version.py)")
if(HORIZON_VERSION)
  target_compile_definitions(horizon-play PRIVATE "HORIZON_VERSION=\"${HORIZON_VERSION}\"")
endif()
set(HORIZON_REPOSITORY "" CACHE STRING "OWNER/NAME whose GitHub releases the program checks for a newer version")
if(HORIZON_REPOSITORY)
  target_compile_definitions(horizon-play PRIVATE "HORIZON_REPOSITORY=\"${HORIZON_REPOSITORY}\"")
endif()
if(WIN32)
  target_link_libraries(horizon-play PRIVATE winhttp)
endif()
if(MSVC)
  target_compile_definitions(horizon-play PRIVATE _CRT_SECURE_NO_WARNINGS)
endif()
set_target_properties(horizon-play PROPERTIES
  MACOSX_BUNDLE_BUNDLE_NAME "Horizon Play"
  MACOSX_BUNDLE_GUI_IDENTIFIER "com.dw1horizon.play")
