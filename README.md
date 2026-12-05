# Antigravity 远程服务器代理与本机连接修复指南

适用于通过 VS Code Remote SSH 使用 Antigravity、后端位于 `~/.gemini/bin/agy` 的 Linux 服务器。外网代理已经配置，但扩展仍报 `Server failed to start at http://127.0.0.1:端口 after 60000ms` 时，先分别检查外网代理和服务器内部连接。

本安装包修复 `agy` 监听 `127.0.1.1`、扩展却连接 `127.0.0.1` 的地址不一致。它不会配置或替换外网代理，不需要 sudo，也不修改 `/etc/hosts`。普通 Gemini CLI 或其他原因导致的网络错误，需要另行排查。

## 两条连接分别如何工作

```text
外网请求
服务器 agy → 服务器 127.0.0.1:18888 → SSH 反向隧道 → 你的电脑 127.0.0.1:7890 上的代理 → Google

扩展内部通信
服务器上的 VS Code 扩展 → 127.0.0.1:动态端口 → 本安装包的转发 → 127.0.1.1:同一端口 → agy
```

这里的 `127.0.0.1` 是运行该进程的那台机器。服务器上的 `127.0.0.1:18888` 只有通过 SSH 隧道等方式连接到你的电脑后，才会使用你的本地代理。

## 端口含义与修改规则

`18888` 和 `7890` 是示例配置值，可以按实际环境修改；它们属于两台机器，不要求使用相同的端口号。

| 端口 | 所属机器 | 由谁监听以及用途 | 如何选择 |
| --- | --- | --- | --- |
| `18888` | 远程服务器 | SSH 反向转发在服务器的 `127.0.0.1` 上创建的监听端口。服务器上的 agy、curl 等程序将它作为 HTTP 代理入口；请求通过隧道转交给你的电脑。 | 选择服务器上未被占用的端口。本例的代理环境变量、VS Code `http.proxy` 和代理验证命令均指向它。 |
| `7890` | 你的本地电脑 | 你电脑上的代理软件实际监听的 HTTP 或混合代理端口。SSH 客户端收到转发请求后连接它，由代理软件访问外网。 | 以代理软件显示的配置为准。`7890` 只是示例，不能直接填一个没有代理服务监听的空闲端口。 |
| `42813` 等动态端口 | 远程服务器 | agy 后端的内部服务端口。原服务监听 `127.0.1.1:该端口`，本安装包在 `127.0.0.1:同一端口` 接收扩展连接并转发。 | 由扩展启动后端时分配，重启可能变化。转发脚本自动跟随，不需要改成 `18888` 或 `7890`。 |

在本地电脑执行的参数 `-R 127.0.0.1:18888:127.0.0.1:7890` 中，前半段 `127.0.0.1:18888` 指服务器上的监听地址，后半段 `127.0.0.1:7890` 指你的本地电脑上的代理地址。

- 如果本地代理端口改了，例如从 `7890` 改为 `7897`，修改 SSH 命令右侧的目标端口并重建隧道；服务器的代理地址仍可保持 `http://127.0.0.1:18888`。
- 如果服务器入口端口改了，例如从 `18888` 改为 `28888`，修改 SSH 命令左侧的监听端口，并同步更新服务器代理环境变量、VS Code 的 `http.proxy` 以及 curl 验证命令中的端口。
- 后端动态端口与上述两个代理端口分别用于不同连接。健康检查示例中的 `42813` 要替换为实际后端端口，自动转发脚本无需手动填写它。

## 在本地电脑建立代理隧道

如果服务器已经存在可用的代理入口，可以跳过这一步。以下示例假设你的电脑提供 HTTP 代理，端口为 `7890`；请替换 `user@server` 和本地代理端口。在你的电脑上执行并保持连接：

```bash
ssh -NT \
  -o ExitOnForwardFailure=yes \
  -o ServerAliveInterval=30 \
  -o ServerAliveCountMax=3 \
  -R 127.0.0.1:18888:127.0.0.1:7890 \
  user@server
```

