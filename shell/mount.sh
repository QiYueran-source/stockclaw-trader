#!/bin/bash

# 该脚本需要在宿主机执行
export ROOT_DIR=$(pwd) # 宿主机上项目根目录 
echo "ROOT_DIR: $ROOT_DIR"
cd $ROOT_DIR && source ./.env
echo $TEST_MSG

# 创建挂载目录
sudo mkdir -p ${LOCAL_MOUNT_DIR}
sudo mkdir -p ${LOCAL_HERMES_MOUNT_PATH}
sudo chown -R $LOCAL_UID:$LOCAL_GID ${LOCAL_MOUNT_DIR}
sudo chown -R $LOCAL_UID:$LOCAL_GID ${LOCAL_HERMES_MOUNT_PATH}
