#!/usr/bin/env bash
# Round 3. Rules are frozen (no rule edits since round 2).
# Phase A: 5 projects never run before, rules only (PORTWRIGHT_LLM=off)  -> true held-out set C.
# Phase B: model-assisted fixing (free GitHub Models endpoint) on the 8 round-2 failures and on the phase-A failures.
cd "$(dirname "$0")/../.."; mkdir -p logs/eval3; : > logs/eval3/results.tsv
run() { tag=$1; n=$2; shift 2; s=$(date +%s); timeout 1200 bash scripts/autoport.sh "$n" "$@" > /tmp/eval-$n.log 2>&1; rc=$?; e=$(date +%s)
  r=$(grep -m1 -E "final build rc" logs/auto-$n/AUTOPORT_REPORT.md 2>/dev/null | sed 's/.*: //'); p=$(grep -m1 "^- patch" logs/auto-$n/AUTOPORT_REPORT.md 2>/dev/null | sed 's/- patch: //')
  printf "%s\t%s\tscript_rc=%s\tfinal_build_rc=%s\tseconds=%s\tpatch=%s\n" "$tag" "$n" "$rc" "${r:-none}" "$((e-s))" "${p:-none}" >> logs/eval3/results.tsv; }
declare -A ARGS
ARGS[libwebsockets]='https://github.com/warmcat/libwebsockets.git v4.5.8 "-DLWS_WITH_SSL=OFF -DLWS_WITHOUT_TESTAPPS=ON -DLWS_WITH_SHARED=OFF -DLWS_WITHOUT_TEST_SERVER=ON -DLWS_WITHOUT_TEST_PING=ON -DLWS_WITHOUT_TEST_CLIENT=ON" ""'
ARGS[libmetal]='https://github.com/OpenAMP/libmetal.git v2024.10.0 "-DWITH_EXAMPLES=OFF -DWITH_TESTS=OFF -DWITH_DOC=OFF" ""'
ARGS[nghttp2]='https://github.com/nghttp2/nghttp2.git v1.64.0 "-DENABLE_LIB_ONLY=ON -DENABLE_STATIC_LIB=ON -DENABLE_SHARED_LIB=OFF -DBUILD_TESTING=OFF" ""'
ARGS[pistache]='https://github.com/pistacheio/pistache.git v0.4.26 "-DPISTACHE_BUILD_TESTS=OFF -DPISTACHE_BUILD_EXAMPLES=OFF -DPISTACHE_BUILD_DOCS=OFF -DPISTACHE_USE_SSL=OFF" ""'
ARGS[brotli]='https://github.com/google/brotli.git v1.1.0 "-DBUILD_SHARED_LIBS=OFF -DBROTLI_BUILD_TOOLS=OFF" ""'
ARGS[glog]='https://github.com/google/glog.git v0.6.0 "-DBUILD_TESTING=OFF -DWITH_GFLAGS=OFF -DWITH_GTEST=OFF -DBUILD_SHARED_LIBS=OFF" ""'
ARGS[check]='https://github.com/libcheck/check.git 0.15.2 "-DBUILD_TESTING=OFF -DCHECK_ENABLE_TESTS=OFF" ""'
ARGS[g3log]='https://github.com/KjellKod/g3log.git 2.6 "-DADD_G3LOG_UNIT_TEST=OFF -DADD_FATAL_EXAMPLE=OFF -DG3_SHARED_LIB=OFF" ""'
ARGS[aws-c-common]='https://github.com/awslabs/aws-c-common.git v0.12.4 "-DBUILD_TESTING=OFF" ""'
ARGS[dlt-daemon]='https://github.com/COVESA/dlt-daemon.git v2.18.10 "-DWITH_DLT_UNIT_TESTS=OFF -DWITH_SYSTEMD=OFF -DWITH_DLT_DBUS=OFF -DWITH_DLT_SHM_ENABLE=OFF" ""'
ARGS[zenoh-pico]='https://github.com/eclipse-zenoh/zenoh-pico.git 1.5.0 "-DBUILD_TESTING=OFF -DBUILD_EXAMPLES=OFF" ""'
ARGS[restbed]='https://github.com/Corvusoft/restbed.git 4.8 "-DBUILD_TESTS=OFF -DBUILD_SSL=OFF -DBUILD_SHARED=OFF" ""'
ARGS[capnproto]='https://github.com/capnproto/capnproto.git v1.0.2 "-DBUILD_TESTING=OFF" ""'
export PORTWRIGHT_LLM_SAVE=$PORTWRIGHT_LLM
export PORTWRIGHT_LLM=off
if [ -z "$SKIP_PHASE_A" ]; then for n in libwebsockets libmetal nghttp2 pistache brotli; do eval run heldout-rules-only $n ${ARGS[$n]}; done; fi
export PORTWRIGHT_LLM=$PORTWRIGHT_LLM_SAVE
FAILED_C=${FAILED_C_OVERRIDE:-$(awk -F'\t' '$1=="heldout-rules-only" && $4!="final_build_rc=0"{print $2}' logs/eval3/results.tsv)}
PHASE_B_TARGETS=${TARGETS_OVERRIDE:-"glog check g3log aws-c-common dlt-daemon zenoh-pico restbed capnproto $FAILED_C"}
for n in $PHASE_B_TARGETS; do eval run model-assisted "$n-llm" ${ARGS[$n]}; done
cat logs/eval3/results.tsv
