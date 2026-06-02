#!/bin/bash

# 该脚本需要在宿主机执行
export ROOT_DIR=$(pwd) # 宿主机上项目根目录 
echo "ROOT_DIR: $ROOT_DIR"
cd $ROOT_DIR && source ./.env
echo $TEST_MSG

# 主模型配置
docker exec -u hermes hermes-trader hermes config set DEEPSEEK_API_KEY "${DEEPSEEK_API_KEY}"
docker exec -u hermes hermes-trader hermes config set model.provider deepseek
docker exec -u hermes hermes-trader hermes config set model.default deepseek-v4-flash
docker exec -u hermes hermes-trader yq -y -i 'del(.model.base_url)' /opt/data/config.yaml

# 查看模型配置
docker exec -u hermes hermes-trader hermes config show | grep -A5 -i model
docker exec -u hermes hermes-trader hermes fallback list