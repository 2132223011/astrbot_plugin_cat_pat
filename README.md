# 猫猫虫拍拍

在 QQ 群里打一个 **拍** 字，再从成员列表里 **@ 一个人**。猫猫虫挥动粉色拍子，群友头像跟着连弹五下，最后头顶冒烟。

![猫猫虫用粉色拍子拍打橘猫示例头像](preview.gif)

[安装指南](INSTALL.md) · [下载 ZIP](https://github.com/2132223011/astrbot_plugin_cat_pat/archive/refs/heads/main.zip)

## 快速安装

适用于 AstrBot 4.16 至 4.x 的 QQ 群，使用 NapCat 等 OneBot v11 实现接入。已在 AstrBot 4.30.5 的 Python 环境中测试。

进入 AstrBot 管理面板的「插件 → 已安装 → ＋ 安装插件 → 从链接安装」，粘贴仓库地址。

```text
https://github.com/2132223011/astrbot_plugin_cat_pat
```

## 用法

- `拍@群成员` 和 `拍 @群成员` 都可以。请在 QQ 中选中成员，无需加斜杠或额外 @机器人。
- 纯文字昵称、多人提及、@全体成员、私聊和其他指令会被忽略。
- 可与 [熊猫人抽抽](https://github.com/2132223011/astrbot_plugin_panda_whip) 同时使用。发「拍」叫猫猫虫，发「抽」叫熊猫人。

## 动图与头像

插件从提及消息中读取 QQ 号，向腾讯头像服务 `q1.qlogo.cn` 获取头像。Pillow 在内存中把头像按原动画的节奏压扁、回弹，再把拍子和头顶的包叠回前景，生成 480 × 480、16 帧的循环 GIF。无需模型或密钥，插件不会将群友头像或生成的 GIF 写入磁盘。

预览中的橘猫是示例头像。`template.gif` 是用户提供的猫猫虫表情素材，相关权利归原权利人所有。本项目为非官方插件。请尊重群友意愿。

## 开发测试

在已安装 AstrBot 和 [插件依赖](requirements.txt) 的 Python 环境中，从仓库根目录运行以下命令。测试使用模拟群消息和本地生成的头像，无需登录 QQ。

```shell
python -m unittest discover -s tests -v
```
