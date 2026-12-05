#!/usr/bin/env bash
# Evaluation batch: portwright autoport (rules + no model) on the pre-port upstream tags of projects that qnx-ports already ported by hand.
# Output per project: logs/auto-<name>/ ; summary: logs/eval2/results.tsv. Compared later with docs/qnx_ports_ground_truth.json.
cd "$(dirname "$0")/../.."; mkdir -p logs/eval2; : > logs/eval2/results.tsv
run() { n=$1; shift; s=$(date +%s); timeout 900 bash scripts/autoport.sh "$n" "$@" > /tmp/eval-$n.log 2>&1; rc=$?; e=$(date +%s)
  r=$(grep -m1 -E "final build rc" logs/auto-$n/AUTOPORT_REPORT.md 2>/dev/null | sed 's/.*: //'); p=$(grep -m1 "^- patch" logs/auto-$n/AUTOPORT_REPORT.md 2>/dev/null | sed 's/- patch: //')
  printf "%s\tscript_rc=%s\tfinal_build_rc=%s\tpatch=%s\n" "$n" "$rc" "${r:-none}" "${p:-none}" >> logs/eval2/results.tsv; }
run glog https://github.com/google/glog.git v0.6.0 "-DBUILD_TESTING=OFF -DWITH_GFLAGS=OFF -DWITH_GTEST=OFF -DBUILD_SHARED_LIBS=OFF" ""
run catch2 https://github.com/catchorg/Catch2.git v3.6.0 "-DBUILD_TESTING=OFF -DCATCH_INSTALL_DOCS=OFF" ""
run jansson https://github.com/akheron/jansson.git v2.14 "-DJANSSON_BUILD_DOCS=OFF -DJANSSON_EXAMPLES=OFF -DJANSSON_BUILD_SHARED_LIBS=OFF" ""
run libyaml https://github.com/yaml/libyaml.git 0.2.5 "-DBUILD_TESTING=OFF" ""
run check https://github.com/libcheck/check.git 0.15.2 "-DBUILD_TESTING=OFF -DCHECK_ENABLE_TESTS=OFF" ""
run g3log https://github.com/KjellKod/g3log.git 2.6 "-DADD_G3LOG_UNIT_TEST=OFF -DADD_FATAL_EXAMPLE=OFF -DG3_SHARED_LIB=OFF" ""
run flatbuffers https://github.com/google/flatbuffers.git v25.9.23 "-DFLATBUFFERS_BUILD_TESTS=OFF -DFLATBUFFERS_BUILD_FLATHASH=OFF" ""
run amqp-cpp https://github.com/CopernicaMarketingSoftware/AMQP-CPP.git v4.3.27 "-DAMQP-CPP_BUILD_SHARED=OFF" ""
run aws-c-common https://github.com/awslabs/aws-c-common.git v0.12.4 "-DBUILD_TESTING=OFF" ""
run dlt-daemon https://github.com/COVESA/dlt-daemon.git v2.18.10 "-DWITH_DLT_UNIT_TESTS=OFF -DWITH_SYSTEMD=OFF -DWITH_DLT_DBUS=OFF -DWITH_DLT_SHM_ENABLE=OFF" ""
run cjson https://github.com/DaveGamble/cJSON.git v1.7.19 "-DENABLE_CJSON_TEST=OFF -DBUILD_SHARED_LIBS=OFF -DBUILD_SHARED_AND_STATIC_LIBS=OFF" ""
# held-out set B: projects that were not looked at before the new rules were written
run libxml2 https://github.com/GNOME/libxml2.git v2.13.5 "-DLIBXML2_WITH_PYTHON=OFF -DLIBXML2_WITH_TESTS=OFF -DLIBXML2_WITH_PROGRAMS=OFF -DBUILD_SHARED_LIBS=OFF" ""
run zenoh-pico https://github.com/eclipse-zenoh/zenoh-pico.git 1.5.0 "-DBUILD_TESTING=OFF -DBUILD_EXAMPLES=OFF" ""
run restbed https://github.com/Corvusoft/restbed.git 4.8 "-DBUILD_TESTS=OFF -DBUILD_SSL=OFF -DBUILD_SHARED=OFF" ""
run capnproto https://github.com/capnproto/capnproto.git v1.0.2 "-DBUILD_TESTING=OFF" ""
cat logs/eval2/results.tsv
