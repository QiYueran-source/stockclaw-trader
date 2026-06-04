#!/bin/bash

# 该脚本需要在宿主机执行
export ROOT_DIR=$(pwd) # 宿主机上项目根目录 
echo "ROOT_DIR: $ROOT_DIR"
cd $ROOT_DIR && source ./.env
echo $TEST_MSG

# 技能安装
export VIRTUAL_ENV='/opt/hermes/.venv'
docker exec -u hermes hermes-trader hermes skills install official/research/duckduckgo-search --yes
export TENCENT_NEWS_INSTALL='/home/hermes/.tencent-news-cli'
curl -fssl https://mat1.gtimg.com/qqcdn/qqnews/cli/hub/tencent-news/setup.sh | sh
tencent-news-cli apikey-set $TENCENT_NEWS_API_KEY
source /home/hermes/.profile
docker exec -u hermes hermes-trader hermes skills install tencent-news --yes

# 本地技能迁移
docker cp ${ROOT_DIR}/skills/. hermes-trader:/opt/data/skills/
docker exec -u hermes hermes-trader chown -R hermes:hermes /opt/data/skills/hermes-trade
docker exec -u hermes hermes-trader chown -R hermes:hermes /opt/data/skills/knowlegde-graph
docker exec -u hermes hermes-trader chown -R hermes:hermes /opt/data/skills/ali-bailian-rag
docker exec -u hermes hermes-trader find /opt/data/skills/hermes-trade -name "*.py" -type f -exec chmod +x {} \;
docker exec -u hermes hermes-trader find /opt/data/skills/knowlegde-graph -name "*.py" -type f -exec chmod +x {} \;
docker exec -u hermes hermes-trader find /opt/data/skills/ali-bailian-rag -name "*.py" -type f -exec chmod +x {} \;

# 查看技能
docker exec -u hermes hermes-trader hermes skills list
