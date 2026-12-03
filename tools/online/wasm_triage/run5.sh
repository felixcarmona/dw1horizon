cd /src
for f in main/vecmath.c main/mod_species.c main/font.c; do clang --target=wasm32 -c -O0 -w -DVERSION_US -DLANGUAGE_C -std=gnu99 -Wno-error=implicit-function-declaration -Ibuild/us/psx/generated -I/inc -Iinclude/gcc -Iinclude -Iexternal/psyq_headers/mw_lib41/include src/$f -o /tmp/x.o 2>&1 | grep -m2 "error" | cut -c1-170; done
N=/usr/lib/llvm-18/bin/llvm-nm; cd /out5; $N --defined-only *.o | awk 'NF==3{print $3}' | sort -u > d.txt; $N -u *.o | awk 'NF==2{print $2}' | sort -u > u.txt; comm -13 d.txt u.txt > un.txt; wc -l d.txt un.txt | head -2
