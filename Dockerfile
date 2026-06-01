FROM nousresearch/hermes-agent:latest

# 使用根用户安装
USER root

# 安装依赖
RUN set -eux; \
    sed -i 's|http://deb.debian.org/debian|https://mirrors.tuna.tsinghua.edu.cn/debian|g; s|http://security.debian.org/debian-security|https://mirrors.tuna.tsinghua.edu.cn/debian-security|g' /etc/apt/sources.list.d/debian.sources; \
    apt-get update && apt-get install -y --no-install-recommends \
    tzdata \
    curl \
    git \
    bash \
    openssh-client \
    rsync \
    jq \
    yq \
    sudo \
    && rm -rf /var/lib/apt/lists/*

# 设置时区
ENV TZ=Asia/Shanghai
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

# 安装RTK 
ENV RTK_INSTALL_DIR=/usr/local/bin
RUN curl -fsSL https://raw.githubusercontent.com/rtk-ai/rtk/refs/heads/master/install.sh | sh

# 拷贝业务代码
COPY . /hermes-trader

# 安装项目依赖
ENV VIRTUAL_ENV=/opt/hermes/.venv
RUN uv pip install --python ${VIRTUAL_ENV} \
    --index-url https://pypi.tuna.tsinghua.edu.cn/simple \
    -r /hermes-trader/requirements.txt

# 给scripts目录添加执行权限
RUN chmod +x /hermes-trader/shell/*.sh

# 给用户权限
RUN chown -R hermes:hermes /hermes-trader $VIRTUAL_ENV