#!/bin/bash

# 该脚本需要在宿主机执行
export ROOT_DIR=$(pwd) # 宿主机上项目根目录 
echo "ROOT_DIR: $ROOT_DIR"
cd $ROOT_DIR && source ./.env
echo $TEST_MSG

# 技能安装
docker exec -u hermes hermes-trader hermes skills install official/research/arxiv --yes
docker exec -u hermes hermes-trader hermes skills install official/security/1password --yes

# 查看技能
docker exec -u hermes hermes-trader hermes skills list
