#!/bin/bash

# 该脚本需要在宿主机执行
export ROOT_DIR=$(pwd) # 宿主机上项目根目录 
echo "ROOT_DIR: $ROOT_DIR"
cd $ROOT_DIR && source ./.env
echo $TEST_MSG

# 插件安装 
docker exec -u hermes hermes-trader uv pip install rtk-hermes
docker exec -u hermes hermes-trader yq -y -i \
  '.plugins.enabled = ["rtk-rewrite"]' \
  /opt/data/config.yaml