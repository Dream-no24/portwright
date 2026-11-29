#!/usr/bin/env bash
# Scale-out run: portwright on 7 more popular C/C++ libraries, zero human edits. Results -> logs/auto-<name>/
cd "$(dirname "$0")/.."
run() { echo "=== $1 $(date -u +%H:%M)"; timeout 5400 bash scripts/autoport.sh "$@" > /tmp/batch-$1.log 2>&1; echo "rc=$? $(date -u +%H:%M)"; tail -3 /tmp/batch-$1.log; }
ONLY="${ONLY:-cjson fmt zlib-ng yaml-cpp mbedtls libuv paho-mqtt-c}"
for n in $ONLY; do case $n in
cjson) run cjson https://github.com/DaveGamble/cJSON.git v1.7.19 "-DENABLE_CJSON_TEST=ON -DENABLE_VALGRIND=OFF -DENABLE_CJSON_UTILS=ON -DBUILD_SHARED_LIBS=OFF -DBUILD_SHARED_AND_STATIC_LIBS=OFF" "tests/parse_number tests/parse_hex4 tests/parse_string tests/parse_array tests/parse_object tests/parse_value tests/print_string tests/print_number tests/print_array tests/print_object tests/print_value tests/misc_tests tests/compare_tests tests/cjson_add tests/readme_examples tests/minify_tests tests/parse_with_opts tests/misc_utils_tests tests/json_patch_tests tests/old_utils_tests" ;;
fmt) run fmt https://github.com/fmtlib/fmt.git 12.2.1 "-DFMT_TEST=ON -DFMT_DOC=OFF" "bin/*-test" ;;
zlib-ng) run zlib-ng https://github.com/zlib-ng/zlib-ng.git 2.3.3 "-DZLIB_COMPAT=ON -DWITH_GTEST=OFF -DBUILD_TESTING=ON" "example infcover" ;;
yaml-cpp) run yaml-cpp https://github.com/jbeder/yaml-cpp.git yaml-cpp-0.9.0 "-DYAML_CPP_BUILD_TESTS=ON -DYAML_CPP_BUILD_TOOLS=OFF" "test/yaml-cpp-tests" ;;
mbedtls) run mbedtls https://github.com/Mbed-TLS/mbedtls.git v3.6.8 "-DENABLE_TESTING=OFF -DENABLE_PROGRAMS=ON" "programs/test/selftest" ;;
libuv) TEST_PREFIX="on -u qnxuser" TEST_TIMEOUT=850 run libuv https://github.com/libuv/libuv.git v1.53.0 "-DLIBUV_BUILD_TESTS=ON" "uv_run_tests_a" ;;
paho-mqtt-c) run paho-mqtt-c https://github.com/eclipse-paho/paho.mqtt.c.git v1.3.16 "-DPAHO_WITH_SSL=OFF -DPAHO_BUILD_SAMPLES=ON -DPAHO_ENABLE_TESTING=OFF" "" ;;
esac; done
echo BATCH_DONE