`18888` 是服务器入口端口，`7890` 是你电脑上的 HTTP 代理端口。代理若只提供 SOCKS 服务，不能直接套用下面的 HTTP 代理地址。若提示远程端口绑定失败，先检查已有隧道或换一个服务器入口端口，再同步修改后续配置。

## 让 Antigravity 使用服务器的代理入口

在服务器终端执行；需要持久化时，将这些配置合并到自己的 shell 配置中，避免重复添加：

```bash
export http_proxy=http://127.0.0.1:18888
export https_proxy="$http_proxy"
export HTTP_PROXY="$http_proxy"
export HTTPS_PROXY="$http_proxy"
export no_proxy=localhost,127.0.0.1,127.0.1.1,::1
export NO_PROXY="$no_proxy"
```

只在终端中执行 `export`，不会更新已经运行的 VS Code 扩展宿主。建议在连接该服务器的 VS Code 窗口中打开 Remote Settings JSON，合并以下设置，然后执行 `Developer: Reload Window`。保留文件中其他已有设置。

```json
{
  "http.proxy": "http://127.0.0.1:18888",
  "http.noProxy": ["localhost", "127.0.0.1", "127.0.1.1", "::1"]
}
```

回环地址加入绕过列表，是为了让扩展直接访问同一台服务器上的后端；访问 Google 的请求继续通过代理。不要将 `NO_PROXY` 设置为 `*`。

## 先判断是否符合本机地址问题

在服务器执行：

```bash
getent ahostsv4 localhost
ss -lntp
curl --proxy http://127.0.0.1:18888 \
  --connect-timeout 8 --max-time 15 \
  -sS -o /dev/null -w 'Google HTTP %{http_code}\n' \
  https://accounts.google.com
```

Google 返回 `302` 等正常 HTTP 响应，说明这次请求已通过指定代理到达服务。它不能单独证明每一个模型请求都使用了代理。API 域名根路径返回 `404` 也不等于网络不通。

如果 `ss -lntp` 显示 `agy` 监听在 `127.0.1.1:端口`，而扩展日志显示连接 `127.0.0.1:同一端口` 被拒绝，就符合本安装包的修复范围。`/etc/hosts` 中 `127.0.1.1 localhost` 的条目可能导致这种绑定。

将下面示例的 `42813` 替换成当前仍在监听的实际端口：

```bash
curl --noproxy '*' --connect-timeout 2 --max-time 5 \
  -i http://127.0.0.1:42813/healthz
curl --noproxy '*' --connect-timeout 2 --max-time 5 \
  -i http://127.0.1.1:42813/healthz
```

`127.0.0.1` 被拒绝、`127.0.1.1` 有 HTTP 响应，是地址不一致的直接证据。后者可能因 Host 或认证检查返回 `401`；收到 HTTP 响应仍说明 TCP 已连通。若后端已退出，需要重新打开扩展，观察启动期间的监听。

## 将安装包部署到其他服务器

依赖为 Linux、可用的 systemd 用户服务，以及 `/usr/bin/python3` 版本至少为 3.9。脚本针对 `~/.gemini/bin/agy --hub --hub-port=端口` 这种启动方式，只识别当前用户拥有、且确实监听在 `127.0.1.1` 的后端。当前验证环境为 Linux x86_64、Antigravity 扩展 1.14.0、agy 1.5.25。

### 从 GitHub 获取

以需要运行 Antigravity 的普通用户登录目标服务器，确认该用户能通过 SSH 访问仓库后执行：

```bash
git clone git@github.com:yichen-ge/antigravity-loopback-relay.git ~/antigravity-proxy-kit
cd ~/antigravity-proxy-kit
sha256sum -c SHA256SUMS
bash install.sh --check
bash install.sh
```

### 通过安装包获取

先将 `antigravity-proxy-kit.tar.gz` 上传到目标服务器的用户目录，例如在保存安装包的电脑上执行：

