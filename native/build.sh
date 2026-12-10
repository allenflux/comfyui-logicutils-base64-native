#!/bin/sh
set -eu
cd "$(dirname "$0")"
test "$(uname -s):$(uname -m)" = Linux:x86_64
target="${1:-../_textcodec.so}"
"${CC:-cc}" -std=c11 -O2 -Wall -Wextra -Wpedantic -Werror -fPIC -fvisibility=hidden \
  -shared -Wl,-z,relro,-z,now,-z,noexecstack,--no-undefined \
  -o "$target" textcodec.c -lz
