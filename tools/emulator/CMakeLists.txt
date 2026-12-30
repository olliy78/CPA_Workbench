cmake_minimum_required(VERSION 3.16)
project(cparun VERSION 1.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Ohne Angabe optimiert bauen: der Interpreter ist sonst rund siebenmal langsamer
# (M80 ueber bios.mac: 29 s statt 4 s).
if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
    set(CMAKE_BUILD_TYPE Release)
endif()

add_executable(cparun
    src/cparun.cpp
    src/cpm_bdos.cpp
    src/z80.cpp
    src/memory.cpp
)

target_include_directories(cparun PRIVATE src)

if(MSVC)
    # Enable UTF-8 source and execution character sets (source files contain umlauts)
    target_compile_options(cparun PRIVATE /W3 /utf-8)
    # Suppress CRT deprecation warnings for standard POSIX names (fopen, strcasecmp alias, etc.)
    target_compile_definitions(cparun PRIVATE _CRT_SECURE_NO_WARNINGS)
endif()

# Ohne Laufzeitbibliotheken von aussen, damit die beigelegten Programme ueberall laufen.
if(NOT MSVC AND NOT APPLE)
    target_link_options(cparun PRIVATE -static)
endif()

install(TARGETS cparun RUNTIME DESTINATION bin)
