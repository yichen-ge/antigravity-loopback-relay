# Antigravity 远程服务器代理与本机连接修复指南

适用于通过 VS Code Remote SSH 使用 Antigravity、后端位于 `~/.gemini/bin/agy` 的 Linux 服务器。外网代理已经配置，但扩展仍报 `Server failed to start at http://127.0.0.1:端口 after 60000ms` 时，先分别检查外网代理和服务器内部连接。

本安装包修复 `agy` 监听 `127.0.1.1`、扩展却连接 `127.0.0.1` 的地址不一致。它不会配置或替换外网代理，不需要 sudo，也不修改 `/etc/hosts`。普通 Gemini CLI 或其他原因导致的网络错误，需要另行排查。

## 使用前提

**请提前配置好服务器代理，并确认它已对远程 VS Code 扩展及 agy 进程生效。安装和运行本项目都不需要填写任何端口。**

服务器代理的地址和端口由现有配置提供，例如 `HTTP_PROXY`、`HTTPS_PROXY` 等环境变量，或远程 VS Code 的 `http.proxy` 设置。agy 按这些已有配置获取并使用代理地址；本项目仅转发服务器内部的连接，无需单独读取、保存或猜测外网代理端口。

如果服务器通过 SSH 隧道使用你的电脑代理，请提前建立并保持隧道。本项目不创建代理服务或 SSH 隧道。回环地址 `localhost`、`127.0.0.1`、`127.0.1.1`、`::1` 应加入代理绕过列表，供扩展直接连接服务器内部的后端。

只在终端中执行 `export`，不会更新已经运行的 VS Code 扩展宿主。更新代理配置后，应让远程扩展及其启动的 agy 继承新的配置，再执行 `Developer: Reload Window`。

## 两条连接分别如何工作

```text
外网请求
服务器 agy → 已配置的服务器代理 → Google

扩展内部通信
服务器上的 VS Code 扩展 → 127.0.0.1:动态端口 → 本安装包的转发 → 127.0.1.1:同一端口 → agy
```

agy 后端的内部端口由脚本自动识别。后端重启换端口时，转发自动调整，无需手动指定。

## 如何提前配置服务器代理

如果服务器已有可用代理，直接复用即可；下面的教程用于首次配置。示例采用“服务器通过 SSH 使用你电脑上的代理”的方式，端口只在配置这条代理链路时指定，不需要传给本项目的安装器或转发脚本。

### 确认电脑上的代理端口

先启动电脑上的代理软件，查看它的 **HTTP 代理端口** 或 **混合代理端口**。下面假设该端口是 `7890`。请以软件的实际配置为准，不能把只有 SOCKS 服务的端口直接当成 HTTP 代理端口使用。

### 在电脑上建立 SSH 反向隧道

在你的电脑上打开终端执行，将 `user@server` 替换为服务器的 SSH 用户名和地址，将 `7890` 替换为上一步的实际代理端口：

```bash
ssh -NT \
  -o ExitOnForwardFailure=yes \
  -o ServerAliveInterval=30 \
  -o ServerAliveCountMax=3 \
  -R 127.0.0.1:18888:127.0.0.1:7890 \
  user@server
```

