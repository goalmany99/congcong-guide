#!/bin/bash
# 把本技能安装到本机已有的 Skill 目录（WorkBuddy 桌面端 / WorkBuddy CLI / 其他兼容客户端）。
cd "$(dirname "$0")" || exit 1
SRC="$(pwd)"
NAME="congcong-guide"
done_any=0

for base in "$HOME/.workbuddy/skills" "$HOME/.codebuddy/skills" "$HOME/.agents/skills" "$HOME/.claude/skills" "$HOME/.codex/skills"; do
  if [ -d "$base" ]; then
    rm -rf "$base/$NAME"
    mkdir -p "$base/$NAME"
    cp -R "$SRC"/. "$base/$NAME"/
    rm -rf "$base/$NAME/.git"
    echo "已安装到 $base/$NAME"
    done_any=1
  fi
done

if [ "$done_any" = 0 ]; then
  if [ -d "$HOME/.codebuddy" ] && [ ! -d "$HOME/.workbuddy" ]; then
    BASE="$HOME/.codebuddy/skills"
  else
    BASE="$HOME/.workbuddy/skills"
  fi
  mkdir -p "$BASE/$NAME"
  cp -R "$SRC"/. "$BASE/$NAME"/
  rm -rf "$BASE/$NAME/.git"
  echo "没找到已有的 Skill 目录，已装到 $BASE/$NAME"
fi

echo
echo "装好了。用 WorkBuddy 打开一个本地文件夹，直接说：孩子二上人教新版数学，六的乘法口诀老错，帮我找这一课。"
if [ -t 0 ] && [ -z "$NO_PAUSE" ]; then
  read -r -p "按回车关闭 " _
fi
