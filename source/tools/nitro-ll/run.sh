#!/bin/sh
# usage: run.sh OUTDIR file.nitro...  -> Bitwig's Nitro front end; writes OUTDIR/<name>.ll
OUT=$1; shift
mkdir -p "$OUT"
cd "$(dirname "$0")" && /opt/bitwig-studio/lib/jre/bin/java -Dtextsrc=EwK -DinstallationRoot=/opt/bitwig-studio \
  -Dnitro.llvm.output="$OUT" -Dsr=${SR:-48000} -Dchunk=${CHUNK:-32} -Dblock=${BLOCK:-32} -cp .:/opt/bitwig-studio/bin/bitwig.jar:/opt/bitwig-studio/bin/libs.jar NitroLL "$@" 2>&1 \
  | grep -v "^\s*at \|nitro warning"
