#!/usr/bin/env bash
# Copy rules/ and toolchains/ into the package so `pip install` users get them. Run after editing either folder.
cd "$(dirname "$0")/.." && rm -rf src/portwright/data && mkdir -p src/portwright/data/rules src/portwright/data/toolchains \
  && cp rules/*.yaml src/portwright/data/rules/ && cp toolchains/*.cmake src/portwright/data/toolchains/ && echo synced
