#!/usr/bin/env bash
set -euo pipefail

kit_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
relay_path="$HOME/.gemini/bin/antigravity-loopback-relay.py"
unit_dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
unit_path="$unit_dir/antigravity-loopback-relay.service"

if [[ ${1:-} != "" && ${1:-} != "--check" ]]; then
    echo "Usage: bash install.sh [--check]" >&2
    exit 2
fi

if [[ ! -x /usr/bin/python3 ]]; then
    echo "需要 /usr/bin/python3，版本至少 3.9。" >&2
    exit 1
fi
/usr/bin/python3 -c 'import sys; assert sys.version_info >= (3, 9), "Python 3.9+ required"'
command -v systemctl >/dev/null
if ! systemctl --user show-environment >/dev/null; then
    echo "当前会话无法访问 systemd 用户服务；请以目标用户正常 SSH 登录后重试。" >&2
    exit 1
fi
if [[ ! -x "$HOME/.gemini/bin/agy" ]]; then
    echo "未找到 $HOME/.gemini/bin/agy；此安装包针对该路径下的 Antigravity 扩展后端。" >&2
    exit 1
fi

echo "转发脚本：$relay_path"
echo "用户服务：$unit_path"
if [[ ${1:-} == "--check" ]]; then
    echo "依赖检查通过；未修改文件或启动服务。"
    exit 0
fi

mkdir -p -- "$(dirname -- "$relay_path")" "$unit_dir"
backup_tag=$(date +%Y%m%d-%H%M%S)
for target in "$relay_path" "$unit_path"; do
    if [[ -e "$target" ]]; then
        cp -p -- "$target" "$target.bak.$backup_tag"
    fi
done
install -m 700 -- "$kit_dir/antigravity-loopback-relay.py" "$relay_path"
install -m 600 -- "$kit_dir/antigravity-loopback-relay.service" "$unit_path"
systemctl --user daemon-reload
systemctl --user enable antigravity-loopback-relay.service
systemctl --user restart antigravity-loopback-relay.service
systemctl --user is-active --quiet antigravity-loopback-relay.service
echo "安装完成。请在 VS Code 执行 Developer: Reload Window，然后打开 Antigravity。"
echo "查看日志：journalctl --user -u antigravity-loopback-relay.service -n 20 --no-pager"