保持这个终端和电脑上的代理软件运行。`18888` 是在服务器上创建的入口端口，`7890` 是你电脑上的代理端口；SSH 把前者收到的连接转交给后者。你也可以将 `user@server` 换成电脑上已有的 SSH Host 别名，以复用自定义 SSH 端口等连接配置。反向转发的参数含义见 [OpenSSH 官方说明](https://man.openbsd.org/ssh#R)。

若服务器的 `18888` 已被现有隧道使用，不要重复创建；确认原隧道是否可用。若该端口被其他服务占用，可以换成另一个空闲端口，并同步修改下面的服务器环境变量和 VS Code 配置。若提示 `administratively prohibited`，需要服务器管理员检查 SSH 转发权限。

### 将隧道写入本地 SSH 配置

也可以提前将隧道写入**你电脑上的** `~/.ssh/config`，Windows OpenSSH 通常使用 `%USERPROFILE%\.ssh\config`。这样每次无需输入完整的 `-R` 参数。配置文件中的 `RemoteForward` 对应命令行反向转发，语法见 [OpenSSH 配置说明](https://man.openbsd.org/ssh_config#RemoteForward)。

下面为同一台服务器设置两个别名，共用地址、用户名和 SSH 端口；将 `server.example.com`、`your_username`、`22` 和本地代理端口 `7890` 替换为实际值。将这些配置放在已有通用 `Host *` 默认规则之前，并按需保留原来的密钥、跳板机等连接设置。

```sshconfig
Host my-server my-server-proxy
    HostName server.example.com
    User your_username
    Port 22
    ServerAliveInterval 30
    ServerAliveCountMax 3

Host my-server-proxy
    RemoteForward 127.0.0.1:18888 127.0.0.1:7890
    ExitOnForwardFailure yes
```

在电脑上使用代理隧道别名启动并保持连接：

```bash
ssh -NT my-server-proxy
```

VS Code Remote SSH 和日常登录选择 `my-server`。只有 `my-server-proxy` 创建代理转发，可避免多个 VS Code 连接同时尝试监听服务器的 `18888`。这与上一节的完整命令是两种启动方式，选择一种即可，不要为同一个服务器入口端口重复启动隧道。

如果只使用单个 SSH 连接，也可以直接把 `RemoteForward` 和 `ExitOnForwardFailure` 放进原有服务器的 `Host` 段。写入配置本身不会启动隧道，仍需建立并保持连接；连接断开后需要重新启动。服务器环境变量和 VS Code 的代理地址继续指向服务器入口 `127.0.0.1:18888`。

### 在服务器上配置代理环境变量

在服务器终端执行，以下地址指向 SSH 隧道在服务器一侧的入口：

```bash
export http_proxy=http://127.0.0.1:18888
export https_proxy="$http_proxy"
export HTTP_PROXY="$http_proxy"
export HTTPS_PROXY="$http_proxy"
export no_proxy=localhost,127.0.0.1,127.0.1.1,::1
export NO_PROXY="$no_proxy"
```

需要让新的 Bash 终端继续使用时，将这些配置合并到服务器的 `~/.bashrc` 中；其他 shell 使用对应配置文件。已有 `no_proxy` 规则时，保留原有域名和地址，再合并上述回环地址。`https_proxy` 使用 `http://` 表示连接 HTTP 代理，HTTPS 目标流量可通过它建立 CONNECT 隧道，不需要将地址机械改为 `https://`。

如果服务器可以直接访问组织提供的代理，将第一行的地址替换为该代理地址即可，无需建立 SSH 隧道。远程环境使用 `HTTP_PROXY` 和 `HTTPS_PROXY` 的方式见 [VS Code 官方说明](https://code.visualstudio.com/docs/remote/troubleshooting#_set-httpproxy-httpsproxy-on-the-remote-host)。

### 在 VS Code 中配置远程代理

连接服务器后，打开命令面板，执行 **Preferences: Open Remote Settings (JSON)**，将下列配置合并到远程设置中，保留其他已有设置：

```json
{
  "http.proxy": "http://127.0.0.1:18888",
  "http.noProxy": ["localhost", "127.0.0.1", "127.0.1.1", "::1"],
  "http.useLocalProxyConfiguration": false
}
```

这里配置的是服务器上的代理入口，不是电脑上的 `7890`。确认 `http.proxySupport` 没有设置为 `off`，然后执行 **Developer: Reload Window** 并重新打开 Antigravity。若仅修改了环境变量，已有远程 VS Code Server 仍可能保留旧环境，需要重启该远程 Server 并重新连接。远程代理设置及环境更新要求见 [VS Code 远程扩展排查说明](https://code.visualstudio.com/docs/remote/troubleshooting#_extensions-fail-to-connect-to-the-internet-when-installed-remotely)。

### 验证配置的代理是否可用

在服务器执行以下命令。它从当前环境读取已有代理地址和端口，无需再次填写，也不会打印地址中可能包含的认证信息：

```bash
server_proxy_url="${https_proxy:-${HTTPS_PROXY:-${all_proxy:-${ALL_PROXY:-}}}}"
if [ -z "$server_proxy_url" ]; then
  echo '当前终端未配置 HTTPS_PROXY、https_proxy 或 ALL_PROXY、all_proxy。'
else
  curl --proxy "$server_proxy_url" --noproxy '' \
    --connect-timeout 8 --max-time 15 \
    -sS -o /dev/null -w 'Google through proxy: HTTP %{http_code}\n' \
    https://accounts.google.com
fi
```

`302` 等正常 HTTP 响应说明这次请求通过配置的代理到达了 Google。连接代理失败时，依次检查电脑上的代理软件、SSH 隧道和服务器入口端口。终端 curl 不会读取 VS Code 的 `http.proxy` 设置，所以只配置远程设置时，应通过扩展中的实际请求及日志验证。

代理连通后，再按下文安装本项目。以后本项目仍无需填写代理端口，agy 继续使用你已配置好的代理。

## 先判断是否符合本机地址问题

在服务器执行：

```bash
getent ahostsv4 localhost
ss -lntp
curl \
  --connect-timeout 8 --max-time 15 \
  -sS -o /dev/null -w 'Google HTTP %{http_code}\n' \
  https://accounts.google.com
```

curl 会按当前终端已有的代理环境变量选择代理，无需填写代理端口。若代理只配置在 VS Code 的 `http.proxy` 中，curl 不会自动读取该设置；请通过扩展的实际请求验证连通性。Google 返回 `302` 等正常 HTTP 响应说明这次请求已到达服务，不能单独证明每一个模型请求都使用了代理。API 域名根路径返回 `404` 也不等于网络不通。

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

修复后的 `http://127.0.0.1:实际端口/healthz` 应返回 HTTP 200。发起登录或模型请求时，将 `ss -ntp` 中 agy 的连接目标与服务器已有代理配置中的地址、端口进行对比，可判断观察到的连接是否使用代理入口；短连接不一定能在一次快照中看到。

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

## 既有配置中的端口示例

以下数字仅用于解释已有代理链路，不是本项目的安装参数，也不要求你的服务器使用相同端口。

| 示例端口 | 所属机器 | 含义 | 本项目是否需要填写 |
| --- | --- | --- | --- |
| `18888` | 远程服务器 | 服务器已有的代理入口，例如 SSH 反向隧道在服务器上的监听端口。实际值来自服务器现有的代理配置。 | 不需要；agy 使用已有配置。 |
| `7890` | 你的本地电脑 | 电脑上代理软件实际监听的 HTTP 或混合代理端口；使用 SSH 隧道时，它是隧道在电脑侧的转发目标。 | 不需要；由你提前配置好的代理链路负责。 |
| `42813` 等动态端口 | 远程服务器 | agy 后端的内部服务端口，与上述代理端口用途不同。 | 不需要；脚本自动获取并跟随变化。 |

例如，已有隧道参数 `-R 127.0.0.1:18888:127.0.0.1:7890` 表示：服务器 `127.0.0.1:18888` 的请求经 SSH 转交给你的电脑 `127.0.0.1:7890` 上的代理。两个 `127.0.0.1` 分别属于服务器和你的电脑。代理端口变化时，应更新原来的代理配置或隧道；本转发脚本无需修改。
