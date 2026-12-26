# LabWeb · 实验室 GPU 监控

LabWeb 是一个基于 Flask 的实验室 GPU 监控面板。它通过 SSH 在 NVIDIA GPU 服务器上运行 `gpustat`，集中展示显卡温度、负载、显存占用和使用账号，并按成员统计近 30 天的使用情况。

| 页面 | 功能 |
| --- | --- |
| `/gpu` | 查看各服务器的 GPU 状态、当前使用账号和本机成员。 |
| `/usage` | 查看近 30 天使用排行。服务每 10 分钟采样一次，每张占用显存超过 1000 MiB 的 GPU 为对应成员计 10 分。 |
| `/storage` | 浏览共享目录，上传或下载文件。上传时保留已有同名文件。 |

## 运行 Flask 服务

需要 Python 3.9 或以上版本。监控目标需要提供 SSH 服务、NVIDIA 驱动和 `gpustat`，并让 SSH 账号在非交互 shell 中也能运行 `gpustat`。成员识别读取远端的 `getent passwd` 输出。

```sh
python -m pip install -r requirements.txt
python app.py
```

打开 `http://127.0.0.1:8888/gpu`。首次启动时，服务器和成员列表为空，共享目录会自动创建。

1. 将 `config.example.json` 复制为 `config.local.json`。在 `machines` 中填写服务器的显示名称、主机地址、SSH 端口及登录账号。在 `member_groups` 中填写成员分组，成员 `username` 应与服务器上的系统账号一致。
2. 将已核验的服务器 SSH 主机公钥加入运行账号的 `~/.ssh/known_hosts`。可以使用 SSH 密钥或代理登录。如果使用密码，在服务器配置中用 `password_env` 指定环境变量名，并通过进程环境或部署环境的密钥管理功能设置密码。
3. 重新启动服务。服务启动时采集一次，以后每 10 分钟更新。

| 环境变量 | 用途与默认值 |
| --- | --- |
| `LABGPU_CONFIG` | 私有 JSON 配置路径，默认 `config.local.json`。 |
| `LABGPU_HOST` | 监听地址，默认 `127.0.0.1`。 |
| `LABGPU_PORT` | HTTP 端口，默认 `8888`。 |
| `LABGPU_STORAGE_DIR` | 共享文件目录，默认 `share_storage/`。 |
| `LABGPU_USAGE_RECORD_DIR` | 用量记录目录，默认 `usage_record/`。 |

面板包含实际成员、显卡使用与共享文件信息。Flask 应用没有内置登录，实验室部署时请在可信网络中使用，或通过带身份验证的反向代理访问。

## 静态预览

直接在浏览器打开 [`docs/index.html`](docs/index.html)，即可用模拟数据查看 GPU 状态和使用排行。共享文件夹以空目录展示，上传和下载由 Flask 服务提供。修改页面模板后，运行 `python build_preview.py` 更新 `docs/`。