```bash
scp antigravity-proxy-kit.tar.gz user@server:~/
```

以需要运行 Antigravity 的普通用户登录目标服务器后执行：

```bash
tar -xzf ~/antigravity-proxy-kit.tar.gz -C ~
cd ~/antigravity-proxy-kit
sha256sum -c SHA256SUMS
bash install.sh --check
bash install.sh
```

安装器使用目标用户的目录，不包含当前服务器的用户名或固定后端端口。已有同名脚本和服务配置会先备份为 `.bak.时间戳`。安装完成后，在 VS Code 命令面板执行 `Developer: Reload Window`，重新打开 Antigravity；如果出现登录页，再完成登录。

如果系统不提供 systemd 用户服务，可以在服务器的独立终端、tmux 或 screen 会话中前台运行脚本：

```bash
/usr/bin/python3 ~/antigravity-proxy-kit/antigravity-loopback-relay.py
```

保持该进程运行，再重新加载扩展。此方式退出会话后不保证继续运行。

## 验证转发与代理

```bash
systemctl --user status antigravity-loopback-relay.service --no-pager
journalctl --user -u antigravity-loopback-relay.service -n 20 --no-pager
ss -lntp
ss -ntp
```

转发日志应出现类似 `127.0.0.1:42813 -> 127.0.1.1:42813` 的记录。扩展重启换端口后，应自动出现新端口的转发；后端退出后，对应监听会移除。没有运行中的匹配后端时，服务处于 active 状态但不监听端口是正常现象。

修复后的 `http://127.0.0.1:实际端口/healthz` 应返回 HTTP 200。发起登录或模型请求时，`ss -ntp` 中若观察到 `agy` 连接 `127.0.0.1:18888`，可确认该连接使用了代理入口；短连接不一定能在一次快照中看到。

当前服务器已验证：原有后端健康检查通过；新启动后端的随机端口能被自动发现；经过转发的认证接口请求返回 HTTP 200；测试后端退出后转发移除；现有代理能访问 Google。完整登录后的模型调用仍需在实际使用中验证。

## 常见报错如何处理

| 现象 | 排查方向 |
| --- | --- |
| `ECONNREFUSED 127.0.0.1:端口` 或启动等待 60000ms | 对比后端监听地址、扩展连接地址及转发服务状态。 |
| `You are not logged into Antigravity` | 后端缺少有效登录凭据，完成 Antigravity 登录后再验证模型请求。 |
| 代理端口无监听或 curl 连接代理失败 | 检查电脑上的代理、SSH 反向隧道和两侧端口。 |
| 转发已正常但模型调用仍超时 | 检查运行中 agy 的代理环境、外网连接和对应请求日志。 |
| `Failed to connect to bus` | 当前会话不能访问 systemd 用户服务，可正常 SSH 登录后重试，或采用前台运行方式。 |
| 转发日志显示端口被占用 | 用 `ss -lntp` 确认占用者；不要直接结束未知进程。 |

日志中的 `[RemoteControl] Resolved proxyServerURL: ""` 不能单独用来判断 `HTTP_PROXY` 是否生效，应结合实际进程环境和连接记录。

## 日常管理与卸载

```bash
# 停止并取消自动启动，保留安装文件
systemctl --user disable --now antigravity-loopback-relay.service

# 重新启用
systemctl --user enable --now antigravity-loopback-relay.service

# 完整卸载本修复
cd ~/antigravity-proxy-kit
bash uninstall.sh
```

卸载只移除转发服务和转发脚本，保留备份文件，不修改代理变量、SSH 隧道、`/etc/hosts`、登录凭据或聊天数据。systemd 的自动启动随用户服务管理器运行；本方案不要求开启 linger，用户管理器未运行时服务也不会运行。

如果未来版本的 `agy` 已正常监听 `127.0.0.1`，本脚本不会为它创建转发，可停用该服务。若二进制路径、启动参数格式或绑定地址改变，需要调整脚本中的识别逻辑。
