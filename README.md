# Hermes交易员  

## 项目简介

这是一个AI交易员，用于交易。

## Hermes使用  

### Hermes创建工作流  

1.进入项目根目录 
```bash
cd your/project/path
```

2.修改.env.example文件为.env文件，并补充其中的API-KEY和挂载路径  

3.添加shell目录下的执行权限 + 执行脚本  
```bash
chmod +x shell/*.sh
./shell/mount.sh
./shell/skills.sh
./shell/plugings.sh
./shell/models.sh
```