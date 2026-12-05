#!/usr/bin/env bash
set -euo pipefail

unit_path="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/antigravity-loopback-relay.service"
relay_path="$HOME/.gemini/bin/antigravity-loopback-relay.py"

systemctl --user show-environment >/dev/null
if systemctl --user cat antigravity-loopback-relay.service >/dev/null 2>&1; then
    systemctl --user disable --now antigravity-loopback-relay.service
fi
rm -f -- "$unit_path" "$relay_path"
systemctl --user daemon-reload
echo "转发服务和脚本已移除。备份文件保留，现有代理和 Antigravity 数据未修改。"
